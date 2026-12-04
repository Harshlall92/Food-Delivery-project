import asyncio

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from tests.util.builders import *
from tests.util.fixtures import *
from tests.util.helpers import add_delivery_to_repository, add_order_to_repository, add_user_to_repository, auth_header

client = TestClient(app)


@pytest.fixture(autouse=True)
def empty_data_files(choose_repositories, mocked_delivery_repository):
    """Every test starts with its own empty users, orders and deliveries."""


class DeliveryEnvironment:

    def __init__(self):
        self.customer = create_test_customer(email="customer@example.com")
        self.other_customer = create_test_customer(email="othercustomer@example.com")
        self.driver = create_test_driver(email="driver@example.com")
        self.other_driver = create_test_driver(email="otherdriver@example.com")
        self.inactive_driver = create_test_driver(email="inactivedriver@example.com", active=False)
        self.restaurant_id = "restaurant_1"
        self.owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id=self.restaurant_id)
        self.other_owner = create_test_restaurant_owner(email="otherowner@example.com", restaurant_id="restaurant_2")
        self.homeless_owner = create_test_restaurant_owner(email="homeless@example.com", restaurant_id=None)
        self.admin = create_test_admin(email="admin@example.com")
        for user in (self.customer, self.other_customer, self.driver, self.other_driver, self.inactive_driver,
                     self.owner, self.other_owner, self.homeless_owner, self.admin):
            add_user_to_repository(user)

    def add_order(self, order_status="ready", customer=None, restaurant_id=None):
        order = create_test_order(
            customer_id=(customer or self.customer).id,
            restaurant_id=restaurant_id or self.restaurant_id,
            status=order_status,
        )
        add_order_to_repository(order)
        return order

    def add_delivery(self, order, delivery_status="assigned", driver="default"):
        driver = self.driver if driver == "default" else driver
        driver_id = None if delivery_status == "unassigned" or driver is None else driver.id
        delivery = create_test_delivery(order_id=order.id, driver_id=driver_id, status=delivery_status)
        add_delivery_to_repository(delivery)
        return delivery


@pytest.fixture
def env():
    return DeliveryEnvironment()


def order_status(order) -> str:
    return asyncio.run(OrderRepository().get_by_id(order.id)).status


def stored_delivery(delivery):
    return asyncio.run(DeliveryRepository().get_by_id(delivery.id))


class TestDeliveryRoutesAreRegistered:

    def test_all_four_delivery_routes_are_in_the_docs(self):
        paths = client.get("/openapi.json").json()["paths"]

        assert "post" in paths["/api/deliveries"]
        assert "get" in paths["/api/deliveries/{delivery_id}"]
        assert "patch" in paths["/api/deliveries/{delivery_id}/driver"]
        assert "patch" in paths["/api/deliveries/{delivery_id}/status"]


