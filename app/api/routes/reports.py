from decimal import Decimal
from app.services.authentication import CurrentUser, validate_role
from fastapi import APIRouter, Query

from app.repositories.order_item_repository import OrderItemRepository
from app.repositories.order_repository import OrderRepository
from app.services import report_service

router = APIRouter(
    prefix="/api/reports",
    tags=["reports"],
)


@router.get(
    "/order-status-counts",
    response_model=dict[str, int],
    summary="Count orders by status",
    description="Returns how many orders are in each status. Statuses with no orders show 0.",
    responses={200: {"description": "A count for every order status"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not an admin or restaurant owner"},},
)
async def get_order_status_counts(current_user: CurrentUser):
    validate_role(current_user, "restaurant_owner", "admin")
    return await report_service.get_order_status_counts(OrderRepository())


@router.get(
    "/revenue-by-restaurant",
    response_model=dict[str, Decimal],
    summary="Revenue per restaurant",
    description="Adds up the total of delivered orders for each restaurant. Cancelled and unfinished orders are not counted.",
    responses={200: {"description": "Revenue per restaurant id (empty if there are no delivered orders)"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not an admin or restaurant owner"},},
)
async def get_revenue_by_restaurant(current_user: CurrentUser):
    validate_role(current_user, "restaurant_owner", "admin")
    return await report_service.get_revenue_by_restaurant(OrderRepository())


@router.get(
    "/top-menu-items",
    response_model=list[dict],
    summary="Most ordered menu items",
    description="Ranks menu items by total quantity ordered, excluding cancelled orders. Ties are sorted by menu item id.",
    responses={200: {"description": "Top menu items (empty if there are no orders)"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not an admin or restaurant owner"},},
)
async def get_top_menu_items(current_user: CurrentUser, limit: int = Query(5, ge=1)):
    validate_role(current_user, "restaurant_owner", "admin")
    return await report_service.get_top_menu_items(OrderRepository(), OrderItemRepository(), limit)