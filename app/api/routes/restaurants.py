from fastapi import APIRouter,status, HTTPException
from app.schemas.user import RestaurantOwner
from app.services.authentication import CurrentAdmin, CurrentRestaurantOwner, CurrentUser, validate_role
from app.services.exceptions import ItemNotFoundError
from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.menu_item_repository import MenuItemRepository
from app.schemas.restaurant import *
import app.services.restaurant_service as rService
from app.api.routes import menu_items

router = APIRouter(prefix = "/api/restaurants", tags=["restaurants"])

router.include_router(menu_items.router)

@router.get("",
    responses={
        200: {"description": "List of all restaurants"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a customer or admin)"},
    },
    response_model=list[Restaurant],
    description="Retrieves a list of all restaurants"
)
async def get_restaurants(current_user: CurrentUser):
    validate_role(current_user, "customer", "admin")
    return await rService.get_restaurants(RestaurantRepository())

@router.get("/search", 
    response_model=list[Restaurant], 
    responses={
        200: {"description": "List of restaurants matching the search criteria"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a customer or admin)"},
        404: {"description": "Restaurant not found"},
        422: {"description": "The request body is invalid or missing required fields"}
    },
    description="Retrieves restaurants that contain the given name")
async def search_restaurants(current_user: CurrentUser, name: str):
    validate_role(current_user, "customer", "admin")
    try:
        return await rService.get_restaurants_by_name(RestaurantRepository(), name)
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("/filter", 
    response_model=list,
    responses={
        200: {"description": "List of restaurants serving the given cuisine"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a customer or admin)"},
        404: {"description": "Restaurant serving cuisine not found"},
        422: {"description": "The request body is invalid or missing required fields"}
    },
    description="Retrieves restaurants that serve the given cuisine")
async def filter_restaurants(current_user: CurrentUser, cuisine: str):
    validate_role(current_user, "customer", "admin")
    try:
        return await rService.get_restaurants_by_cuisine(RestaurantRepository(), cuisine)
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.post("",
    response_model=Restaurant,
    status_code = status.HTTP_201_CREATED,
    responses={
        201: {"description": "Successfully created a new restaurant"},
        400: {"description": "Current restaurant owner already has an associated restaurant"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a restaurant owner or admin)"},
        422: {"description": "The request body is invalid or missing required fields"}
    },
    description="Creates a new restaurant with the provided details, including name, address, and cuisine."
)
async def create_restaurants(
    current_user: CurrentUser,
    payload: RestaurantInput
):
    validate_role(current_user, "restaurant_owner", "admin")
    if isinstance(current_user, RestaurantOwner) and current_user.restaurant_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current restaurant owner already has an associated restaurant"
        )
    return await rService.create_restaurants(RestaurantRepository(), payload)

@router.get("/me",
    response_model=FullRestaurantOutput,
    responses={
        200: {"description": "Successfully retrieved restaurant details"},
        400: {"description": "Current restaurant owner does not have an associated restaurant"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a restaurant owner)"},
        404: {"description": "Restaurant not found"}
    },
    description="Retrieves the full details of the restaurant owned by the authenticated restaurant owner, including its name, address, cuisine, and menu items."
)
async def get_my_restaurant_info(current_user: CurrentRestaurantOwner):
    if current_user.restaurant_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current restaurant owner does not have an associated restaurant"
        )
    try:
        return await rService.get_full_restaurant_info(RestaurantRepository(), MenuItemRepository(), current_user.restaurant_id)
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch("/me",
    responses={
        200: {"description": "Successfully updated restaurant details"},
        400: {"description": "Current restaurant owner does not have an associated restaurant"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a restaurant owner)"},
        404: {"description": "Restaurant not found"},
        422: {"description": "Invalid update data"}
    },
    response_model=RestaurantOutput,
    description="Partially updates details of the restaurant owned by the authenticated restaurant owner, including up to its name, address and cuisine"
)
async def update_my_restaurant(
    current_user: CurrentRestaurantOwner,
    payload: RestaurantUpdate
):  
    if current_user.restaurant_id is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current restaurant owner does not have an associated restaurant")
    try:
        return await rService.update_restaurant(
            RestaurantRepository(), current_user.restaurant_id, payload
        )
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("/{restaurant_id}",
    response_model=FullRestaurantOutput,
    responses={
        200: {"description": "Successfully retrieved restaurant details"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not a customer or admin)"},
        404: {"description": "Restaurant not found"}
    },
    description="Retrieves the full details of a restaurant, including its name, address, cuisine, and menu items."
)
async def get_full_restaurant_info(
    current_user: CurrentUser,
    restaurant_id: str
):
    validate_role(current_user, "customer", "admin")
    try:
        return await rService.get_full_restaurant_info(RestaurantRepository(), MenuItemRepository(), restaurant_id)
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.patch("/{restaurant_id}",
    response_model = RestaurantOutput,
    responses ={
        200: {"description": "Successfully updated restaurant details"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to access the resource (is not an admin)"},
        404: {"description": "Restaurant not found"},
        422: {"description": "Invalid update data"}
    },
    description = "Partially updates details of a restaurant, including up to its name, address and cuisine" 
    )
async def update_restaurant_admin(
    current_admin: CurrentAdmin,
    restaurant_id: str,
    payload: RestaurantUpdate
):
    try:
        return await rService.update_restaurant(
            RestaurantRepository(), restaurant_id, payload
        )
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
