import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from tests.util.builders import *
from tests.util.fixtures import *
from tests.util.helpers import add_order_item_to_repository, add_restaurant_to_repository, add_user_to_repository, add_menu_item_to_repository, add_cart_to_repository, add_order_to_repository

client = TestClient(app)

class OrdersTestEnvironment:

    restaurants = {}
    menu_items = {}
    users = {}
    carts = {}
    orders = {}
    address = [
            {
                "address_line_1": "123 Main St",
                "address_line_2": "Unit 4",
                "city": "Vancouver",
                "province": "BC",
                "country": "Canada",
                "postal_code": "V6B 1A1",
                "label": "Home"
            }
    ]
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
        self.users["customer1"] = create_test_customer(email="customer1@example.com", active=True, addresses=self.address)
        self.users["customer2"] = create_test_customer(email="customer2@example.com", active=True, addresses=self.address)
        self.users["inactive_customer"] = create_test_customer(email="inactive@example.com", active=False, addresses=self.address)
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
def repository_mocks(choose_repositories):
    return choose_repositories("all")

@pytest.fixture
def test_environment(repository_mocks):

    def _env(*, carts: bool = False, orders: bool = False) -> OrdersTestEnvironment:
        return OrdersTestEnvironment(carts=carts, orders=orders)

    return _env

@pytest.mark.parametrize(
    "authorization_header",
    [None, "", "Bearer invalid_token"],
)
@pytest.mark.parametrize(
    "endpoint, method",
    [
        ("/api/orders", "POST"),
        ("/api/orders/{order_id}/status", "PATCH"),
        ("/api/orders/{order_id}", "GET"),
        ("/api/orders", "GET"),
    ]
)
def test_requires_authentication(endpoint, method, authorization_header):
    header = {"Authorization": authorization_header} if authorization_header else None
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

    header = auth_header(inactive)

    if method == "POST":
        response = client.post(endpoint.format(order_id="any"), headers=header, json={"customer_id": "any"})
    elif method == "PATCH":
        response = client.patch(endpoint.format(order_id="any"), headers=header, json={"status": "ready"})
    elif method == "GET":
        response = client.get(endpoint.format(order_id="any"), headers=header)
    else:
        raise ValueError(f"Unsupported method: {method}")

    assert response.status_code == status.HTTP_400_BAD_REQUEST

