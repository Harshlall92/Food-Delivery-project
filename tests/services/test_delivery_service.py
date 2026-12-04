from typing import get_args

import pytest

from app.schemas.delivery import DeliveryCreate, DeliveryDriverUpdate, DeliveryStatus, DeliveryStatusUpdate
from app.schemas.order import OrderStatus, OrderStatusUpdate
from app.services import delivery_service, order_service
from app.services.exceptions import (
    ActiveDeliveryExistsError,
    DeliveryNotFoundError,
    DriverNotAssignedError,
    DriverNotFoundError,
    InvalidDeliveryTransitionError,
    InvalidOrderTransitionError,
    InvalidRoleError,
    OrderNotFoundError,
    OrderNotReadyError,
)
from tests.util.builders import (
    create_test_admin,
    create_test_customer,
    create_test_delivery,
    create_test_driver,
    create_test_order,
    create_test_restaurant_owner,
)
from tests.util.fixtures import anyio_backend, delivery_repository, order_repository, user_repository

ALL_ORDER_STATUSES = list(get_args(OrderStatus))
ALL_DELIVERY_STATUSES = list(get_args(DeliveryStatus))


async def seed(order_repository, delivery_repository, *, order_status="ready", delivery_status="assigned", driver=None):
    """An order and its delivery. A driver is attached unless the delivery is unassigned."""
    order = create_test_order(status=order_status)
    await order_repository.add_record(order)
    if driver is None:
        driver = create_test_driver(email="driver@example.com")
    driver_id = None if delivery_status == "unassigned" else driver.id
    delivery = create_test_delivery(order_id=order.id, driver_id=driver_id, status=delivery_status)
    await delivery_repository.add_record(delivery)
    return order, delivery, driver


async def order_status_of(order_repository, order):
    return (await order_repository.get_by_id(order.id)).status


async def delivery_of(delivery_repository, delivery):
    return await delivery_repository.get_by_id(delivery.id)


class TestDeliveryAndOrderTransitionsMatch:
    """The delivery workflow and the order workflow describe the same journey. These fail if one drifts from the other."""

    def test_delivery_moves_are_exactly_the_orders_delivery_only_moves(self):
        driven = set()
        for current, allowed in delivery_service.DELIVERY_STATUS_TRANSITIONS.items():
            for new in allowed:
                if new in delivery_service.ORDER_STATUS_FOR_DELIVERY_STATUS:
                    # the order is in the status the previous delivery step left it in (ready before pickup)
                    before = delivery_service.ORDER_STATUS_FOR_DELIVERY_STATUS.get(current, delivery_service.DELIVERABLE_ORDER_STATUS)
                    driven.add((before, delivery_service.ORDER_STATUS_FOR_DELIVERY_STATUS[new]))

        assert driven == order_service.DELIVERY_ONLY_TRANSITIONS

    @pytest.mark.parametrize("current, new", sorted(order_service.DELIVERY_ONLY_TRANSITIONS))
    def test_every_delivery_only_order_move_is_allowed_by_the_order_workflow(self, current, new):
        order_service.validate_status_transition(current, new, via_delivery=True)

    def test_every_delivery_status_has_a_transition_entry(self):
        assert set(delivery_service.DELIVERY_STATUS_TRANSITIONS) == set(ALL_DELIVERY_STATUSES)

    def test_delivered_is_final_like_the_order_status(self):
        assert delivery_service.DELIVERY_STATUS_TRANSITIONS["delivered"] == set()
        assert order_service.ORDER_STATUS_TRANSITIONS["delivered"] == set()

    def test_status_names_are_shared(self):
        # the delivery steps that move the order use the order's own status names
        assert set(delivery_service.ORDER_STATUS_FOR_DELIVERY_STATUS.values()) <= set(ALL_ORDER_STATUSES)
        assert {"picked up", "delivered"} <= set(ALL_DELIVERY_STATUSES)


