from fastapi import status
from fastapi.testclient import TestClient
import pytest

from app.main import app
from tests.util.builders import create_test_menu_item, create_test_restaurant, create_user_with_role, create_test_admin, create_test_customer, create_test_restaurant_owner
from tests.util.fixtures import *
from tests.util.helpers import add_restaurant_to_repository, add_user_to_repository, add_menu_item_to_repository, auth_header

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_test(choose_repositories):
    return choose_repositories("user", "restaurant", "menu_item")


def endpoint(restaurant_id: str, menu_item_id: str | None = None):
    if menu_item_id:
        return f"/api/restaurants/{restaurant_id}/menu/{menu_item_id}"
    return f"/api/restaurants/{restaurant_id}/menu"

@pytest.mark.parametrize(
    "authorization_header",
    [None, "", "Bearer invalid_token"],
)
@pytest.mark.parametrize(
    "method, endpoint_func",
    [
        ("POST", lambda restaurant_id: endpoint(restaurant_id)),
        ("PATCH", lambda restaurant_id: endpoint(restaurant_id, "menu_item_id")),
    ],
)
def test_requires_authentication(authorization_header, method, endpoint_func):
    response = client.request(
        method,
        endpoint_func("restaurant_id"),
        headers={"Authorization": authorization_header} if authorization_header is not None else None,
        json={"name": "Test Menu Item", "price": 9.99, "description": "This is a test menu item."}
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.parametrize(
    "method, endpoint_func",
    [
        ("POST", lambda restaurant_id: endpoint(restaurant_id)),
        ("PATCH", lambda restaurant_id: endpoint(restaurant_id, "menu_item_id")),
    ],
)
def test_rejects_inactive_user(setup_test, method, endpoint_func):
    user = create_test_admin(active=False)
    add_user_to_repository(user)

    if method == "POST":
        response = client.post(
            endpoint_func("restaurant_id"),
            headers=auth_header(user),
            json={"name": "Test Menu Item", "price": 9.99, "description": "This is a test menu item."}
        )
    elif method == "PATCH":
        response = client.patch(
            endpoint_func("restaurant_id"),
            headers=auth_header(user),
            json={"name": "Updated Name"}
        )
    else:
        pytest.fail(f"Unsupported method: {method}")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


class TestAddItemForRestaurant:

    def payload(self, *,
        name: str = "Test Menu Item",
        price: float = 9.99,
        description: str = "This is a test menu item."
    ):
        return {
            "name": name,
            "price": price,
            "description": description
        }

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_user_role_and_creates_item(self, role, setup_test):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        if role == "restaurant_owner":
            user = create_user_with_role(role, restaurant_id=restaurant.id)
        else:
            user = create_user_with_role(role)
        add_user_to_repository(user)

        response = client.post(
            endpoint(restaurant.id),
            headers=auth_header(user),
            json=self.payload()
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["name"] == "Test Menu Item"

    def test_rejects_owner_for_different_restaurant(self, setup_test):
        restaurant1 = create_test_restaurant()
        restaurant2 = create_test_restaurant(name="Other Restaurant")
        add_restaurant_to_repository(restaurant1)
        add_restaurant_to_repository(restaurant2)

        user = create_test_restaurant_owner(restaurant_id=restaurant2.id)
        add_user_to_repository(user)

        response = client.post(
            endpoint(restaurant1.id),
            headers=auth_header(user),
            json=self.payload()
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, setup_test):
        user = create_test_customer()
        add_user_to_repository(user)

        response = client.post(
            endpoint("restaurant_id"),
            headers=auth_header(user),
            json=self.payload()
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self, setup_test):
        user = create_test_admin()
        add_user_to_repository(user)

        response = client.post(
            endpoint("non_existent_restaurant_id"),
            headers=auth_header(user),
            json=self.payload()
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.parametrize(
        "field",
        ["name", "price"]
    )
    def test_rejects_payload_missing_required_fields(self, field, setup_test):
        user = create_test_admin()
        add_user_to_repository(user)

        payload = self.payload()
        del payload[field]

        response = client.post(
            endpoint("restaurant_id"),
            headers=auth_header(user),
            json=payload
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestUpdateMenuItem:

    def payload(self, *,
        name: str | None = None,
        price: float | None = None,
        description: str | None = None
    ):
        data = {}
        if name is not None:
            data["name"] = name
        if price is not None:
            data["price"] = price
        if description is not None:
            data["description"] = description
        return data

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_user_role_and_updates_item(self, role, setup_test):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        if role == "restaurant_owner":
            user = create_user_with_role(role, restaurant_id=restaurant.id)
        else:
            user = create_user_with_role(role)
        add_user_to_repository(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers=auth_header(user),
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["name"] == "Updated Name"

    def test_rejects_owner_for_different_restaurant(self, setup_test):
        restaurant1 = create_test_restaurant()
        restaurant2 = create_test_restaurant(name="Other Restaurant")
        add_restaurant_to_repository(restaurant1)
        add_restaurant_to_repository(restaurant2)

        menu_item = create_test_menu_item(restaurant1.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_restaurant_owner(restaurant_id=restaurant2.id)
        add_user_to_repository(user)

        response = client.patch(
            endpoint(restaurant1.id, menu_item.id),
            headers=auth_header(user),
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, setup_test):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_customer()
        add_user_to_repository(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers=auth_header(user),
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self, setup_test):
        user = create_test_admin()
        add_user_to_repository(user)

        response = client.patch(
            endpoint("non_existent_restaurant_id", "menu_item_id"),
            headers=auth_header(user),
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_raises_404_if_menu_item_not_found(self, setup_test):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_admin()
        add_user_to_repository(user)

        response = client.patch(
            endpoint(restaurant.id, "non_existent_menu_item_id"),
            headers=auth_header(user),
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_menu_item_not_updated_if_no_fields_provided(self, setup_test):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_admin()
        add_user_to_repository(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers=auth_header(user),
            json=self.payload() 
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["name"] == menu_item.name  