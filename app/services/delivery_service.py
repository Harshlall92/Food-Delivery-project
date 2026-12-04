from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.user_repository import UserRepository
from app.schemas.delivery import Delivery, DeliveryCreate, DeliveryDriverUpdate, DeliveryStatusUpdate
from app.schemas.order import OrderStatusUpdate
from app.services import order_service as oService
from app.services.authentication import CurrentUser
from app.services.exceptions import (
    ActiveDeliveryExistsError,
    DeliveryNotFoundError,
    DriverNotAssignedError,
    DriverNotFoundError,
    InvalidDeliveryTransitionError,
    InvalidRoleError,
    OrderNotFoundError,
    OrderNotReadyError,
)
_NEXT_STATUS = {
    "unassigned": "assigned",
    "assigned": "picked up",
    "picked up": "delivered",
}

_ORDER_STATUS_FOR = {
    "picked up": "picked up",
    "delivered": "delivered",
}

async def create_delivery(
        delivery_repository: DeliveryRepository,
        order_repository: OrderRepository,
        data: DeliveryCreate,
        current_user: CurrentUser,
        ) -> Delivery:

    order = await order_repository.get_by_id(data.order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {data.order_id} not found.")

    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise InvalidRoleError(f"Customer with id {current_user.id} does not own this order.")

    if order.status != "ready":
        raise OrderNotReadyError(f"Order with id {data.order_id} is not ready for delivery.")

    if await delivery_repository.get_active_by_order_id(data.order_id) is not None:
        raise ActiveDeliveryExistsError(f"Order with id {data.order_id} already has an active delivery.")

    delivery = Delivery(order_id=data.order_id, status="unassigned")

    await delivery_repository.add_record(delivery)

    return delivery

async def assign_driver(
        delivery_repository: DeliveryRepository,
        user_repository: UserRepository,
        delivery_id: str,
        data: DeliveryDriverUpdate,
        ) -> Delivery:

    delivery = await delivery_repository.get_by_id(delivery_id)
    if delivery is None:
        raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found.")

    if delivery.status not in ("unassigned", "assigned"):
        raise InvalidDeliveryTransitionError(
            f"Delivery with id {delivery_id} is already {delivery.status}, so its driver cannot be changed."
        )

    driver = await user_repository.get_by_id(data.driver_id)
    if driver is None or driver.role != "driver" or not driver.active:
        raise DriverNotFoundError(f"Active driver with id {data.driver_id} not found.")

    updated = await delivery_repository.update_record(
        delivery_id, delivery.model_copy(update={"driver_id": data.driver_id, "status": "assigned"})
    )
    if updated is None:
        raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found for update.")
    return updated

async def update_delivery_status(
        delivery_repository: DeliveryRepository,
        order_repository: OrderRepository,
        delivery_id: str,
        data: DeliveryStatusUpdate,
        current_user: CurrentUser,
        ) -> Delivery:

    delivery = await delivery_repository.get_by_id(delivery_id)
    if delivery is None:
        raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found.")

    if current_user.role == "driver" and delivery.driver_id != current_user.id:
        raise InvalidRoleError(f"Driver with id {current_user.id} is not assigned to this delivery.")

    if data.status == "picked up" and delivery.driver_id is None:
        raise DriverNotAssignedError(f"Delivery with id {delivery_id} has no driver, so it cannot be picked up.")

    if data.status not in _ORDER_STATUS_FOR or _NEXT_STATUS.get(delivery.status) != data.status:
        raise InvalidDeliveryTransitionError(
            f"Delivery with id {delivery_id} cannot move from {delivery.status} to {data.status}."
        )

    await oService.update_order_status(
        order_repository, delivery.order_id, OrderStatusUpdate(status=_ORDER_STATUS_FOR[data.status]), current_user
    )

    updated = await delivery_repository.update_record(delivery_id, delivery.model_copy(update={"status": data.status}))
    if updated is None:
        raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found for update.")
    return updated


async def get_delivery(
        delivery_repository: DeliveryRepository,
        order_repository: OrderRepository,
        current_user: CurrentUser,
        delivery_id: str,
        ) -> Delivery:

    delivery = await delivery_repository.get_by_id(delivery_id)
    if delivery is None:
        raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found.")

    if current_user.role == "customer":
        order = await order_repository.get_by_id(delivery.order_id)
        if order is None or order.customer_id != current_user.id:
            raise InvalidRoleError(f"Customer with id {current_user.id} does not own this delivery.")

    if current_user.role == "driver" and delivery.driver_id != current_user.id:
        raise InvalidRoleError(f"Driver with id {current_user.id} is not assigned to this delivery.")

    return delivery