class TestValidateDeliveryTransition:

    @pytest.mark.parametrize("current, new", [
        ("unassigned", "assigned"), ("assigned", "picked up"), ("picked up", "delivered"),
    ])
    def test_allows_every_forward_step(self, current, new):
        delivery_service.validate_delivery_transition(current, new)

    @pytest.mark.parametrize("current, new", [
        ("unassigned", "picked up"), ("unassigned", "delivered"), ("assigned", "delivered"),   # skipping ahead
        ("picked up", "assigned"), ("delivered", "picked up"), ("assigned", "unassigned"),    # going backward
        ("assigned", "assigned"), ("delivered", "delivered"),                                 # staying put
    ])
    def test_rejects_everything_else(self, current, new):
        with pytest.raises(InvalidDeliveryTransitionError, match=f"Cannot change delivery status from '{current}' to '{new}'"):
            delivery_service.validate_delivery_transition(current, new)

    def test_message_lists_the_allowed_next_status(self):
        with pytest.raises(InvalidDeliveryTransitionError, match="Allowed next statuses: picked up"):
            delivery_service.validate_delivery_transition("assigned", "delivered")

    def test_final_status_says_it_is_final(self):
        with pytest.raises(InvalidDeliveryTransitionError, match="it is a final status"):
            delivery_service.validate_delivery_transition("delivered", "picked up")


class TestCreateDelivery:

    owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id="restaurant_1")
    admin = create_test_admin(email="admin@example.com")

    async def create(self, order_repository, delivery_repository, order, user=None):
        return await delivery_service.create_delivery(
            delivery_repository, order_repository, DeliveryCreate(order_id=order.id), user or self.owner
        )

    @pytest.mark.anyio
    async def test_creates_unassigned_delivery_for_a_ready_order(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)

        delivery = await self.create(order_repository, delivery_repository, order)

        assert delivery.order_id == order.id
        assert delivery.status == "unassigned"
        assert delivery.driver_id is None
        assert delivery.end_time is None
        assert await delivery_repository.get_by_id(delivery.id) == delivery

    @pytest.mark.anyio
    async def test_creating_a_delivery_does_not_move_the_order(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)

        await self.create(order_repository, delivery_repository, order)

        assert await order_status_of(order_repository, order) == "ready"

    @pytest.mark.anyio
    @pytest.mark.parametrize("order_status", [s for s in ALL_ORDER_STATUSES if s != "ready"])
    async def test_only_ready_orders_can_be_delivered(self, order_repository, delivery_repository, order_status):
        order = create_test_order(restaurant_id="restaurant_1", status=order_status)
        await order_repository.add_record(order)

        with pytest.raises(OrderNotReadyError):
            await self.create(order_repository, delivery_repository, order)

        assert await delivery_repository.get_all() == []

    @pytest.mark.anyio
    async def test_rejects_a_second_active_delivery(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)
        await delivery_repository.add_record(create_test_delivery(order_id=order.id, status="unassigned"))

        with pytest.raises(ActiveDeliveryExistsError):
            await self.create(order_repository, delivery_repository, order)

        assert len(await delivery_repository.get_all()) == 1

    @pytest.mark.anyio
    async def test_unknown_order(self, order_repository, delivery_repository):
        with pytest.raises(OrderNotFoundError):
            await delivery_service.create_delivery(delivery_repository, order_repository, DeliveryCreate(order_id="missing"), self.owner)

    @pytest.mark.anyio
    async def test_owner_must_own_the_orders_restaurant(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="another_restaurant", status="ready")
        await order_repository.add_record(order)

        with pytest.raises(InvalidRoleError):
            await self.create(order_repository, delivery_repository, order)

        assert await delivery_repository.get_all() == []

    @pytest.mark.anyio
    async def test_owner_without_a_restaurant_cannot_create(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)
        homeless_owner = create_test_restaurant_owner(email="homeless@example.com", restaurant_id=None)

        with pytest.raises(InvalidRoleError):
            await self.create(order_repository, delivery_repository, order, user=homeless_owner)

    @pytest.mark.anyio
    async def test_admin_can_create_for_any_restaurant(self, order_repository, delivery_repository):
        order = create_test_order(restaurant_id="another_restaurant", status="ready")
        await order_repository.add_record(order)

        delivery = await self.create(order_repository, delivery_repository, order, user=self.admin)

        assert delivery.order_id == order.id and delivery.status == "unassigned"


