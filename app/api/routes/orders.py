from fastapi import APIRouter, HTTPException, status

from app.repositories.cart_repository import CartRepository
from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.order_item_repository import OrderItemRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.schemas.order import Order, OrderCreate, OrderResponse, OrderStatus, OrderStatusUpdate
from app.services import order_service as oService
from app.services.authentication import CurrentCustomer, CurrentUser, validate_role
from app.services.exceptions import (
    CartNotFoundError,
    CartRestaurantMismatchError,
    CustomerNotFoundError,
    EmptyCartCheckoutError,
    InactiveMenuItemError,
    InactiveRestaurantError,
    InactiveUserError,
    InvalidOrderStatusError,
    InvalidOrderTransitionError,
    InvalidRoleError,
    ItemNotFoundError,
    MenuItemNotFoundError,
    OrderNotFoundError,
    OrderNotCancellableError,
    RestaurantNotFoundError,
    CustomerAddressNotFoundError,
)

router = APIRouter(
    prefix="/api/orders",
    tags=["orders"],
)


@router.post(
    "",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    summary="Checkout a customer's cart",
    description=(
        "Creates an order from the customer's cart using current menu prices, then deletes the cart. "
        "address_label picks one of the customer's saved addresses; without it the first saved address is used."
    ),
    responses={
        201: {"description": "Order created"},
        400: {"description": "The customer is inactive"},
        401: {"description": "The customer is not authenticated"},
        403: {"description": "The user is not a customer"},
        404: {"description": "The customer not found, has no active cart, has no saved address, or has no address with the given label"},
        409: {"description": "A cart item belongs to a different restaurant than the cart"},
        422: {"description": "Pydantic validation error, empty cart, or the restaurant or a menu item is missing or inactive"},
    },
)
async def checkout_cart(current_user: CurrentCustomer, address_label: str | None = None):
    try:
        return await oService.checkout_cart(
            OrderRepository(), OrderItemRepository(), CartRepository(),
            UserRepository(), RestaurantRepository(), MenuItemRepository(), OrderCreate(customer_id=current_user.id, address_label=address_label),
        )
    except (CustomerNotFoundError, InvalidRoleError, InactiveUserError, CartNotFoundError, CustomerAddressNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except CartRestaurantMismatchError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except (EmptyCartCheckoutError, RestaurantNotFoundError, InactiveRestaurantError,
            MenuItemNotFoundError, InactiveMenuItemError) as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))

@router.patch(
    "/{order_id}/status",
    response_model=Order,
    summary="Update an order's status",
    description=(
        "Moves an order to its next status. Allowed transitions: pending → confirmed or cancelled; "
        "confirmed → preparing or cancelled; preparing → ready. ready → picked up and picked up → delivered "
        "happen through the order's delivery. delivered and cancelled are final."
    ),
    responses={
        200: {"description": "Order status updated"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to update the order"},
        404: {"description": "The order does not exist"},
        409: {"description": "The order cannot move from its current status to the requested status; the order is unchanged"},
        422: {"description": "The status is invalid or the request is malformed"},
    },
)
async def update_order_status(current_user: CurrentUser, order_id: str, data: OrderStatusUpdate):
    validate_role(current_user, "restaurant_owner", "admin")
    try:
        return await oService.update_order_status(OrderRepository(), order_id, data, current_user)
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except OrderNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidOrderStatusError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except InvalidOrderTransitionError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@router.post(
        "/{order_id}/cancel",
        response_model=Order,
        summary="Cancel an order",
        description=(
            "Cancels an order that is pending or confirmed. Customers can cancel their own orders, "
            "restaurant owners their restaurant's orders, and admins any order."
        ),
        responses={
            200: {"description": "Order cancelled"},
            400: {"description": "The user is inactive"},
            401: {"description": "The user is not authenticated"},
            403: {"description": "The user does not have permission to cancel the order"},
            404: {"description": "The order does not exist"},
            409: {"description": "The order is not pending or confirmed, so it cannot be cancelled; the order is unchanged"},
        }
)
async def cancel_order(current_user: CurrentUser, order_id: str):
    try:
        return await oService.cancel_order(OrderRepository(), order_id, current_user)
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except OrderNotFoundError as e:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except OrderNotCancellableError as e:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@router.get(
    "",
    response_model=list[OrderResponse],
    summary="List orders",
    description="Returns all orders, filtered by any combination of customer, restaurant, and status.",
    responses={
        200: {"description": "Matching orders (an empty list if none match)"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to view the orders"},
        422: {"description": "A query parameter or status value is invalid"},
    },
)
async def query_orders(current_user: CurrentUser, customer_id: str | None = None, restaurant_id: str | None = None, order_status: OrderStatus | None = None):
    try:
        return await oService.query_orders(
            OrderRepository(), OrderItemRepository(), UserRepository(), RestaurantRepository(), MenuItemRepository(), current_user,
            customer_id, restaurant_id, order_status,
        )
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))

@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    summary="Get an order",
    description="Returns an order with its customer name, restaurant name, and items.",
    responses={
        200: {"description": "The order"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to view the order"},
        404: {"description": "The order does not exist"},
    },
)
async def get_order(current_user: CurrentUser, order_id: str):
    try:
        return await oService.get_order(
            OrderRepository(), OrderItemRepository(), UserRepository(), RestaurantRepository(), MenuItemRepository(),
            current_user, order_id,
        )
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))