class TestCheckoutEndpoint:

    endpoint = "/api/orders"

    def checkout_payload(self, customer_id):
        return {"customer_id": customer_id}

    def test_checkout_successful_for_customer_with_cart(self, test_environment):
        env = test_environment(carts=True)

        response = client.post(
            self.endpoint,
            headers=auth_header(env.users["customer1"]),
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

        response = client.post(
            self.endpoint,
            headers=auth_header(env.users[user]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_for_missing_cart(self, test_environment):
        env = test_environment()

        response = client.post(
            self.endpoint,
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def raise_error_for_missing_restaurant(self, test_environment):
        env = test_environment()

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
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def raise_error_for_missing_menu_item(self, test_environment):
        env = test_environment()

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
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_inactive_restaurant(self, test_environment):
        env = test_environment()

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
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_unavailable_menu_item(self, test_environment):
        env = test_environment()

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
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_for_menu_item_from_different_restaurant(self, test_environment):
        env = test_environment()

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
            headers=auth_header(env.users["customer1"]),
            json=self.checkout_payload("customer1")
        )

        assert response.status_code == status.HTTP_409_CONFLICT

class TestUpdateOrderStatusEndpoint:

    def parameterize_endpoint(self, order_id: str):
        return f"/api/orders/{order_id}/status"

    def update_payload(self, new_status: str):
        return {"status": new_status}

    def add_order(self, env, order_status: str):
        order = create_test_order(
        customer_id=env.users["customer1"].id,
        restaurant_id=env.restaurants["active_restaurant"].id,
        status=order_status,
    )
        add_order_to_repository(order)
        return order

    def get_status(self, env, order_id: str) -> str:
        response = client.get(f"/api/orders/{order_id}", headers=auth_header(env.users["admin"]))
        return response.json()["status"]

    @pytest.mark.parametrize("user", ["owner1", "admin"])
    @pytest.mark.parametrize(
        "current, new",
        [("pending", "confirmed"), ("pending", "cancelled"), ("confirmed", "preparing"),
         ("confirmed", "cancelled"), ("preparing", "ready")]
    )
    def test_permits_admin_and_restaurant_owner_and_applies_valid_transition(self, test_environment, user, current, new):
        env = test_environment()
        order = self.add_order(env, current)

        response = client.patch(
            self.parameterize_endpoint(order.id),
            headers=auth_header(env.users[user]),
            json=self.update_payload(new)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == new
        assert self.get_status(env, order.id) == new

    @pytest.mark.parametrize(
        "current, new",
        [("pending", "ready"), ("delivered", "pending"), ("cancelled", "confirmed"),
         ("preparing", "cancelled"), ("ready", "picked up"), ("picked up", "delivered")]
    )
    def test_rejects_invalid_transition_with_409_and_leaves_order_unchanged(self, test_environment, current, new):
        env = test_environment()
        order = self.add_order(env, current)

        response = client.patch(
            self.parameterize_endpoint(order.id),
            headers=auth_header(env.users["admin"]),
            json=self.update_payload(new)
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert f"from '{current}' to '{new}'" in response.json()["detail"]
        assert self.get_status(env, order.id) == current

    def test_rejects_customer_role(self, test_environment):
        env = test_environment(orders=True)
        existing_order = env.orders["customer1_order1"]

        response = client.patch(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(env.users["customer1"]),
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_update_from_owner_of_different_restaurant(self, test_environment):
        env = test_environment(orders=True)
        existing_order = env.orders["customer1_order1"]

        response = client.patch(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(env.users["owner2"]),
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_order_not_found(self, test_environment):
        env = test_environment(orders=True)

        response = client.patch(
            self.parameterize_endpoint("missing"),
            headers=auth_header(env.users["admin"]),
            json=self.update_payload("ready")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["detail"] == "Order with id missing not found."

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up", ""])
    def test_raises_error_on_invalid_status(self, test_environment, bad_status):
        env = test_environment(orders=True)

        response = client.patch(
            self.parameterize_endpoint(env.orders["customer1_order1"].id),
            headers=auth_header(env.users["admin"]),
            json=self.update_payload(bad_status)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


class TestCancelOrderEndpoint:

    def parameterize_endpoint(self, order_id: str):
        return f"/api/orders/{order_id}/cancel"

    def add_order(self, env, order_status: str, customer: str = "customer1"):
        order = create_test_order(
            customer_id=env.users[customer].id,
            restaurant_id=env.restaurants["active_restaurant"].id,
            status=order_status,
        )
        add_order_to_repository(order)
        return order

    @pytest.mark.parametrize("current", ["pending", "confirmed"])
    def test_customer_cancels_own_eligible_order(self, test_environment, current):
        env = test_environment()
        order = self.add_order(env, current)

        response = client.post(self.parameterize_endpoint(order.id), headers=auth_header(env.users["customer1"]))

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "cancelled"

    @pytest.mark.parametrize("current", ["preparing", "ready", "picked up", "delivered", "cancelled"])
    def test_rejects_ineligible_order_with_409(self, test_environment, current):
        env = test_environment()
        order = self.add_order(env, current)

        response = client.post(self.parameterize_endpoint(order.id), headers=auth_header(env.users["customer1"]))

        assert response.status_code == status.HTTP_409_CONFLICT
        assert f"because it is '{current}'" in response.json()["detail"]

        check = client.get(f"/api/orders/{order.id}", headers=auth_header(env.users["admin"]))
        assert check.json()["status"] == current

    @pytest.mark.parametrize("user", ["owner1", "admin"])
    def test_permits_restaurant_owner_and_admin(self, test_environment, user):
        env = test_environment()
        order = self.add_order(env, "pending")

        response = client.post(self.parameterize_endpoint(order.id), headers=auth_header(env.users[user]))

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "cancelled"

    def test_rejects_customer_cancelling_another_customers_order(self, test_environment):
        env = test_environment()
        order = self.add_order(env, "pending", customer="customer2")

        response = client.post(self.parameterize_endpoint(order.id), headers=auth_header(env.users["customer1"]))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_owner_of_different_restaurant(self, test_environment):
        env = test_environment()
        order = self.add_order(env, "pending")

        response = client.post(self.parameterize_endpoint(order.id), headers=auth_header(env.users["owner2"]))

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_order_not_found(self, test_environment):
        env = test_environment()

        response = client.post(self.parameterize_endpoint("missing"), headers=auth_header(env.users["admin"]))

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_requires_authentication(self, test_environment):
        env = test_environment()
        order = self.add_order(env, "pending")

        response = client.post(self.parameterize_endpoint(order.id))

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_cancelled_and_delivered_orders_remain_retrievable(self, test_environment):
        env = test_environment(orders=True)
        cancelled = env.orders["customer1_order1"]
        delivered = env.orders["customer2_order2"]
        client.post(self.parameterize_endpoint(cancelled.id), headers=auth_header(env.users["customer1"]))
        admin = auth_header(env.users["admin"])

        assert client.get(f"/api/orders/{cancelled.id}", headers=admin).json()["status"] == "cancelled"
        assert client.get(f"/api/orders/{delivered.id}", headers=admin).json()["status"] == "delivered"

        all_ids = [o["order_id"] for o in client.get("/api/orders", headers=admin).json()]
        assert cancelled.id in all_ids and delivered.id in all_ids

        cancelled_ids = [o["order_id"] for o in client.get("/api/orders", params={"order_status": "cancelled"}, headers=admin).json()]
        assert cancelled_ids == [cancelled.id]


class TestGetOrderEndpoint:

    def parameterize_endpoint(self, order_id: str):
        return f"/api/orders/{order_id}"

    @pytest.mark.parametrize(
        "user",
        ["customer1", "owner1", "admin"]
    )
    def test_permits_any_authenticated_user_to_get_order_and_returns_response_model(self, test_environment, user):
        env = test_environment(orders=True)
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(env.users[user])
        )

        assert response.status_code == status.HTTP_200_OK
        body = response.json()
        assert body["order_id"] == existing_order.id
        assert body["customer_name"] == env.users["customer1"].first_name + " " + env.users["customer1"].last_name
        assert body["restaurant_name"] == env.restaurants["active_restaurant"].name

    def test_rejects_customer_from_different_order(self, test_environment):
        env = test_environment(orders=True)
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(env.users["customer2"])
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_owner_from_different_restaurant(self, test_environment):
        env = test_environment(orders=True)
        existing_order = env.orders["customer1_order1"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(env.users["owner2"])
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_owner_with_no_restaurant(self, test_environment):
        env = test_environment(orders=True)
        owner = create_test_restaurant_owner(email="test@example.com", restaurant_id=None)
        add_user_to_repository(owner)
        existing_order = env.orders["customer2_order2"]

        response = client.get(
            self.parameterize_endpoint(existing_order.id),
            headers=auth_header(owner)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_order_not_found(self, test_environment):
        env = test_environment(orders=True)

        response = client.get(
            self.parameterize_endpoint("missing"),
            headers=auth_header(env.users["admin"])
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

        response = client.get(
            self.parameterize_endpoint(),
            headers=auth_header(env.users[user])
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)

    def test_no_matches_returns_empty_list(self, test_environment):
        env = test_environment(orders=True)

        response = client.get(
            self.parameterize_endpoint(customer_id="nonexistent_customer"),
            headers=auth_header(env.users["admin"])
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == []

    def test_raises_error_on_query_for_different_customer(self, test_environment):
        env = test_environment(orders=True)

        response = client.get(
            self.parameterize_endpoint(customer_id=env.users["customer1"].id),
            headers=auth_header(env.users["customer2"])
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_query_for_different_restaurant_owner(self, test_environment):
        env = test_environment(orders=True)

        response = client.get(
            self.parameterize_endpoint(restaurant_id=env.restaurants["active_restaurant"].id),
            headers=auth_header(env.users["owner2"])
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_on_query_for_owner_with_no_restaurant(self, test_environment):
        env = test_environment(orders=True)
        owner = create_test_restaurant_owner(email="owner_without_restaurant@example.com")
        add_user_to_repository(owner)

        response = client.get(
            self.parameterize_endpoint(restaurant_id=env.restaurants["active_restaurant"].id),
            headers=auth_header(owner)
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up"])
    def test_raises_error_on_invalid_status_parameter(self, test_environment, bad_status):
        env = test_environment(orders=True)

        response = client.get(
            self.parameterize_endpoint(order_status=bad_status),
            headers=auth_header(env.users["admin"])
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