class TestAssignDriver:

    @pytest.mark.anyio
    async def test_assigns_an_active_driver(self, order_repository, delivery_repository, user_repository):
        order, delivery, _ = await seed(order_repository, delivery_repository, delivery_status="unassigned")
        driver = create_test_driver(email="d1@example.com")
        await user_repository.add_record(driver)

        result = await delivery_service.assign_driver(delivery_repository, user_repository, delivery.id, DeliveryDriverUpdate(driver_id=driver.id))

        assert result.driver_id == driver.id
        assert result.status == "assigned"
        assert (await delivery_of(delivery_repository, delivery)).driver_id == driver.id
        assert await order_status_of(order_repository, order) == "ready"   # assigning never moves the order

    @pytest.mark.anyio
    async def test_driver_can_be_changed_before_pickup(self, order_repository, delivery_repository, user_repository):
        _, delivery, old_driver = await seed(order_repository, delivery_repository, delivery_status="assigned")
        new_driver = create_test_driver(email="d2@example.com")
        await user_repository.add_record(new_driver)

        result = await delivery_service.assign_driver(delivery_repository, user_repository, delivery.id, DeliveryDriverUpdate(driver_id=new_driver.id))

        assert result.driver_id == new_driver.id and result.driver_id != old_driver.id
        assert result.status == "assigned"

    @pytest.mark.anyio
    @pytest.mark.parametrize("status", ["picked up", "delivered"])
    async def test_driver_cannot_be_changed_after_pickup(self, order_repository, delivery_repository, user_repository, status):
        _, delivery, old_driver = await seed(order_repository, delivery_repository, order_status=status, delivery_status=status)
        new_driver = create_test_driver(email="d2@example.com")
        await user_repository.add_record(new_driver)

        with pytest.raises(InvalidDeliveryTransitionError):
            await delivery_service.assign_driver(delivery_repository, user_repository, delivery.id, DeliveryDriverUpdate(driver_id=new_driver.id))

        stored = await delivery_of(delivery_repository, delivery)
        assert stored.driver_id == old_driver.id and stored.status == status

    @pytest.mark.anyio
    @pytest.mark.parametrize("kind", ["missing", "inactive driver", "customer", "restaurant owner", "admin"])
    async def test_only_an_existing_active_driver_can_be_assigned(self, order_repository, delivery_repository, user_repository, kind):
        _, delivery, _ = await seed(order_repository, delivery_repository, delivery_status="unassigned")
        users = {
            "inactive driver": create_test_driver(email="x1@example.com", active=False),
            "customer": create_test_customer(email="x2@example.com"),
            "restaurant owner": create_test_restaurant_owner(email="x3@example.com"),
            "admin": create_test_admin(email="x4@example.com"),
        }
        driver_id = "missing"
        if kind != "missing":
            await user_repository.add_record(users[kind])
            driver_id = users[kind].id

        with pytest.raises(DriverNotFoundError):
            await delivery_service.assign_driver(delivery_repository, user_repository, delivery.id, DeliveryDriverUpdate(driver_id=driver_id))

        stored = await delivery_of(delivery_repository, delivery)
        assert stored.driver_id is None and stored.status == "unassigned"

    @pytest.mark.anyio
    async def test_unknown_delivery(self, delivery_repository, user_repository):
        with pytest.raises(DeliveryNotFoundError):
            await delivery_service.assign_driver(delivery_repository, user_repository, "missing", DeliveryDriverUpdate(driver_id="d"))