class TestCreateDelivery:

    def post(self, order_id, user=None):
        headers = auth_header(user) if user is not None else {}
        return client.post("/api/deliveries", json={"order_id": order_id}, headers=headers)

    def test_restaurant_owner_creates_a_delivery_for_their_ready_order(self, env):
        order = env.add_order("ready")

        response = self.post(order.id, env.owner)

        assert response.status_code == status.HTTP_201_CREATED
        body = response.json()
        assert body["order_id"] == order.id
        assert body["status"] == "unassigned"
        assert body["driver_id"] is None
        assert body["end_time"] is None
        assert order_status(order) == "ready"

    def test_admin_can_create_for_any_restaurant(self, env):
        order = env.add_order("ready", restaurant_id="some_other_restaurant")

        assert self.post(order.id, env.admin).status_code == status.HTTP_201_CREATED

    @pytest.mark.parametrize("current", ["pending", "confirmed", "preparing", "picked up", "delivered", "cancelled"])
    def test_order_must_be_ready(self, env, current):
        order = env.add_order(current)

        response = self.post(order.id, env.owner)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert order_status(order) == current

    def test_second_active_delivery_is_rejected(self, env):
        order = env.add_order("ready")
        env.add_delivery(order, "unassigned")

        assert self.post(order.id, env.owner).status_code == status.HTTP_409_CONFLICT

    @pytest.mark.parametrize("user", ["other_owner", "homeless_owner"])
    def test_owner_cannot_deliver_another_restaurants_order(self, env, user):
        order = env.add_order("ready")

        response = self.post(order.id, getattr(env, user))

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert asyncio.run(DeliveryRepository().get_all()) == []

    @pytest.mark.parametrize("user", ["customer", "driver"])
    def test_customers_and_drivers_cannot_create(self, env, user):
        order = env.add_order("ready")

        response = self.post(order.id, getattr(env, user))

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert asyncio.run(DeliveryRepository().get_all()) == []

    def test_unknown_order(self, env):
        assert self.post("missing", env.owner).status_code == status.HTTP_404_NOT_FOUND

    def test_unauthenticated(self, env):
        order = env.add_order("ready")

        assert self.post(order.id).status_code == status.HTTP_401_UNAUTHORIZED

    def test_missing_order_id_is_a_validation_error(self, env):
        response = client.post("/api/deliveries", json={}, headers=auth_header(env.owner))

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestAssignDriver:

    def test_admin_assigns_an_active_driver(self, env):
        order = env.add_order("ready")
        delivery = env.add_delivery(order, "unassigned")

        response = client.patch(f"/api/deliveries/{delivery.id}/driver", json={"driver_id": env.driver.id}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["driver_id"] == env.driver.id
        assert response.json()["status"] == "assigned"
        assert order_status(order) == "ready"

    @pytest.mark.parametrize("user", ["customer", "driver", "owner"])
    def test_only_admins_can_assign(self, env, user):
        delivery = env.add_delivery(env.add_order("ready"), "unassigned")

        response = client.patch(f"/api/deliveries/{delivery.id}/driver", json={"driver_id": env.driver.id}, headers=auth_header(getattr(env, user)))

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert stored_delivery(delivery).driver_id is None

    @pytest.mark.parametrize("driver_id", ["missing", "inactive_driver", "customer", "admin"])
    def test_driver_must_exist_be_active_and_be_a_driver(self, env, driver_id):
        delivery = env.add_delivery(env.add_order("ready"), "unassigned")
        chosen = getattr(env, driver_id).id if driver_id != "missing" else "missing"

        response = client.patch(f"/api/deliveries/{delivery.id}/driver", json={"driver_id": chosen}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert stored_delivery(delivery).status == "unassigned"

    @pytest.mark.parametrize("current, order_state", [("picked up", "picked up"), ("delivered", "delivered")])
    def test_driver_cannot_change_after_pickup(self, env, current, order_state):
        delivery = env.add_delivery(env.add_order(order_state), current)

        response = client.patch(f"/api/deliveries/{delivery.id}/driver", json={"driver_id": env.other_driver.id}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_409_CONFLICT
        assert stored_delivery(delivery).driver_id == env.driver.id

    def test_unknown_delivery(self, env):
        response = client.patch("/api/deliveries/missing/driver", json={"driver_id": env.driver.id}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_404_NOT_FOUND


class TestUpdateDeliveryStatus:

    def patch(self, env, delivery, new_status, user):
        return client.patch(f"/api/deliveries/{delivery.id}/status", json={"status": new_status}, headers=auth_header(user))

    def test_pickup_moves_the_delivery_and_the_order(self, env):
        order = env.add_order("ready")
        delivery = env.add_delivery(order, "assigned")

        response = self.patch(env, delivery, "picked up", env.driver)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "picked up"
        assert order_status(order) == "picked up"

    def test_delivering_moves_both_and_records_the_end_time(self, env):
        order = env.add_order("picked up")
        delivery = env.add_delivery(order, "picked up")

        response = self.patch(env, delivery, "delivered", env.driver)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "delivered"
        assert response.json()["end_time"] is not None
        assert order_status(order) == "delivered"
        assert stored_delivery(delivery).end_time is not None

    def test_admin_can_update_too(self, env):
        order = env.add_order("ready")
        delivery = env.add_delivery(order, "assigned")

        assert self.patch(env, delivery, "picked up", env.admin).status_code == status.HTTP_200_OK

    @pytest.mark.parametrize("delivery_state, order_state, requested", [
        ("assigned", "ready", "delivered"),           # skipping pickup
        ("picked up", "picked up", "picked up"),      # repeating a step
        ("picked up", "picked up", "assigned"),       # going backward
        ("delivered", "delivered", "picked up"),      # leaving a final status
        ("unassigned", "ready", "picked up"),         # no driver yet
        ("unassigned", "ready", "assigned"),          # assigning is done through the driver endpoint
    ])
    def test_invalid_moves_are_409_and_change_nothing(self, env, delivery_state, order_state, requested):
        order = env.add_order(order_state)
        delivery = env.add_delivery(order, delivery_state)
        before = stored_delivery(delivery)

        response = self.patch(env, delivery, requested, env.admin)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert stored_delivery(delivery) == before
        assert order_status(order) == order_state

    def test_an_order_that_cannot_move_gives_409_and_leaves_the_delivery_alone(self, env):
        order = env.add_order("preparing")   # data out of step: the order's rules still win
        delivery = env.add_delivery(order, "assigned")

        response = self.patch(env, delivery, "picked up", env.admin)

        assert response.status_code == status.HTTP_409_CONFLICT
        assert stored_delivery(delivery).status == "assigned"
        assert order_status(order) == "preparing"

    def test_other_driver_is_forbidden(self, env):
        order = env.add_order("ready")
        delivery = env.add_delivery(order, "assigned")

        response = self.patch(env, delivery, "picked up", env.other_driver)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert order_status(order) == "ready"

    @pytest.mark.parametrize("user", ["customer", "owner"])
    def test_customers_and_owners_are_forbidden(self, env, user):
        delivery = env.add_delivery(env.add_order("ready"), "assigned")

        assert self.patch(env, delivery, "picked up", getattr(env, user)).status_code == status.HTTP_403_FORBIDDEN

    def test_unknown_delivery(self, env):
        response = client.patch("/api/deliveries/missing/status", json={"status": "picked up"}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.parametrize("bad_status", ["shipped", "Picked Up", "picked_up", ""])
    def test_invalid_status_value_is_422(self, env, bad_status):
        delivery = env.add_delivery(env.add_order("ready"), "assigned")

        assert self.patch(env, delivery, bad_status, env.admin).status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestOrdersRouteCannotDoDeliveryMoves:
    """The two delivery-only order moves must stay delivery-only, even for admins."""

    @pytest.mark.parametrize("current, new", [("ready", "picked up"), ("picked up", "delivered")])
    def test_patching_the_order_directly_is_409(self, env, current, new):
        order = env.add_order(current)

        response = client.patch(f"/api/orders/{order.id}/status", json={"status": new}, headers=auth_header(env.admin))

        assert response.status_code == status.HTTP_409_CONFLICT
        assert order_status(order) == current


class TestGetDelivery:

    def test_customer_restaurant_owner_driver_and_admin_can_read_it(self, env):
        delivery = env.add_delivery(env.add_order("ready"), "assigned")

        for user in (env.customer, env.owner, env.driver, env.admin):
            response = client.get(f"/api/deliveries/{delivery.id}", headers=auth_header(user))
            assert response.status_code == status.HTTP_200_OK
            assert response.json()["id"] == delivery.id

    @pytest.mark.parametrize("user", ["other_customer", "other_owner", "homeless_owner", "other_driver"])
    def test_everyone_else_is_forbidden(self, env, user):
        delivery = env.add_delivery(env.add_order("ready"), "assigned")

        response = client.get(f"/api/deliveries/{delivery.id}", headers=auth_header(getattr(env, user)))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_unknown_delivery(self, env):
        assert client.get("/api/deliveries/missing", headers=auth_header(env.admin)).status_code == status.HTTP_404_NOT_FOUND

    def test_unauthenticated(self, env):
        delivery = env.add_delivery(env.add_order("ready"), "assigned")

        assert client.get(f"/api/deliveries/{delivery.id}").status_code == status.HTTP_401_UNAUTHORIZED


class TestFullJourneyOverHttp:

    def test_ready_order_to_delivered(self, env):
        order = env.add_order("ready")

        created = client.post("/api/deliveries", json={"order_id": order.id}, headers=auth_header(env.owner))
        assert created.status_code == status.HTTP_201_CREATED
        delivery_id = created.json()["id"]
        assert (created.json()["status"], order_status(order)) == ("unassigned", "ready")

        assigned = client.patch(f"/api/deliveries/{delivery_id}/driver", json={"driver_id": env.driver.id}, headers=auth_header(env.admin))
        assert assigned.status_code == status.HTTP_200_OK
        assert (assigned.json()["status"], order_status(order)) == ("assigned", "ready")

        for expected in ("picked up", "delivered"):
            moved = client.patch(f"/api/deliveries/{delivery_id}/status", json={"status": expected}, headers=auth_header(env.driver))
            assert moved.status_code == status.HTTP_200_OK
            assert (moved.json()["status"], order_status(order)) == (expected, expected)

        # a delivered order can't be delivered again
        again = client.post("/api/deliveries", json={"order_id": order.id}, headers=auth_header(env.owner))
        assert again.status_code == status.HTTP_409_CONFLICT
