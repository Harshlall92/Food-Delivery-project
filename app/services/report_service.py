from typing import get_args

from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderStatus


async def get_order_status_counts(order_repository: OrderRepository) -> dict[str, int]:
    counts = {}
    for status in get_args(OrderStatus):
        counts[status] = 0

    orders = await order_repository.get_all()
    for order in orders:
        counts[order.status] += 1

    return counts