class TestUpdateDeliveryStatus:

    admin = create_test_admin()

    async def update(self, order_repository, delivery_repository, delivery, status, user=None):
        return await delivery_service.update_delivery_status(
            delivery_repository, order_repository, delivery.id, DeliveryStatusUpdate(status=status), user or self.admin
        )

    @pytest.mark.anyio
    async def test_pickup_moves_delivery_and_order_together(self, order_repository, delivery_repository):
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status="ready", delivery_status="assigned")

        result = await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert result.status == "picked up"
        assert (await delivery_of(delivery_repository, delivery)).status == "picked up"
        assert await order_status_of(order_repository, order) == "picked up"
        assert result.end_time is None

    @pytest.mark.anyio
    async def test_delivering_moves_delivery_and_order_together_and_sets_end_time(self, order_repository, delivery_repository):
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status="picked up", delivery_status="picked up")

        result = await self.update(order_repository, delivery_repository, delivery, "delivered")

        assert result.status == "delivered"
        assert result.end_time is not None and result.end_time >= result.start_time
        stored = await delivery_of(delivery_repository, delivery)
        assert stored.status == "delivered" and stored.end_time is not None
        assert await order_status_of(order_repository, order) == "delivered"

    @pytest.mark.anyio
    async def test_whole_journey_keeps_order_and_delivery_in_step(self, order_repository, delivery_repository, user_repository):
        owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id="restaurant_1")
        driver = create_test_driver(email="driver@example.com")
        await user_repository.add_record(driver)
        order = create_test_order(restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)

        delivery = await delivery_service.create_delivery(delivery_repository, order_repository, DeliveryCreate(order_id=order.id), owner)
        steps = [("unassigned", "ready")]
        await delivery_service.assign_driver(delivery_repository, user_repository, delivery.id, DeliveryDriverUpdate(driver_id=driver.id))
        steps.append(((await delivery_of(delivery_repository, delivery)).status, await order_status_of(order_repository, order)))
        for status in ("picked up", "delivered"):
            await self.update(order_repository, delivery_repository, delivery, status, user=driver)
            steps.append(((await delivery_of(delivery_repository, delivery)).status, await order_status_of(order_repository, order)))

        assert steps == [("unassigned", "ready"), ("assigned", "ready"), ("picked up", "picked up"), ("delivered", "delivered")]

    @pytest.mark.anyio
    async def test_pickup_needs_a_driver(self, order_repository, delivery_repository):
        order, delivery, _ = await seed(order_repository, delivery_repository, delivery_status="unassigned")

        with pytest.raises(DriverNotAssignedError):
            await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert (await delivery_of(delivery_repository, delivery)).status == "unassigned"
        assert await order_status_of(order_repository, order) == "ready"

    @pytest.mark.anyio
    @pytest.mark.parametrize("delivery_status, order_status, requested", [
        ("assigned", "ready", "delivered"),             # skipping pickup
        ("picked up", "picked up", "picked up"),        # repeating a step
        ("delivered", "delivered", "picked up"),        # leaving a final status
        ("delivered", "delivered", "delivered"),
    ])
    async def test_invalid_moves_change_nothing(self, order_repository, delivery_repository, delivery_status, order_status, requested):
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status=order_status, delivery_status=delivery_status)
        before = await delivery_of(delivery_repository, delivery)

        with pytest.raises(InvalidDeliveryTransitionError):
            await self.update(order_repository, delivery_repository, delivery, requested)

        assert await delivery_of(delivery_repository, delivery) == before
        assert await order_status_of(order_repository, order) == order_status

    @pytest.mark.anyio
    @pytest.mark.parametrize("requested", ["unassigned", "assigned"])
    async def test_this_endpoint_does_not_set_unassigned_or_assigned(self, order_repository, delivery_repository, requested):
        order, delivery, _ = await seed(order_repository, delivery_repository, delivery_status="unassigned")

        with pytest.raises(InvalidDeliveryTransitionError, match="Assign a driver"):
            await self.update(order_repository, delivery_repository, delivery, requested)

        assert (await delivery_of(delivery_repository, delivery)).status == "unassigned"

    @pytest.mark.anyio
    @pytest.mark.parametrize("order_status", ["pending", "confirmed", "preparing", "delivered", "cancelled"])
    async def test_refused_by_the_order_leaves_delivery_unchanged(self, order_repository, delivery_repository, order_status):
        # Not reachable through the API (an order can't leave 'ready' except via its delivery), but if the data is
        # ever out of step the order's own rules still win and the delivery is not touched.
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status=order_status, delivery_status="assigned")

        with pytest.raises(InvalidOrderTransitionError):
            await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert (await delivery_of(delivery_repository, delivery)).status == "assigned"
        assert await order_status_of(order_repository, order) == order_status

    @pytest.mark.anyio
    async def test_order_is_put_back_if_the_delivery_cannot_be_saved(self, order_repository, delivery_repository, monkeypatch):
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status="ready", delivery_status="assigned")

        async def lost(*args, **kwargs):
            return None
        monkeypatch.setattr(delivery_repository, "update_record", lost)

        with pytest.raises(DeliveryNotFoundError):
            await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert await order_status_of(order_repository, order) == "ready"

    @pytest.mark.anyio
    async def test_order_is_put_back_if_saving_the_delivery_raises(self, order_repository, delivery_repository, monkeypatch):
        order, delivery, _ = await seed(order_repository, delivery_repository, order_status="ready", delivery_status="assigned")

        async def broken(*args, **kwargs):
            raise OSError("disk full")
        monkeypatch.setattr(delivery_repository, "update_record", broken)

        with pytest.raises(OSError):
            await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert await order_status_of(order_repository, order) == "ready"

    @pytest.mark.anyio
    async def test_assigned_driver_can_update(self, order_repository, delivery_repository):
        order, delivery, driver = await seed(order_repository, delivery_repository)

        result = await self.update(order_repository, delivery_repository, delivery, "picked up", user=driver)

        assert result.status == "picked up"

    @pytest.mark.anyio
    async def test_other_driver_cannot_update(self, order_repository, delivery_repository):
        order, delivery, _ = await seed(order_repository, delivery_repository)
        other = create_test_driver(email="other@example.com")

        with pytest.raises(InvalidRoleError):
            await self.update(order_repository, delivery_repository, delivery, "picked up", user=other)

        assert (await delivery_of(delivery_repository, delivery)).status == "assigned"
        assert await order_status_of(order_repository, order) == "ready"

    @pytest.mark.anyio
    async def test_unknown_delivery(self, order_repository, delivery_repository):
        with pytest.raises(DeliveryNotFoundError):
            await delivery_service.update_delivery_status(
                delivery_repository, order_repository, "missing", DeliveryStatusUpdate(status="picked up"), self.admin
            )

    @pytest.mark.anyio
    async def test_missing_order(self, order_repository, delivery_repository):
        delivery = create_test_delivery(order_id="no_such_order", driver_id="d", status="assigned")
        await delivery_repository.add_record(delivery)

        with pytest.raises(OrderNotFoundError):
            await self.update(order_repository, delivery_repository, delivery, "picked up")

        assert (await delivery_of(delivery_repository, delivery)).status == "assigned"

    @pytest.mark.anyio
    async def test_the_order_workflow_alone_still_cannot_do_delivery_moves(self, order_repository):
        # The delivery-only flag is opt-in, so PATCH /api/orders can never do these two moves
        order = create_test_order(status="ready")
        await order_repository.add_record(order)

        with pytest.raises(InvalidOrderTransitionError, match="through the order's delivery"):
            await order_service.update_order_status(
                order_repository, order.id, OrderStatusUpdate(status="picked up"), self.admin
            )

        assert await order_status_of(order_repository, order) == "ready"


