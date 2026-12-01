from fastapi import status
from fastapi.testclient import TestClient
import pytest

from app.main import app
from tests.util.builders import create_test_menu_item, create_test_restaurant, create_user_with_role, create_test_admin, create_test_customer, create_test_restaurant_owner
from tests.util.fixtures import mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository
from tests.util.helpers import add_restaurant_to_repository, add_user_to_repository, add_menu_item_to_repository, token_for

client = TestClient(app)

def endpoint(restaurant_id: str, menu_item_id: str | None = None):
    if menu_item_id:
        return f"/api/restaurants/{restaurant_id}/menu/{menu_item_id}"
    return f"/api/restaurants/{restaurant_id}/menu"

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
        "authorization_header",
        ["", "Bearer invalid_token"],
    )
    def test_requires_authentication(self, authorization_header):
        response = client.post(
            endpoint("restaurant_id"),
            headers={"Authorization": authorization_header},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_user_role_and_creates_item(self, role, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        if role == "restaurant_owner":
            user = create_user_with_role(role, restaurant_id=restaurant.id)
        else:
            user = create_user_with_role(role)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.post(
            endpoint(restaurant.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.json()["name"] == "Test Menu Item"

    def test_rejects_inactive_user(self, mocked_user_repository):
        user = create_test_admin(active=False)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.post(
            endpoint("restaurant_id"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_owner_for_different_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant1 = create_test_restaurant()
        restaurant2 = create_test_restaurant(name="Other Restaurant")
        add_restaurant_to_repository(restaurant1)
        add_restaurant_to_repository(restaurant2)

        user = create_test_restaurant_owner(restaurant_id=restaurant2.id)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.post(
            endpoint(restaurant1.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, mocked_user_repository):
        user = create_test_customer()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.post(
            endpoint("restaurant_id"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self, mocked_user_repository):
        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.post(
            endpoint("non_existent_restaurant_id"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload()
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.parametrize(
        "field",
        ["name", "price"]
    )
    def test_rejects_payload_missing_required_fields(self, field, mocked_user_repository):
        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        payload = self.payload()
        del payload[field]

        response = client.post(
            endpoint("restaurant_id"),
            headers={"Authorization": f"Bearer {token}"},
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
        "authorization_header",
        ["", "Bearer invalid_token"],
    )
    def test_requires_authentication(self, authorization_header):
        response = client.patch(
            endpoint("restaurant_id", "menu_item_id"),
            headers={"Authorization": authorization_header},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_user_role_and_updates_item(self, role, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        if role == "restaurant_owner":
            user = create_user_with_role(role, restaurant_id=restaurant.id)
        else:
            user = create_user_with_role(role)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["name"] == "Updated Name"

    def rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_admin(active=False)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_owner_for_different_restaurant(self, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant1 = create_test_restaurant()
        restaurant2 = create_test_restaurant(name="Other Restaurant")
        add_restaurant_to_repository(restaurant1)
        add_restaurant_to_repository(restaurant2)

        menu_item = create_test_menu_item(restaurant1.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_restaurant_owner(restaurant_id=restaurant2.id)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant1.id, menu_item.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_rejects_incorrect_role(self, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_customer()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self, mocked_user_repository):
        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint("non_existent_restaurant_id", "menu_item_id"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_raises_404_if_menu_item_not_found(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant.id, "non_existent_menu_item_id"),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload(name="Updated Name")
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_menu_item_not_updated_if_no_fields_provided(self, mocked_user_repository, mocked_restaurant_repository, mocked_menu_item_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        menu_item = create_test_menu_item(restaurant.id)
        add_menu_item_to_repository(menu_item)

        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.patch(
            endpoint(restaurant.id, menu_item.id),
            headers={"Authorization": f"Bearer {token}"},
            json=self.payload() 
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["name"] == menu_item.name  