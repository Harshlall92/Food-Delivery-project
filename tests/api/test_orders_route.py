import asyncio

import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.order_item_repository import OrderItemRepository
from app.repositories.order_repository import OrderRepository
from tests.util.builders import create_test_cart, create_test_cart_item, create_test_menu_item, create_test_order, create_test_order_item, create_test_restaurant, create_test_customer, create_test_restaurant_owner, create_test_admin, create_user_with_role
# All listed imports from fixtures are needed or tests fail due to missing repository mocks. Do not remove any of them.
from tests.util.fixtures import mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository, mocked_cart_repository, mocked_order_repository, mocked_order_item_repository, choose_repositories
from tests.util.helpers import add_order_item_to_repository, add_restaurant_to_repository, add_user_to_repository, add_menu_item_to_repository, add_cart_to_repository, add_order_to_repository, token_for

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
            for order_item in order_items:
                add_order_item_to_repository(order_item)

@pytest.fixture
def test_environment(choose_repositories):
    choose_repositories("all")

    def _env(*, carts: bool = False, orders: bool = False) -> OrdersTestEnvironment:
        return OrdersTestEnvironment(carts=carts, orders=orders)

    return _env

@pytest.mark.parametrize(
    "endpoint, method",
    [
        ("/api/orders", "POST"),
        ("/api/orders/{order_id}/status", "PATCH"),
        ("/api/orders/{order_id}", "GET"),
        ("/api/orders", "GET"),
    ]
)
def test_requires_authentication(endpoint, method):
    headers = [
        {"Authorization": ""},
        {"Authorization": "Bearer invalid_token"},
    ]

    for header in headers:
        if method == "POST":
            response = client.post(endpoint.format(order_id="any"), headers=header, json={"customer_id": "any"})
        elif method == "PATCH":
            response = client.patch(endpoint.format(order_id="any"), headers=header, json={"status": "ready"})
        elif method == "GET":
            response = client.get(endpoint.format(order_id="any"), headers=header)
        else:
            raise ValueError(f"Unsupported method: {method}")

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.parametrize(
    "endpoint, method, role",
    [
        ("/api/orders", "POST", "customer"),
        ("/api/orders/{order_id}/status", "PATCH", "admin"),
        ("/api/orders/{order_id}", "GET", "admin"),
        ("/api/orders", "GET", "admin"),
    ]
)
def test_rejects_inactive_users(mocked_user_repository, endpoint, method, role):
    inactive = create_user_with_role(role=role, active=False)
    add_user_to_repository(inactive)

    token = token_for(inactive)

    if method == "POST":
        response = client.post(endpoint.format(order_id="any"), headers={"Authorization": f"Bearer {token}"}, json={"customer_id": "any"})
    elif method == "PATCH":
        response = client.patch(endpoint.format(order_id="any"), headers={"Authorization": f"Bearer {token}"}, json={"status": "ready"})
    elif method == "GET":
        response = client.get(endpoint.format(order_id="any"), headers={"Authorization": f"Bearer {token}"})
    else:
        raise ValueError(f"Unsupported method: {method}")

    assert response.status_code == status.HTTP_400_BAD_REQUEST