class TestGetDelivery:

    @pytest.mark.anyio
    async def test_returns_the_delivery_to_its_customer_restaurant_owner_driver_and_an_admin(self, order_repository, delivery_repository):
        customer = create_test_customer(email="customer@example.com")
        owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id="restaurant_1")
        order = create_test_order(customer_id=customer.id, restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)
        driver = create_test_driver(email="driver@example.com")
        delivery = create_test_delivery(order_id=order.id, driver_id=driver.id, status="assigned")
        await delivery_repository.add_record(delivery)

        for user in (customer, owner, driver, create_test_admin()):
            assert await delivery_service.get_delivery(delivery_repository, order_repository, user, delivery.id) == delivery

    @pytest.mark.anyio
    async def test_other_customer_other_owner_and_other_driver_are_refused(self, order_repository, delivery_repository):
        customer = create_test_customer(email="customer@example.com")
        order = create_test_order(customer_id=customer.id, restaurant_id="restaurant_1", status="ready")
        await order_repository.add_record(order)
        delivery = create_test_delivery(order_id=order.id, driver_id="assigned_driver", status="assigned")
        await delivery_repository.add_record(delivery)

        strangers = (
            create_test_customer(email="other@example.com"),
            create_test_restaurant_owner(email="otherowner@example.com", restaurant_id="restaurant_2"),
            create_test_restaurant_owner(email="homeless@example.com", restaurant_id=None),
            create_test_driver(email="otherdriver@example.com"),
        )
        for stranger in strangers:
            with pytest.raises(InvalidRoleError):
                await delivery_service.get_delivery(delivery_repository, order_repository, stranger, delivery.id)

    @pytest.mark.anyio
    async def test_unknown_delivery(self, order_repository, delivery_repository):
        with pytest.raises(DeliveryNotFoundError):
            await delivery_service.get_delivery(delivery_repository, order_repository, create_test_admin(), "missing")
