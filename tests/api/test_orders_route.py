import asyncio

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.order_item_repository import OrderItemRepository
from app.repositories.order_repository import OrderRepository
from tests.util.builders import create_test_cart, create_test_cart_item, create_test_menu_item, create_test_order, create_test_order_item, create_test_restaurant, create_test_customer, create_test_restaurant_owner, create_test_admin
from tests.util.fixtures import mocked_order_repository, choose_repositories
from tests.util.helpers import add_restaurant_to_repository, add_user_to_repository, add_menu_item_to_repository, add_cart_to_repository, add_order_to_repository

client = TestClient(app)

class OrdersTestEnvironment:

    restaurants = {}
    menu_items = {}
    users = {}
    carts = {}
    orders = {}

    def __init__(self, *, carts: bool = False, orders: bool = False):
        self.test_restaurants()
        self.test_users()
        if carts:
            self.test_carts()
        if orders:
            self.test_orders()
            self.test_order_items()

    def test_restaurants(self):
        self.restaurants["active_restaurant"] = create_test_restaurant(name="active_restaurant", active=True)
        self.restaurants["inactive_restaurant"] = create_test_restaurant(name="inactive_restaurant", active=False)

        for restaurant in self.restaurants.values():
            add_restaurant_to_repository(restaurant)
            self.test_menu_items(restaurant_name=restaurant.name, restaurant_id=restaurant.id)

    def test_menu_items(self, restaurant_name: str, restaurant_id: str):
        self.menu_items[restaurant_name] = {}
        self.menu_items[restaurant_name]["available_item_1"] = create_test_menu_item(restaurant_id=restaurant_id, name="Available Item 1", price=10, available=True)
        self.menu_items[restaurant_name]["available_item_2"] = create_test_menu_item(restaurant_id=restaurant_id, name="Available Item 2", price=5, available=True)
        self.menu_items[restaurant_name]["unavailable_item"] = create_test_menu_item(restaurant_id=restaurant_id, name="Unavailable Item", price=7, available=False)

        for menu_item in self.menu_items[restaurant_name].values():
            add_menu_item_to_repository(menu_item)

    def test_users(self):
        self.users = {}
        self.users["customer1"] = create_test_customer(email="customer1@example.com", active=True)
        self.users["customer2"] = create_test_customer(email="customer2@example.com", active=True)
        self.users["inactive_customer"] = create_test_customer(email="inactive@example.com", active=False)
        self.users["owner1"] = create_test_restaurant_owner(email="owner1@example.com", restaurant_id=self.restaurants["active_restaurant"].id, active=True)
        self.users["owner2"] = create_test_restaurant_owner(email="owner2@example.com", restaurant_id=self.restaurants["inactive_restaurant"].id, active=True)
        self.users["admin"] = create_test_admin(email="admin@example.com")

        for user in self.users.values():
            add_user_to_repository(user)

    def test_carts(self):
        self.carts = {}
        self.carts["customer1_cart"] = create_test_cart(customer_id=self.users["customer1"].id, restaurant_id=self.restaurants["active_restaurant"].id, items=[
            create_test_cart_item(menu_item_id=self.menu_items["active_restaurant"]["available_item_1"].id, quantity=2, price="10.00"),
            create_test_cart_item(menu_item_id=self.menu_items["active_restaurant"]["available_item_2"].id, quantity=1, price="5.00"),
        ])

        for cart in self.carts.values():
            add_cart_to_repository(cart)

    def test_orders(self):
        self.orders = {}

        self.orders["customer1_order1"] = create_test_order(customer_id=self.users["customer1"].id, restaurant_id=self.restaurants["active_restaurant"].id, status="pending", total="25.00")
        self.orders["customer1_order2"] = create_test_order(customer_id=self.users["customer1"].id, restaurant_id=self.restaurants["active_restaurant"].id, status="ready", total="10.00")
        self.orders["customer2_order1"] = create_test_order(customer_id=self.users["customer2"].id, restaurant_id=self.restaurants["active_restaurant"].id, status="ready", total="15.00")
        self.orders["customer2_order2"] = create_test_order(customer_id=self.users["customer2"].id, restaurant_id=self.restaurants["inactive_restaurant"].id, status="delivered", total="7.00")

        for order in self.orders.values():
            add_order_to_repository(order)

    def test_order_items(self):
        self.order_items = {}

        self.order_items["customer1_order1"] = [
            create_test_order_item(order_id=self.orders["customer1_order1"].id, menu_item_id=self.menu_items["active_restaurant"]["available_item_1"].id, quantity=2, price_per_item="10.00"),
            create_test_order_item(order_id=self.orders["customer1_order1"].id, menu_item_id=self.menu_items["active_restaurant"]["available_item_2"].id, quantity=1, price_per_item="5.00"),
        ]
        self.order_items["customer1_order2"] = [
            create_test_order_item(order_id=self.orders["customer1_order2"].id, menu_item_id=self.menu_items["active_restaurant"]["available_item_1"].id, quantity=1, price_per_item="10.00"),
        ]
        self.order_items["customer2_order1"] = [
            create_test_order_item(order_id=self.orders["customer2_order1"].id, menu_item_id=self.menu_items["active_restaurant"]["available_item_2"].id, quantity=3, price_per_item="5.00"),
        ]
        self.order_items["customer2_order2"] = [
            create_test_order_item(order_id=self.orders["customer2_order2"].id, menu_item_id=self.menu_items["inactive_restaurant"]["unavailable_item"].id, quantity=1, price_per_item="7.00"),
        ]

        for order_items in self.order_items.values():
            add_order_to_repository(order_items)

