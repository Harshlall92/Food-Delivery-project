from fastapi import APIRouter, HTTPException, status

from app.repositories.cart_repository import CartRepository
from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.schemas.cart import Cart, CartCreate, CartItemAdd, CartItemUpdate, CartResponse
from app.services import carts_service as cService
from app.services.authentication import CurrentCustomer, CurrentUser, validate_role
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

router = APIRouter(
    prefix="/api/carts",
    tags=["carts"],
)


@router.post(
    "",
    description="Create a new cart for a customer containing a first menu item",
    responses={
        201: {"description": "Cart created successfully"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to create a cart (is not a customer)"},
        404: {"description": "The menu item does not exist or the customer does not exist"},
        409: {"description": "The customer already has an active cart"},
        422: {"description": "Pydantic validation error, or the menu item (or its restaurant) is not active"},
    },
    status_code=status.HTTP_201_CREATED,
    response_model=Cart,
)
async def create_cart(current_user: CurrentCustomer, data: CartItemAdd):
    try:
        return await cService.create_cart(
            CartRepository(), UserRepository(), MenuItemRepository(), RestaurantRepository(), CartCreate(customer_id=current_user.id, **data.model_dump())
        )
    except (InvalidRoleError, InactiveUserError) as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except (CustomerNotFoundError, MenuItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DuplicateCartError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InactiveMenuItemError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))


@router.get(
    "/{customer_id}",
    response_model=CartResponse,
    summary="Retrieve a customer's active cart",
    description="Returns the customer's cart with restaurant and menu item names and calculated totals.",
    responses={
        200: {"description": "Returns the customer's active cart"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to access this cart (is not the customer or an admin)"},
        404: {"description": "The customer does not have an active cart"},
        422: {"description": "Pydantic validation error"},
    },
)
async def get_cart(current_user: CurrentUser, customer_id: str):
    validate_role(current_user, "customer", "admin")
    if current_user.role == "customer" and current_user.id != customer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to access this cart.")
    try:
        return await cService.retrieve_cart(
            CartRepository(), RestaurantRepository(), MenuItemRepository(), customer_id
        )
    except (CartNotFoundError, ItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/me",
    response_model=Cart,
    summary="Add item to my cart",
    description="Adds a menu item to the customer's cart, or increases its quantity if it is already in the cart.",
    responses={
        200: {"description": "Item added; returns the updated cart"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to access this cart (is not the customer)"},
        404: {"description": "The customer has no active cart, or the menu item does not exist"},
        422: {"description": "Pydantic validation error, the menu item is unavailable, or it belongs to a different restaurant"},
    },
)
async def add_item_to_cart(current_user: CurrentCustomer, payload: CartItemAdd):

    try:
        return await cService.add_item_to_cart(
            CartRepository(), MenuItemRepository(), current_user.id, payload
        )
    except (CartNotFoundError, MenuItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except (InvalidMenuItemError, InactiveMenuItemError) as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))


@router.patch(
    "/me/items/{menu_item_id}",
    response_model=Cart,
    summary="Change an item's quantity in my cart",
    description="Sets the quantity of a menu item already in the customer's cart and recalculates the subtotal.",
    responses={
        200: {"description": "Quantity updated; returns the updated cart"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not a customer"},
        404: {"description": "The customer has no active cart, or the menu item is not in the cart"},
        422: {"description": "Pydantic validation error (quantity must be at least 1)"},
    },
)
async def update_cart_item_quantity(current_user: CurrentCustomer, menu_item_id: str, payload: CartItemUpdate):
    try:
        return await cService.update_cart_item_quantity(CartRepository(), current_user.id, menu_item_id, payload)
    except (CartNotFoundError, CartItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete(
    "/me/items/{menu_item_id}",
    summary="Remove an item from my cart",
    description="Removes a menu item from the customer's cart. Removing the last item deletes the cart.",
    responses={
        204: {"description": "Item removed"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not a customer"},
        404: {"description": "The customer has no active cart, or the menu item is not in the cart"},
    },
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_cart_item(current_user: CurrentCustomer, menu_item_id: str):
    try:
        await cService.remove_cart_item(CartRepository(), current_user.id, menu_item_id)
    except (CartNotFoundError, CartItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete(
    "/{customer_id}",
    description="Delete a customer's active cart",
    responses={
        204: {"description": "Cart deleted successfully"},
        400: {"description": "The user is not active"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to delete this cart (is not the customer or an admin)"},
        404: {"description": "The customer does not have an active cart"},
        422: {"description": "Pydantic validation error"},
    },
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_cart(current_user: CurrentUser, customer_id: str):
    validate_role(current_user, "customer", "admin")
    if current_user.role == "customer" and current_user.id != customer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to delete this cart.")
    try:
        await cService.delete_cart(CartRepository(), customer_id)
    except CartNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))