class TestCheckoutEndpoint:

    endpoint = "/api/orders"

    def checkout_payload(self, customer_id):
        return {"customer_id": customer_id}

    def test_checkout_successful_for_customer_with_cart(self, test_environment):
        env = test_environment(carts=True)
        token = token_for(env.users["customer1"])

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["customer_id"] == env.users["customer1"].id

    @pytest.mark.parametrize(
        "user",
        ["owner1", "admin"]
    )
    def test_rejects_non_customer_roles(self, test_environment, user):
        env = test_environment()
        token = token_for(env.users[user])
        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_for_missing_cart(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def raise_error_for_missing_restaurant(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        cart = create_test_cart(
            customer_id=env.users["customer1"].id,
            restaurant_id="nonexistent_restaurant",
            items=[create_test_cart_item(
                menu_item_id="nonexistent_menu_item",
                quantity=1,
                price="10.00"
            )]
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def raise_error_for_missing_menu_item(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        cart = create_test_cart(
            customer_id=env.users["customer1"].id,
            restaurant_id=env.restaurants["active_restaurant"].id,
            items=[create_test_cart_item(
                menu_item_id="nonexistent_menu_item",
                quantity=1,
                price="10.00"
            )]
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_inactive_restaurant(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        cart = create_test_cart(
            customer_id=env.users["customer1"].id,
            restaurant_id=env.restaurants["inactive_restaurant"].id,
            items=[create_test_cart_item(
                menu_item_id=env.menu_items["inactive_restaurant"]["available_item_1"].id,
                quantity=1,
                price=env.menu_items["inactive_restaurant"]["available_item_1"].price
            )]
        )
        add_cart_to_repository(cart)
        
        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_unavailable_menu_item(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        cart = create_test_cart(
            customer_id=env.users["customer1"].id,
            restaurant_id=env.restaurants["active_restaurant"].id,
            items=[create_test_cart_item(
                menu_item_id=env.menu_items["active_restaurant"]["unavailable_item"].id,
                quantity=1,
                price=env.menu_items["active_restaurant"]["unavailable_item"].price
            )]
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_menu_item_from_different_restaurant(self, test_environment):
        env = test_environment()
        token = token_for(env.users["customer1"])

        cart = create_test_cart(
            customer_id=env.users["customer1"].id,
            restaurant_id=env.restaurants["active_restaurant"].id,
            items=[create_test_cart_item(
                menu_item_id=env.menu_items["inactive_restaurant"]["available_item_1"].id,
                quantity=1,
                price=env.menu_items["inactive_restaurant"]["available_item_1"].price
            )]
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_409_CONFLICT

class TestUpdateOrderStatusEndpoint:

    def parameterize_endpoint(self, order_id: str):
        return f"/api/orders/{order_id}/status"

    def update_payload(self, new_status: str):
        return {"status": new_status}

    @pytest.mark.parametrize(
        "user", 
        ["owner1", "admin"]
    )
    @pytest.mark.parametrize(
        "new_status",
        ["pending", "confirmed", "preparing", "ready", "picked up", "delivered", "cancelled"]
    )
    def test_permits_admin_and_restaurant_owner_and_updates_successfully(self, test_environment, user, new_status):
        env = test_environment(orders=True)
        token = token_for(env.users[user])
        existing_order = env.orders["customer1_order1"]

        response = client.patch(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.update_payload(new_status)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == new_status

    def test_rejects_customer_role(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["customer1"])
        existing_order = env.orders["customer1_order1"]

        response = client.patch(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_update_from_owner_of_different_restaurant(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["owner2"])
        existing_order = env.orders["customer1_order1"]

        response = client.patch(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_order_not_found(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["admin"])

        response = client.patch(
            self.parameterize_endpoint("missing"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Order with id missing not found."

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up", ""])
    def test_raises_error_on_invalid_status(self, test_environment, bad_status):
        env = test_environment(orders=True)
        token = token_for(env.users["admin"])

        response = client.patch(
            self.parameterize_endpoint(env.orders["customer1_order1"].id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.update_payload(bad_status)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestGetOrderEndpoint:

    def parameterize_endpoint(self, order_id: str):
        return f"/api/orders/{order_id}"

    @pytest.mark.parametrize(
        "user",
        ["customer1", "owner1", "admin"]
    )
    def test_permits_any_authenticated_user_to_get_order_and_returns_response_model(self, test_environment, user):
        env = test_environment(orders=True)
        token = token_for(env.users[user])
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["order_id"] == existing_order.id
        assert body["customer_name"] == env.users["customer1"].first_name + " " + env.users["customer1"].last_name
        assert body["restaurant_name"] == env.restaurants["active_restaurant"].name

    def test_rejects_customer_from_different_order(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["customer2"])
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_owner_from_different_restaurant(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["owner2"])
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_owner_with_no_restaurant(self, test_environment):
        env = test_environment(orders=True)
        owner = create_test_restaurant_owner(email="test@example.com", restaurant_id=None)
        add_user_to_repository(owner)
        token = token_for(owner)
        existing_order = env.orders["customer2_order2"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_order_not_found(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["admin"])

        response = client.get(
            self.parameterize_endpoint("missing"),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Order with id missing not found."

class TestListOrdersEndpoint:

    endpoint = "/api/orders"

    def parameterize_endpoint(self, **query_params):
        if not query_params:
            return self.endpoint
        query_string = "&".join(f"{key}={value}" for key, value in query_params.items())
        return f"{self.endpoint}?{query_string}" if query_string else self.endpoint

    @pytest.mark.parametrize(
        "user",
        ["customer1", "owner1", "admin"]
    )
    def test_permits_any_authenticated_user_to_list_orders(self, test_environment, user):
        env = test_environment(orders=True)
        token = token_for(env.users[user])

        response = client.get(
            self.parameterize_endpoint(),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)

    def test_no_matches_returns_empty_list(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["admin"])

        response = client.get(
            self.parameterize_endpoint(customer_id="nonexistent_customer"),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []

    def test_raises_error_on_query_for_different_customer(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["customer2"])

        response = client.get(
            self.parameterize_endpoint(customer_id=env.users["customer1"].id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_query_for_different_restaurant_owner(self, test_environment):
        env = test_environment(orders=True)
        token = token_for(env.users["owner2"])

        response = client.get(
            self.parameterize_endpoint(restaurant_id=env.restaurants["active_restaurant"].id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_query_for_owner_with_no_restaurant(self, test_environment):
        env = test_environment(orders=True)
        owner = create_test_restaurant_owner(email="owner_without_restaurant@example.com")
        add_user_to_repository(owner)
        token = token_for(owner)

        response = client.get(
            self.parameterize_endpoint(restaurant_id=env.restaurants["active_restaurant"].id),
            headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up"])
    def test_raises_error_on_invalid_status_parameter(self, test_environment, bad_status):
        env = test_environment(orders=True)
        token = token_for(env.users["admin"])

        response = client.get(
            self.parameterize_endpoint(order_status=bad_status),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
