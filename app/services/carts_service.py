from decimal import Decimal

from app.repositories.cart_repository import CartRepository
from app.repositories.exceptions import MenuItemNotFoundError as RepoMenuItemNotFoundError
from app.repositories.exceptions import RestaurantNotFoundError as RepoRestaurantNotFoundError
from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.schemas.cart import Cart, CartCreate, CartItem, CartItemAdd, CartItemResponse, CartItemUpdate, CartResponse
from app.services.exceptions import (
    CartNotFoundError,
    CartItemNotFoundError,
    CustomerNotFoundError,
    DuplicateCartError,
    InactiveMenuItemError,
    InactiveUserError,
    InvalidMenuItemError,
    InvalidRoleError,
    ItemNotFoundError,
    MenuItemNotFoundError,
)


def _to_price(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _calculate_subtotal(items) -> Decimal:
    return sum((item.price * item.quantity for item in items), Decimal("0.00"))


async def create_cart(
        cart_repository: CartRepository,
        user_repository: UserRepository,
        menu_item_repository: MenuItemRepository,
        restaurant_repository: RestaurantRepository,
        data: CartCreate,
        ) -> Cart:

    user = await user_repository.get_by_id(data.customer_id)
    if user is None:
        raise CustomerNotFoundError(f"Customer with id {data.customer_id} not found.")

    if user.role != "customer":
        raise InvalidRoleError(f"User with id {data.customer_id} is not a customer.")

    if not user.active:
        raise InactiveUserError(f"Customer with id {data.customer_id} is not active.")

    if await cart_repository.get_cart_by_customer_id(data.customer_id) is not None:
        raise DuplicateCartError(f"Customer with id {data.customer_id} already has an active cart.")

    menu_item = await menu_item_repository.get_by_id(data.menu_item_id)
    if menu_item is None:
        raise MenuItemNotFoundError(f"Menu item with id {data.menu_item_id} not found.")

    if not menu_item.available:
        raise InactiveMenuItemError(f"Menu item with id {data.menu_item_id} is not available.")

    try:
        restaurant_active = await restaurant_repository.is_restaurant_active(menu_item.restaurant_id)
    except RepoRestaurantNotFoundError:
        restaurant_active = False
    if not restaurant_active:
        raise InactiveMenuItemError(
            f"Menu item with id {data.menu_item_id} belongs to a restaurant that is not active."
        )

    items = [CartItem(menu_item_id=data.menu_item_id, quantity=data.quantity, price=_to_price(menu_item.price))]
    cart = Cart(
        customer_id=data.customer_id,
        restaurant_id=menu_item.restaurant_id,
        items=items,
        subtotal=_calculate_subtotal(items),
    )

    await cart_repository.add_record(cart)
    return cart


async def retrieve_cart(
        cart_repository: CartRepository,
        restaurant_repository: RestaurantRepository,
        menu_item_repository: MenuItemRepository,
        customer_id: str,
        ) -> CartResponse:

    cart = await cart_repository.get_cart_by_customer_id(customer_id)
    if cart is None:
        raise CartNotFoundError(f"No active cart found for customer {customer_id}.")

    try:
        restaurant_name = await restaurant_repository.get_restaurant_name_by_id(cart.restaurant_id)

        items = [
            CartItemResponse(
                menu_item_id=item.menu_item_id,
                menu_item_name=await menu_item_repository.get_menu_item_name_by_id(item.menu_item_id),
                quantity=item.quantity,
                price=item.price,
            )
            for item in cart.items
        ]
    except (RepoRestaurantNotFoundError, RepoMenuItemNotFoundError) as e:
        raise ItemNotFoundError(e.message) from e

    return CartResponse(
        restaurant_name=restaurant_name,
        items=items,
        total_quantity=sum(i.quantity for i in items),
        sub_total=_calculate_subtotal(items),
    )


async def add_item_to_cart(
        cart_repository: CartRepository,
        menu_item_repository: MenuItemRepository,
        customer_id: str,
        cart_item_add: CartItemAdd,
        ) -> Cart:

    cart = await cart_repository.get_cart_by_customer_id(customer_id)
    if cart is None:
        raise CartNotFoundError(f"No active cart found for customer {customer_id}.")

    menu_item = await menu_item_repository.get_by_id(cart_item_add.menu_item_id)
    if menu_item is None:
        raise MenuItemNotFoundError(f"Menu item with id {cart_item_add.menu_item_id} not found.")

    if menu_item.restaurant_id != cart.restaurant_id:
        raise InvalidMenuItemError(
            f"Menu item with id {cart_item_add.menu_item_id} does not belong to the same restaurant as the cart."
        )

    if not menu_item.available:
        raise InactiveMenuItemError(f"Menu item with id {cart_item_add.menu_item_id} is not available.")

    items = list(cart.items)
    for i, item in enumerate(items):
        if item.menu_item_id == cart_item_add.menu_item_id:
            items[i] = item.model_copy(update={"quantity": item.quantity + cart_item_add.quantity})
            break
    else:
        items.append(CartItem(
            menu_item_id=cart_item_add.menu_item_id,
            quantity=cart_item_add.quantity,
            price=_to_price(menu_item.price),
        ))

    updated_cart = Cart(
        customer_id=cart.customer_id,
        restaurant_id=cart.restaurant_id,
        items=items,
        subtotal=_calculate_subtotal(items),
    )
    await cart_repository.update_record(customer_id, updated_cart)
    return updated_cart


async def _get_cart_and_item_index(cart_repository: CartRepository, customer_id: str, menu_item_id: str) -> tuple[Cart, int]:
    cart = await cart_repository.get_cart_by_customer_id(customer_id)
    if cart is None:
        raise CartNotFoundError(f"No active cart found for customer {customer_id}.")

    for i, item in enumerate(cart.items):
        if item.menu_item_id == menu_item_id:
            return cart, i

    raise CartItemNotFoundError(f"Menu item with id {menu_item_id} is not in the cart.")


async def update_cart_item_quantity(
        cart_repository: CartRepository,
        customer_id: str,
        menu_item_id: str,
        data: CartItemUpdate,
        ) -> Cart:

    cart, index = await _get_cart_and_item_index(cart_repository, customer_id, menu_item_id)

    items = list(cart.items)
    items[index] = items[index].model_copy(update={"quantity": data.quantity})

    updated_cart = cart.model_copy(update={"items": items, "subtotal": _calculate_subtotal(items)})
    await cart_repository.update_record(customer_id, updated_cart)
    return updated_cart


async def remove_cart_item(cart_repository: CartRepository, customer_id: str, menu_item_id: str) -> Cart | None:
    cart, index = await _get_cart_and_item_index(cart_repository, customer_id, menu_item_id)

    items = list(cart.items)
    del items[index]

    if not items:
        await cart_repository.delete_record(customer_id)
        return None

    updated_cart = cart.model_copy(update={"items": items, "subtotal": _calculate_subtotal(items)})
    await cart_repository.update_record(customer_id, updated_cart)
    return updated_cart


async def delete_cart(cart_repository: CartRepository, customer_id: str) -> bool:
    cart = await cart_repository.get_cart_by_customer_id(customer_id)
    if cart is None:
        raise CartNotFoundError(f"Cart for customer with id {customer_id} not found.")

    return await cart_repository.delete_record(customer_id)