@pytest.fixture
def test_environment(choose_repositories):
    choose_repositories("all")

    def _env(*, carts: bool = False, orders: bool = False) -> OrdersTestEnvironment:
        return OrdersTestEnvironment(carts=carts, orders=orders)

    return _env

class TestCheckoutEndpoint:

    def test_checkout_full_workflow(self, checkout_setup):
        customer_id = checkout_setup["customer"]
        add_cart(customer_id)

        response = client.post("/api/orders", json={"customer_id": customer_id})

        assert response.status_code == 201
        body = response.json()
        assert body["customer_id"] == customer_id
        assert body["restaurant_id"] == "r1"
        assert body["status"] == "pending"
        assert body["total"] == "10.00"

        items = asyncio.run(OrderItemRepository().get_items_by_order_id(body["id"]))
        assert [(i.menu_item_id, i.quantity, str(i.price_per_item)) for i in items] == [("m1", 2, "5.00")]

        assert client.get(f"/api/carts/{customer_id}").status_code == 404

    def test_checkout_invalid_request_returns_422(self, checkout_setup):
        assert client.post("/api/orders", json={}).status_code == 422
        assert client.post("/api/orders", json={"customer_id": 123}).status_code == 422

    def test_checkout_unknown_customer_returns_404(self, checkout_setup):
        assert client.post("/api/orders", json={"customer_id": "missing"}).status_code == 404

    def test_checkout_inactive_customer_returns_404(self, checkout_setup):
        add_cart(checkout_setup["inactive"])
        assert client.post("/api/orders", json={"customer_id": checkout_setup["inactive"]}).status_code == 404

    def test_checkout_not_a_customer_returns_404(self, checkout_setup):
        assert client.post("/api/orders", json={"customer_id": checkout_setup["owner"]}).status_code == 404

    def test_checkout_without_cart_returns_404(self, checkout_setup):
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 404

    def test_checkout_empty_cart_returns_422(self, checkout_setup):
        add_cart(checkout_setup["customer"], items=[])
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 422

    def test_checkout_inactive_restaurant_returns_422(self, checkout_setup):
        add_cart(checkout_setup["customer"], restaurant_id="r2", menu_item_id="m4")
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 422

    def test_checkout_missing_menu_item_returns_422(self, checkout_setup):
        add_cart(checkout_setup["customer"], menu_item_id="missing")
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 422

    def test_checkout_inactive_menu_item_returns_422(self, checkout_setup):
        add_cart(checkout_setup["customer"], menu_item_id="m3")
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 422

    def test_checkout_menu_item_from_another_restaurant_returns_409(self, checkout_setup):
        add_cart(checkout_setup["customer"], menu_item_id="m4")
        assert client.post("/api/orders", json={"customer_id": checkout_setup["customer"]}).status_code == 409

    @pytest.fixture
    def existing_order(mocked_order_repository):
        order = create_test_order()
        asyncio.run(OrderRepository().add_record(order))
        return order


