from datetime import datetime

from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.user_repository import UserRepository
from app.schemas.delivery import Delivery, DeliveryCreate, DeliveryDriverUpdate, DeliveryStatus, DeliveryStatusUpdate
from app.schemas.order import OrderStatus, OrderStatusUpdate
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

# The delivery lifecycle. Each status can only move to the next one.
DELIVERY_STATUS_TRANSITIONS: dict[DeliveryStatus, set[DeliveryStatus]] = {
    "unassigned": {"assigned"},
    "assigned": {"picked up"},
    "picked up": {"delivered"},
    "delivered": set(),
}

# The order status a delivery must be created from.
# Together with the map below, this must match order_service.DELIVERY_ONLY_TRANSITIONS.
DELIVERABLE_ORDER_STATUS: OrderStatus = "ready"

# The delivery statuses that PATCH /status can set, and the order status each one moves the order to.
# "assigned" is missing on purpose: it is only set by assigning a driver, and it doesn't change the order.
ORDER_STATUS_FOR_DELIVERY_STATUS: dict[DeliveryStatus, OrderStatus] = {
    "picked up": "picked up",
    "delivered": "delivered",
}


def validate_delivery_transition(current: DeliveryStatus, new: DeliveryStatus) -> None:
    allowed = DELIVERY_STATUS_TRANSITIONS[current]
    if new not in allowed:
        allowed_text = ", ".join(sorted(allowed)) if allowed else "none, it is a final status"
        raise InvalidDeliveryTransitionError(
            f"Cannot change delivery status from '{current}' to '{new}'. Allowed next statuses: {allowed_text}."
        )


async def create_delivery(
        delivery_repository: DeliveryRepository,
        order_repository: OrderRepository,
        data: DeliveryCreate,
        current_user: CurrentUser,
        ) -> Delivery:

    order = await order_repository.get_by_id(data.order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {data.order_id} not found.")

    if current_user.role == "restaurant_owner" and order.restaurant_id != current_user.restaurant_id:
        raise InvalidRoleError(f"Restaurant owner with id {current_user.id} does not own the restaurant for this order.")

    if order.status != DELIVERABLE_ORDER_STATUS:
        raise OrderNotReadyError(
            f"Order with id {data.order_id} is '{order.status}', so it cannot be delivered yet. "
            f"Only '{DELIVERABLE_ORDER_STATUS}' orders can be delivered."
        )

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

    # A driver can be changed until the delivery is picked up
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

    # Every check below runs before anything is written
    if data.status == "picked up" and delivery.driver_id is None:
        raise DriverNotAssignedError(f"Delivery with id {delivery_id} has no driver, so it cannot be picked up.")

    if data.status not in ORDER_STATUS_FOR_DELIVERY_STATUS:
        raise InvalidDeliveryTransitionError(
            f"Delivery status cannot be set to '{data.status}' here. "
            "Assign a driver to move a delivery from unassigned to assigned."
        )

    validate_delivery_transition(delivery.status, data.status)

    order = await order_repository.get_by_id(delivery.order_id)
    if order is None:
        raise OrderNotFoundError(f"Order with id {delivery.order_id} not found.")

    # The order moves first. update_order_status raises before it writes anything
    # if the order isn't in the status this delivery move needs (see DELIVERY_ONLY_TRANSITIONS).
    await oService.update_order_status(
        order_repository,
        order.id,
        OrderStatusUpdate(status=ORDER_STATUS_FOR_DELIVERY_STATUS[data.status]),
        current_user,
        via_delivery=True,
    )

    changes: dict[str, object] = {"status": data.status}
    if data.status == "delivered":
        changes["end_time"] = datetime.now()

    try:
        updated = await delivery_repository.update_record(delivery_id, delivery.model_copy(update=changes))
        if updated is None:
            raise DeliveryNotFoundError(f"Delivery with id {delivery_id} not found for update.")
    except Exception:
        # Put the order back so the order and its delivery never disagree
        await order_repository.update_record(order.id, order)
        raise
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

    if current_user.role == "restaurant_owner":
        order = await order_repository.get_by_id(delivery.order_id)
        if order is None or order.restaurant_id != current_user.restaurant_id:
            raise InvalidRoleError(
                f"Restaurant owner with id {current_user.id} does not own the restaurant for this delivery's order."
            )

    if current_user.role == "driver" and delivery.driver_id != current_user.id:
        raise InvalidRoleError(f"Driver with id {current_user.id} is not assigned to this delivery.")

    return delivery
