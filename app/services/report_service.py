from typing import get_args
from decimal import Decimal

from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderStatus
from app.repositories.order_item_repository import OrderItemRepository


async def get_order_status_counts(order_repository: OrderRepository) -> dict[str, int]:
    counts = {}
    for status in get_args(OrderStatus):
        counts[status] = 0

    orders = await order_repository.get_all()
    for order in orders:
        counts[order.status] += 1

    return counts

async def get_revenue_by_restaurant(order_repository: OrderRepository) -> dict[str, Decimal]:
    revenue = {}

    orders = await order_repository.get_all()
    for order in orders:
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
) -> list[dict]:
    cancelled_order_ids = []
    for order in await order_repository.get_all():
        if order.status == "cancelled":
            cancelled_order_ids.append(order.id)

    quantities = {}
    for item in await order_item_repository.get_all():
        if item.order_id in cancelled_order_ids:
            continue

        if item.menu_item_id not in quantities:
            quantities[item.menu_item_id] = 0

        quantities[item.menu_item_id] += item.quantity

    ranked = sorted(quantities.items(), key=lambda pair: (-pair[1], pair[0]))

    top_items = []
    for menu_item_id, quantity in ranked[:limit]:
        top_items.append({"menu_item_id": menu_item_id, "quantity": quantity})

    return top_items