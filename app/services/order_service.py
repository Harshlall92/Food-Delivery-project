from decimal import Decimal

from app.repositories.cart_repository import CartRepository
from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.order_item_repository import OrderItemRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.schemas.order import Order, OrderCreate, OrderItem, OrderItemResponse, OrderResponse, OrderStatus, OrderStatusUpdate
from typing import get_args
from app.schemas.user import Admin, AnyUser, Customer, CustomerAddress, RestaurantOwner
from app.services.authentication import CurrentUser
from app.services.exceptions import (
    CartNotFoundError,
    CartRestaurantMismatchError,
    CustomerNotFoundError,
    EmptyCartCheckoutError,
    InactiveMenuItemError,
    InactiveRestaurantError,
    InactiveUserError,
    InvalidRoleError,
    ItemNotFoundError,
    MenuItemNotFoundError,
    RestaurantNotFoundError,
    InvalidOrderStatusError,
    InvalidOrderTransitionError,
    OrderNotFoundError,
    OrderNotCancellableError,
    CustomerAddressNotFoundError,
)
from app.repositories.exceptions import MenuItemNotFoundError as RepoMenuItemNotFoundError
from app.repositories.exceptions import RestaurantNotFoundError as RepoRestaurantNotFoundError

ORDER_STATUS_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    "pending": {"confirmed", "cancelled"},
    "confirmed": {"preparing", "cancelled"},
    "preparing": {"ready"},
    "ready": {"picked up"},
    "picked up": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

DELIVERY_ONLY_TRANSITIONS: set[tuple[OrderStatus, OrderStatus]] = {
    ("ready", "picked up"),
    ("picked up", "delivered"), 
}

def validate_status_transition(current: OrderStatus, new: OrderStatus, *, via_delivery: bool = False) -> None:
    allowed = ORDER_STATUS_TRANSITIONS[current]
    if new not in allowed:
        allowed_text = ", ".join(sorted(allowed)) if allowed else "none, it is a final status"
        raise InvalidOrderTransitionError(
            f"Cannot change order status from '{current}' to '{new}'. Allowed next statuses: {allowed_text}."
        )
    if(current, new) in DELIVERY_ONLY_TRANSITIONS and not via_delivery:
        raise InvalidOrderTransitionError(
            f"Changing order status from '{current}' to '{new}' is done through the order's delivery."
        )

def _ensure_can_access_order(order: Order, current_user: CurrentUser) -> None:
    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise InvalidRoleError(f"Customer with id {current_user.id} does not own this order.")

    if current_user.role == "restaurant_owner" and order.restaurant_id != current_user.restaurant_id:
        raise InvalidRoleError(f"Restaurant owner with id {current_user.id} does not own the restaurant for this order.")

async def _save_status(order_repository: OrderRepository, order: Order, new_status: OrderStatus) -> Order:
    updated = await order_repository.update_record(order.id, order.model_copy(update={"status": new_status}))
    if updated is None:
        raise OrderNotFoundError(f"Order with id {order.id} not found for update.")
    return updated

def _choose_delivery_address(customer: Customer, address_label: str | None) -> CustomerAddress:
    """Uses the address with the given label, or the customer's first saved address if no label is given."""
    if address_label is None:
        return customer.addresses[0]

    for address in customer.addresses:
        if address.label == address_label:
            return address

    raise CustomerAddressNotFoundError(f"Customer with id {customer.id} has no address labelled '{address_label}'.")

async def checkout_cart(
        order_repository: OrderRepository,
        order_item_repository: OrderItemRepository,
        cart_repository: CartRepository,
        user_repository: UserRepository,
        restaurant_repository: RestaurantRepository,
        menu_item_repository: MenuItemRepository,
        data: OrderCreate,
        ) -> Order:

    customer = await user_repository.get_by_id(data.customer_id)
    if customer is None:
        raise CustomerNotFoundError(f"Customer with id {data.customer_id} not found.")

    if customer.role != "customer":
        raise InvalidRoleError(f"User with id {data.customer_id} is not a customer.")

    if not customer.active:
        raise InactiveUserError(f"Customer with id {data.customer_id} is not active.")
    if not customer.addresses:
        raise CustomerAddressNotFoundError(f"Customer with id {data.customer_id} has no address.")

    cart = await cart_repository.get_cart_by_customer_id(data.customer_id)
    if cart is None:
        raise CartNotFoundError(f"No active cart found for customer {data.customer_id}.")

    if not cart.items:
        raise EmptyCartCheckoutError(f"Cart for customer {data.customer_id} is empty.")

    restaurant = await restaurant_repository.get_by_id(cart.restaurant_id)
    if restaurant is None:
        raise RestaurantNotFoundError(f"Restaurant with id {cart.restaurant_id} not found.")

    if not restaurant.active:
        raise InactiveRestaurantError(f"Restaurant with id {cart.restaurant_id} is not active.")

    prices = []
    names = []
    for cart_item in cart.items:
        menu_item = await menu_item_repository.get_by_id(cart_item.menu_item_id)
        if menu_item is None:
            raise MenuItemNotFoundError(f"Menu item with id {cart_item.menu_item_id} not found.")

        if not menu_item.available:
            raise InactiveMenuItemError(f"Menu item with id {cart_item.menu_item_id} is not available.")

        if menu_item.restaurant_id != cart.restaurant_id:
            raise CartRestaurantMismatchError(
                f"Menu item with id {cart_item.menu_item_id} does not belong to the cart's restaurant."
            )

        prices.append(Decimal(str(menu_item.price)).quantize(Decimal("0.01")))
        names.append(menu_item.name)

    delivery_address = _choose_delivery_address(customer, data.address_label)

    order = Order(
        customer_id=data.customer_id,
        restaurant_id=cart.restaurant_id,
        status="pending",
        total=sum((price * item.quantity for item, price in zip(cart.items, prices)), Decimal("0.00")),
        customer_name=f"{customer.first_name} {customer.last_name}",
        restaurant_name=restaurant.name,
        delivery_address=delivery_address,
    )
    order_items = [
        OrderItem(
            order_id=order.id,
            menu_item_id=item.menu_item_id,
            quantity=item.quantity,
            price_per_item=price,
            menu_item_name=name,
        )
        for item, price, name in zip(cart.items, prices, names)
    ]

    await order_repository.add_record(order)

    try:
        await order_item_repository.add_order_items(order_items)
    except Exception:
        await order_repository.delete_record(order.id)
        raise

    if not await cart_repository.delete_record(data.customer_id):
        raise CartNotFoundError(f"Cart for customer {data.customer_id} could not be deleted after checkout.")

    return order

