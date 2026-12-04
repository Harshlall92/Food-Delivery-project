from fastapi import APIRouter, HTTPException, status

from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.menu_item import MenuItem, MenuItemInput, MenuItemUpdate
from app.services.authentication import CurrentUser, validate_role
from app.services.exceptions import ItemNotFoundError
from app.services import menu_item_service as mService

router = APIRouter(prefix="/{restaurant_id}/menu", tags=["menu items"])


@router.post(
    "",
    response_model=MenuItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new menu item for a restaurant",
    responses={
        201: {"description": "Menu item added successfully"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to add menu items to this restaurant"},
        404: {"description": "Restaurant not found"},
        422: {"description": "Invalid menu item data"},
    },
    description="Creates a new menu item for the restaurant with the given ID. "
    "The price must be greater than 0.",
)
async def create_menu_item(current_user: CurrentUser, restaurant_id: str, payload: MenuItemInput):
    validate_role(current_user, "restaurant_owner", "admin")
    if current_user.role == "restaurant_owner" and current_user.restaurant_id != restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to add menu items to this restaurant",
        )
    try:
        return await mService.create_menu_item(
            RestaurantRepository(), MenuItemRepository(), restaurant_id, payload
        )
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch(
    "/{menu_item_id}",
    response_model = MenuItem,
    summary="Update a menu item attributes",
    description= "Partially update a menu item attributes. Only fields sent are changed",
    responses={
        200:{"description": "Menu item updated successfully"},
        400:{"description": "User is not active"},
        401:{"description": "User is not authenticated"},
        403:{"description": "User does not have permission to update menu items for this restaurant"},
        404:{"description": "Restaurant not found"},
        422:{"description": "Invalid update data"},
    }
)
async def update_menu_item(curent_user: CurrentUser, restaurant_id: str, menu_item_id: str, payload: MenuItemUpdate):
    validate_role(curent_user, "restaurant_owner", "admin")
    if curent_user.role == "restaurant_owner" and curent_user.restaurant_id != restaurant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update menu items for this restaurant",
        )
    try:
        return await mService.update_menu_item(
            RestaurantRepository(), MenuItemRepository(), restaurant_id, menu_item_id, payload
        )
    except (ItemNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))