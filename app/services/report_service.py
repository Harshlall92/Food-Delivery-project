from typing import get_args
from decimal import Decimal

from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderStatus
from app.repositories.order_item_repository import OrderItemRepository


async def _get_orders(order_repository: OrderRepository, restaurant_id: str | None):
    """All orders, or only one restaurant's orders when restaurant_id is given."""
    orders = await order_repository.get_all()
    if restaurant_id is None:
        return orders
    return [order for order in orders if order.restaurant_id == restaurant_id]

async def get_order_status_counts(order_repository: OrderRepository, restaurant_id: str | None = None) -> dict[str, int]:
    counts = {}
    for status in get_args(OrderStatus):
        counts[status] = 0

    for order in await _get_orders(order_repository, restaurant_id):
        counts[order.status] += 1

    return counts

async def get_revenue_by_restaurant(order_repository: OrderRepository, restaurant_id: str | None = None) -> dict[str, Decimal]:
    revenue = {}

    for order in await _get_orders(order_repository, restaurant_id):
        if order.status != "delivered":
            continue

        if order.restaurant_id not in revenue:
            revenue[order.restaurant_id] = Decimal("0.00")

        revenue[order.restaurant_id] += order.total

    return revenue

async def get_top_menu_items(
        order_repository: OrderRepository,
        order_item_repository: OrderItemRepository,
        limit: int = 5,
        restaurant_id: str | None = None,
) -> list[dict]:
    counted_order_ids = set()
    for order in await _get_orders(order_repository, restaurant_id):
        if order.status != "cancelled":
            counted_order_ids.add(order.id)

    quantities = {}
    for item in await order_item_repository.get_all():
        if item.order_id not in counted_order_ids:
            continue

        if item.menu_item_id not in quantities:
            quantities[item.menu_item_id] = 0

        quantities[item.menu_item_id] += item.quantity

    ranked = sorted(quantities.items(), key=lambda pair: (-pair[1], pair[0]))

    top_items = []
    for menu_item_id, quantity in ranked[:limit]:
        top_items.append({"menu_item_id": menu_item_id, "quantity": quantity})

    return top_items