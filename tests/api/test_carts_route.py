import asyncio
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.cart_repository import CartRepository
from tests.util.builders import create_test_admin, create_test_cart, create_test_cart_item, create_test_restaurant, create_test_menu_item, create_user_with_role, create_test_customer, create_test_restaurant_owner
from tests.util.fixtures import *
from tests.util.helpers import add_cart_to_repository, add_restaurant_to_repository, add_menu_item_to_repository, add_user_to_repository, auth_header

client = TestClient(app)

class CartTestEnvironment:

    def __init__(self):
        self.active_restaurant = create_test_restaurant()
        self.inactive_restaurant = create_test_restaurant(name="Closed", active=False)
        add_restaurant_to_repository(self.active_restaurant)
        add_restaurant_to_repository(self.inactive_restaurant)

        self.available_item_1 = create_test_menu_item(restaurant_id=self.active_restaurant.id, name="Available Item 1", price=5.0)
        self.available_item_2 = create_test_menu_item(restaurant_id=self.active_restaurant.id, name="Available Item 2", price=10.0)
        self.unavailable_item = create_test_menu_item(restaurant_id=self.active_restaurant.id, name="Unavailable Item", price=7.0, available=False)
        self.item_in_inactive_restaurant = create_test_menu_item(restaurant_id=self.inactive_restaurant.id, name="Item in Inactive Restaurant", price=8.0)
        for item in (self.available_item_1, self.available_item_2, self.unavailable_item, self.item_in_inactive_restaurant):
            add_menu_item_to_repository(item)

@pytest.fixture(autouse=True)
def setup_test(choose_repositories):
    choose_repositories("cart", "menu_item", "restaurant", "user")
    return CartTestEnvironment()

def cart_item_add_payload(menu_item_id: str, *, quantity: int = 1):
    return {
        "menu_item_id": menu_item_id,
        "quantity": quantity
    }