async def update_order_status(
        order_repository: OrderRepository,
        order_id: str,
        data: OrderStatusUpdate,
        current_user: CurrentUser,
        *,
        via_delivery: bool = False,
        ) -> Order:
    # via_delivery is passed only by the delivery service, never by the orders route,
    # so "ready -> picked up" and "picked up -> delivered" can't be done through PATCH /api/orders.

    order = await order_repository.get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {order_id} not found.")

    _ensure_can_access_order(order, current_user)

    if data.status not in get_args(OrderStatus):
        raise InvalidOrderStatusError(f"Status {data.status} is not a valid order status.")

    validate_status_transition(order.status, data.status, via_delivery=via_delivery)

    return await _save_status(order_repository, order, data.status)

async def cancel_order(
        order_repository: OrderRepository,
        order_id: str,
        current_user: CurrentUser,
        ) -> Order:
    
    order = await order_repository.get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {order_id} not found.")

    _ensure_can_access_order(order, current_user)

    try:
        validate_status_transition(order.status, "cancelled")
    except InvalidOrderTransitionError: 
        raise OrderNotCancellableError(
            f"Order with id {order_id} cannot be cancelled because it is '{order.status}'. "
            "Only pending or confirmed orders can be cancelled."
        )

    return await _save_status(order_repository, order, "cancelled")

async def _build_order_response(
        order: Order,
        order_item_repository: OrderItemRepository,
        user_repository: UserRepository,
        restaurant_repository: RestaurantRepository,
        menu_item_repository: MenuItemRepository,
        ) -> OrderResponse:
    

    customer_name = order.customer_name
    if customer_name is None:
        customer = await user_repository.get_by_id(order.customer_id)
        if customer is None:
            raise CustomerNotFoundError(f"Customer with id {order.customer_id} not found.")
        customer_name = f"{customer.first_name} {customer.last_name}"

    try:
        restaurant_name = order.restaurant_name
        if restaurant_name is None:
            restaurant_name = await restaurant_repository.get_restaurant_name_by_id(order.restaurant_id)
        items = []
        for item in await order_item_repository.get_items_by_order_id(order.id):
            menu_item_name = item.menu_item_name
            if menu_item_name is None:
                menu_item_name = await menu_item_repository.get_menu_item_name_by_id(item.menu_item_id)

            items.append(OrderItemResponse(
                menu_item_name=menu_item_name,
                quantity=item.quantity,
                price_per_item=item.price_per_item,
            ))
    except (RepoRestaurantNotFoundError, RepoMenuItemNotFoundError) as e:
        raise ItemNotFoundError(e.message) from e
        


    return OrderResponse(
        order_id=order.id,
        customer_name=f"{customer.first_name} {customer.last_name}",
        restaurant_name=restaurant_name,
        order_date=order.order_date,
        status=order.status,
        total=order.total,
        items=items,
        delivery_address=order.delivery_address,
    )


async def get_order(
        order_repository: OrderRepository,
        order_item_repository: OrderItemRepository,
        user_repository: UserRepository,
        restaurant_repository: RestaurantRepository,
        menu_item_repository: MenuItemRepository,
        current_user: CurrentUser,
        order_id: str,
        ) -> OrderResponse:

    order = await order_repository.get_by_id(order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {order_id} not found.")

    _ensure_can_access_order(order, current_user)

    return await _build_order_response(
        order, order_item_repository, user_repository, restaurant_repository, menu_item_repository
    )


async def query_orders(
        order_repository: OrderRepository,
        order_item_repository: OrderItemRepository,
        user_repository: UserRepository,
        restaurant_repository: RestaurantRepository,
        menu_item_repository: MenuItemRepository,
        current_user: CurrentUser,
        customer_id: str | None = None,
        restaurant_id: str | None = None,
        status: OrderStatus | None = None,
        ) -> list[OrderResponse]:

    if current_user.role == "customer":
        if customer_id is not None and customer_id != current_user.id:
            raise InvalidRoleError("Customers can only query their own orders.")
        elif customer_id is None:
            customer_id = current_user.id

    elif current_user.role == "restaurant_owner":
        if current_user.restaurant_id is None:
            raise InvalidRoleError("Restaurant owners without a restaurant cannot query orders.")
        if restaurant_id is not None and restaurant_id != current_user.restaurant_id:
            raise InvalidRoleError("Restaurant owners can only query their own restaurant's orders.")
        elif restaurant_id is None:
            restaurant_id = current_user.restaurant_id

    
    orders = await order_repository.get_orders(customer_id, restaurant_id, status)

    return [
        await _build_order_response(order, order_item_repository, user_repository, restaurant_repository, menu_item_repository)
        for order in orders
    ]