class TestUpdateOrderStatusEndpoint:

    def test_update_status_success(self, existing_order):
        response = client.patch(f"/api/orders/{existing_order.id}/status", json={"status": "ready"})

        assert response.status_code == 200
        body = response.json()
        assert body["id"] == existing_order.id
        assert body["status"] == "ready"
        assert asyncio.run(OrderRepository().get_by_id(existing_order.id)).status == "ready"

    @pytest.mark.parametrize("new_status", ["pending", "confirmed", "preparing", "ready", "picked up", "delivered", "cancelled"])
    def test_update_status_every_allowed_status(self, existing_order, new_status):
        response = client.patch(f"/api/orders/{existing_order.id}/status", json={"status": new_status})

        assert response.status_code == 200
        assert response.json()["status"] == new_status

    def test_update_status_malformed_request_returns_422(self, existing_order):
        url = f"/api/orders/{existing_order.id}/status"

        assert client.patch(url, json={}).status_code == 422
        assert client.patch(url, json={"status": 5}).status_code == 422
        assert client.patch(url, content="not json", headers={"Content-Type": "application/json"}).status_code == 422

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up", ""])
    def test_update_status_invalid_value_returns_422(self, existing_order, bad_status):
        response = client.patch(f"/api/orders/{existing_order.id}/status", json={"status": bad_status})

        assert response.status_code == 422
        assert asyncio.run(OrderRepository().get_by_id(existing_order.id)).status == "pending"

    def test_update_status_missing_order_returns_404(self, mocked_order_repository):
        response = client.patch("/api/orders/missing/status", json={"status": "ready"})

        assert response.status_code == 404
        assert response.json()["detail"] == "Order with id missing not found."

@pytest.fixture
def orders_setup(checkout_setup):
    """Uses the checkout data. Orders: customer/r1/pending, customer/r2/ready, second customer/r1/ready."""
    customer_id, other_customer_id = checkout_setup["customer"], checkout_setup["inactive"]
    orders = [
        create_test_order(customer_id=customer_id, restaurant_id="r1", status="pending"),
        create_test_order(customer_id=customer_id, restaurant_id="r2", status="ready"),
        create_test_order(customer_id=other_customer_id, restaurant_id="r1", status="ready"),
    ]
    for order, menu_item_id in zip(orders, ["m1", "m4", "m1"]):
        asyncio.run(OrderRepository().add_record(order))
        asyncio.run(OrderItemRepository().add_order_items([create_test_order_item(order_id=order.id, menu_item_id=menu_item_id)]))

    return {"orders": [o.id for o in orders], "customer": customer_id}


class TestGetOrderEndpoint:

    def test_get_order_returns_order_response(self, orders_setup):
        order_id = orders_setup["orders"][0]

        response = client.get(f"/api/orders/{order_id}")

        assert response.status_code == 200
        body = response.json()
        assert body["order_id"] == order_id
        assert body["customer_name"] == "Test User"
        assert body["restaurant_name"] == "Open"
        assert body["status"] == "pending"
        assert body["items"] == [{"menu_item_name": "Pizza", "quantity": 1, "price_per_item": "10.00"}]

    def test_get_missing_order_returns_404(self, orders_setup):
        response = client.get("/api/orders/missing")

        assert response.status_code == 404
        assert response.json()["detail"] == "Order with id missing not found."


class TestListOrdersEndpoint:

    def ids(self, response):
        return [o["order_id"] for o in response.json()]

    def test_list_all_orders(self, orders_setup):
        response = client.get("/api/orders")

        assert response.status_code == 200
        assert self.ids(response) == orders_setup["orders"]

    def test_list_filtered_by_customer(self, orders_setup):
        response = client.get("/api/orders", params={"customer_id": orders_setup["customer"]})
        assert self.ids(response) == orders_setup["orders"][:2]

    def test_list_filtered_by_restaurant(self, orders_setup):
        response = client.get("/api/orders", params={"restaurant_id": "r1"})
        assert self.ids(response) == [orders_setup["orders"][0], orders_setup["orders"][2]]

    def test_list_filtered_by_status(self, orders_setup):
        response = client.get("/api/orders", params={"status": "ready"})
        assert self.ids(response) == orders_setup["orders"][1:]

    def test_list_combined_filters(self, orders_setup):
        response = client.get("/api/orders", params={"customer_id": orders_setup["customer"], "status": "ready"})
        assert self.ids(response) == [orders_setup["orders"][1]]

    def test_list_no_matches_returns_empty_list(self, orders_setup):
        response = client.get("/api/orders", params={"customer_id": "nobody"})

        assert response.status_code == 200
        assert response.json() == []

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up"])
    def test_list_invalid_status_returns_422(self, orders_setup, bad_status):
        assert client.get("/api/orders", params={"status": bad_status}).status_code == 422

@pytest.fixture
def existing_order(mocked_order_repository):
    order = create_test_order()
    asyncio.run(OrderRepository().add_record(order))
    return order