@pytest.mark.parametrize(
    "authorization_header",
    [None, "", "Bearer invalid-token"]
)
@pytest.mark.parametrize(
    "endpoint, method",
    [
        ("/api/carts", "POST"),
        ("/api/carts/me", "POST"),
        ("/api/carts/some-customer-id", "GET"),
        ("/api/carts/some-customer-id", "DELETE"),
    ]
)
def test_requires_authentication_for_cart_endpoints(endpoint, method, authorization_header):
    if method == "POST":
        response = client.post(endpoint, headers={"Authorization": authorization_header} if authorization_header else None, json=cart_item_add_payload(menu_item_id="some-menu-item-id"))
    elif method == "GET":
        response = client.get(endpoint, headers={"Authorization": authorization_header} if authorization_header else None)
    elif method == "DELETE":
        response = client.delete(endpoint, headers={"Authorization": authorization_header} if authorization_header else None)
    else:
        pytest.fail(f"Unsupported method: {method}")

    assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.parametrize(
    "endpoint, method",
    [
        ("/api/carts", "POST"),
        ("/api/carts/me", "POST"),
        ("/api/carts/some-customer-id", "GET"),
        ("/api/carts/some-customer-id", "DELETE"),
    ]
)
def test_authenticated_endpoints_require_active_user(setup_test, endpoint, method):
    inactive_customer = create_test_customer(active=False)
    add_user_to_repository(inactive_customer)

    if method == "POST":
        response = client.post(endpoint, headers=auth_header(inactive_customer), json=cart_item_add_payload(menu_item_id="some-menu-item-id"))
    elif method == "GET":
        response = client.get(endpoint, headers=auth_header(inactive_customer))
    elif method == "DELETE":
        response = client.delete(endpoint, headers=auth_header(inactive_customer))
    else:
        pytest.fail(f"Unsupported method: {method}")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestDeleteCartEndpoint:

    def parametrize_endpoint(self, customer_id):
        return f"/api/carts/{customer_id}"

    def test_permits_correct_customer_and_deletes_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(customer)
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert asyncio.run(CartRepository().get_all()) == []

    def test_permits_admin_role_to_delete_any_cart(self, setup_test):
        admin_user = create_test_admin()
        add_user_to_repository(admin_user)

        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(admin_user)
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert asyncio.run(CartRepository().get_all()) == []

    def test_forbids_other_customers_from_deleting_cart(self, setup_test):
        customer1 = create_test_customer(email="customer1@example.com")
        customer2 = create_test_customer(email="customer2@example.com")
        add_user_to_repository(customer1)
        add_user_to_repository(customer2)

        response = client.delete(
            self.parametrize_endpoint(customer1.id),
            headers=auth_header(customer2)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, setup_test):
        owner = create_test_restaurant_owner()
        add_user_to_repository(owner)

        response = client.delete(
            self.parametrize_endpoint("some-customer-id"),
            headers=auth_header(owner)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_returns_404_if_cart_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(customer)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

class TestCreateCartEndpoint:

    endpoint = "/api/carts"

    def test_permits_customer_role_and_creates_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=2)
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["id"] == customer.id
        assert response.json()["subtotal"] == "10.00"

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_forbids_non_customer_roles(self, setup_test, role):
        user = create_user_with_role(role)
        add_user_to_repository(user)

        response = client.post(
            self.endpoint,
            headers=auth_header(user),
            json=cart_item_add_payload(menu_item_id=setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_unavailable_menu_item(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.unavailable_item.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert "not available" in response.json()["detail"]

    def test_rejects_menu_item_from_inactive_restaurant(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.item_in_inactive_restaurant.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_when_menu_item_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload("nonexistent-menu-item-id")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rejects_duplicate_cart_creation(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price="5.0")],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)
        
        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_2.id)
        )

        assert response.status_code == status.HTTP_409_CONFLICT

    @pytest.mark.parametrize(
        "invalid_quantity",
        [0, -1, 1.5, "two", None]
    )
    def test_rejects_invalid_quantity(self, setup_test, invalid_quantity):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=invalid_quantity)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestGetCartEndpoint:

    def parametrize_endpoint(self, customer_id):
        return f"/api/carts/{customer_id}"

    def test_permits_correct_customer_and_retrieves_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=2, price=setup_test.available_item_1.price)],
            subtotal="10.0"
        )
        add_cart_to_repository(cart)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(customer)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["restaurant_name"] == setup_test.active_restaurant.name
        assert response.json()["sub_total"] == "10.00"

    def test_permits_admin_role_to_retrieve_any_cart(self, setup_test):
        admin_user = create_test_admin()
        add_user_to_repository(admin_user)

        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(admin_user)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["restaurant_name"] == setup_test.active_restaurant.name

    def test_forbids_other_customers_from_retrieving_cart(self, setup_test):
        customer1 = create_test_customer(email="customer1@example.com")
        customer2 = create_test_customer(email="customer2@example.com")
        add_user_to_repository(customer1)
        add_user_to_repository(customer2)

        cart = create_test_cart(
            customer_id=customer1.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.get(
            self.parametrize_endpoint(customer1.id),
            headers=auth_header(customer2)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, setup_test):
        owner = create_test_restaurant_owner()
        add_user_to_repository(owner)

        response = client.get(
            self.parametrize_endpoint("some-customer-id"),
            headers=auth_header(owner)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_returns_404_if_cart_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers=auth_header(customer)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

class TestAddItemToCartEndpoint:

    endpoint = "/api/carts/me"

    def test_permits_customer_role_and_adds_item_to_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_2.id)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["id"] == customer.id
        assert response.json()["subtotal"] == "15.00"  # 5.0 + 10.0

    def test_updates_quantity_if_item_already_in_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=2)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["id"] == customer.id
        assert response.json()["subtotal"] == "15.00"  # 5.0 * 3 (1 existing + 2 added)

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_forbids_non_customer_roles(self, setup_test, role):
        user = create_user_with_role(role)
        add_user_to_repository(user)

        response = client.post(
            self.endpoint,
            headers=auth_header(user),
            json=cart_item_add_payload(menu_item_id=setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_unavailable_menu_item(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.unavailable_item.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert "not available" in response.json()["detail"]

    def test_rejects_menu_item_from_different_restaurant(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        initial_cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(initial_cart)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.item_in_inactive_restaurant.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_when_menu_item_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload("nonexistent-menu-item-id")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.parametrize(
        "invalid_quantity",
        [0, -1, 1.5, "two", None]
    )
    def test_rejects_invalid_quantity(self, setup_test, invalid_quantity):
        customer = create_test_customer()
        add_user_to_repository(customer)

        response = client.post(
            self.endpoint,
            headers=auth_header(customer),
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=invalid_quantity)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestCartItemEndpoints:

    def endpoint(self, menu_item_id):
        return f"/api/carts/me/items/{menu_item_id}"

    def add_customer_with_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        add_cart_to_repository(create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[
                create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price="5.00"),
                create_test_cart_item(menu_item_id=setup_test.available_item_2.id, quantity=1, price="10.00"),
            ],
            subtotal="15.00",
        ))
        return customer

    def test_updates_quantity(self, setup_test):
        customer = self.add_customer_with_cart(setup_test)

        response = client.patch(self.endpoint(setup_test.available_item_1.id), headers=auth_header(customer), json={"quantity": 3})

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["subtotal"] == "25.00"  # 3 x 5.00 + 10.00

    @pytest.mark.parametrize("invalid_quantity", [0, -1, "two"])
    def test_rejects_invalid_quantity(self, setup_test, invalid_quantity):
        customer = self.add_customer_with_cart(setup_test)

        response = client.patch(self.endpoint(setup_test.available_item_1.id), headers=auth_header(customer), json={"quantity": invalid_quantity})

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_removes_item(self, setup_test):
        customer = self.add_customer_with_cart(setup_test)

        response = client.delete(self.endpoint(setup_test.available_item_1.id), headers=auth_header(customer))

        assert response.status_code == status.HTTP_204_NO_CONTENT
        cart = client.get(f"/api/carts/{customer.id}", headers=auth_header(customer)).json()
        assert [item["menu_item_id"] for item in cart["items"]] == [setup_test.available_item_2.id]

    def test_item_not_in_cart_returns_404(self, setup_test):
        customer = self.add_customer_with_cart(setup_test)

        assert client.patch(self.endpoint("missing"), headers=auth_header(customer), json={"quantity": 2}).status_code == status.HTTP_404_NOT_FOUND
        assert client.delete(self.endpoint("missing"), headers=auth_header(customer)).status_code == status.HTTP_404_NOT_FOUND

    def test_forbids_non_customer(self, setup_test):
        admin = create_test_admin()
        add_user_to_repository(admin)

        response = client.delete(self.endpoint(setup_test.available_item_1.id), headers=auth_header(admin))

        assert response.status_code == status.HTTP_403_FORBIDDEN