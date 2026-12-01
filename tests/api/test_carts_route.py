import asyncio
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.repositories.cart_repository import CartRepository
from tests.util.builders import create_test_admin, create_test_cart, create_test_cart_item, create_test_restaurant, create_test_menu_item, create_user_with_role, create_test_customer, create_test_restaurant_owner
from tests.util.fixtures import (
    mocked_cart_repository, mocked_menu_item_repository,
    mocked_restaurant_repository, mocked_user_repository,
)
from tests.util.helpers import add_cart_to_repository, add_restaurant_to_repository, add_menu_item_to_repository, add_user_to_repository, token_for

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

@pytest.fixture()
def setup_test(mocked_user_repository, mocked_cart_repository, mocked_menu_item_repository, mocked_restaurant_repository):
    return CartTestEnvironment()

def cart_item_add_payload(menu_item_id: str, *, quantity: int = 1):
    return {
        "menu_item_id": menu_item_id,
        "quantity": quantity
    }

class TestDeleteCartEndpoint:

    def parametrize_endpoint(self, customer_id):
        return f"/api/carts/{customer_id}"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid-token"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.delete(
            self.parametrize_endpoint("some-customer-id"),
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_permits_correct_customer_and_deletes_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        token = token_for(customer)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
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

        token = token_for(admin_user)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""
        assert asyncio.run(CartRepository().get_all()) == []

    def test_forbids_other_customers_from_deleting_cart(self, setup_test):
        customer1 = create_test_customer(email="customer1@example.com")
        customer2 = create_test_customer(email="customer2@example.com")
        add_user_to_repository(customer1)
        add_user_to_repository(customer2)

        token = token_for(customer2)

        response = client.delete(
            self.parametrize_endpoint(customer1.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_inactive_user(self, setup_test):
        inactive_customer = create_test_customer(active=False)
        add_user_to_repository(inactive_customer)

        token = token_for(inactive_customer)

        response = client.delete(
            self.parametrize_endpoint(inactive_customer.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_incorrect_role(self, setup_test):
        owner = create_test_restaurant_owner()
        add_user_to_repository(owner)

        token = token_for(owner)

        response = client.delete(
            self.parametrize_endpoint("some-customer-id"),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_returns_404_if_cart_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        token = token_for(customer)

        response = client.delete(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

class TestCreateCartEndpoint:

    endpoint = "/api/carts"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid-token"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.post(
            self.endpoint,
            headers={"Authorization": authorization_header},
            json=cart_item_add_payload(menu_item_id="some-menu-item-id")
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_permits_customer_role_and_creates_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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
        token = token_for(user)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(menu_item_id=setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_inactive_customer(self, setup_test):
        customer = create_test_customer(active=False)
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_unavailable_menu_item(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.unavailable_item.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert "not available" in response.json()["detail"]

    def test_rejects_menu_item_from_inactive_restaurant(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.item_in_inactive_restaurant.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_when_menu_item_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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
        
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=invalid_quantity)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestGetCartEndpoint:

    def parametrize_endpoint(self, customer_id):
        return f"/api/carts/{customer_id}"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid-token"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.get(
            self.parametrize_endpoint("some-customer-id"),
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_permits_correct_customer_and_retrieves_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=2, price=setup_test.available_item_1.price)],
            subtotal="10.0"
        )
        add_cart_to_repository(cart)

        token = token_for(customer)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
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

        token = token_for(admin_user)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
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

        token = token_for(customer2)

        response = client.get(
            self.parametrize_endpoint(customer1.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_inactive_user(self, setup_test):
        inactive_customer = create_test_customer(active=False)
        add_user_to_repository(inactive_customer)

        token = token_for(inactive_customer)

        response = client.get(
            self.parametrize_endpoint(inactive_customer.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_incorrect_role(self, setup_test):
        owner = create_test_restaurant_owner()
        add_user_to_repository(owner)

        token = token_for(owner)

        response = client.get(
            self.parametrize_endpoint("some-customer-id"),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_returns_404_if_cart_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        token = token_for(customer)

        response = client.get(
            self.parametrize_endpoint(customer.id),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

class TestAddItemToCartEndpoint:

    endpoint = "/api/carts/me"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid-token"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.post(
            self.endpoint,
            headers={"Authorization": authorization_header},
            json=cart_item_add_payload(menu_item_id="some-menu-item-id")
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_permits_customer_role_and_adds_item_to_cart(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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

        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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
        token = token_for(user)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(menu_item_id=setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_inactive_customer(self, setup_test):
        customer = create_test_customer(active=False)
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.available_item_1.id)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_unavailable_menu_item(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)

        cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(cart)

        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.unavailable_item.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert "not available" in response.json()["detail"]

    def test_rejects_menu_item_from_different_restaurant(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        initial_cart = create_test_cart(
            customer_id=customer.id, restaurant_id=setup_test.active_restaurant.id,
            items=[create_test_cart_item(menu_item_id=setup_test.available_item_1.id, quantity=1, price=setup_test.available_item_1.price)],
            subtotal="5.0"
        )
        add_cart_to_repository(initial_cart)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.item_in_inactive_restaurant.id)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

    def test_raises_error_when_menu_item_not_found(self, setup_test):
        customer = create_test_customer()
        add_user_to_repository(customer)
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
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
        token = token_for(customer)

        response = client.post(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"},
            json=cart_item_add_payload(setup_test.available_item_1.id, quantity=invalid_quantity)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

