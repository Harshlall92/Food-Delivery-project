from fastapi import status
from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.schemas.restaurant import *
from tests.util.builders import create_test_admin, create_user_with_role, create_test_restaurant_owner, create_test_restaurant, create_test_customer
from tests.util.helpers import add_user_to_repository, token_for, add_restaurant_to_repository
from tests.util.fixtures import mocked_user_repository, mocked_restaurant_repository

client = TestClient(app)

class TestGetAllRestaurantsEndpoint:

    endpoint = "/api/restaurants"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.get(
            self.endpoint,
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 0

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_customer(active=False)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_wrong_role_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

class TestSearchByNameEndpoint:

    endpoint = "/api/restaurants/search"

    def parameterize_endpoint(self, name: str | None = None):
        return self.endpoint + (f"?name={name}" if name else "")

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value",]
    )
    def test_requires_authentication(self, authorization_header):
        search = "Test"
        response = client.get(
            self.parameterize_endpoint(search),
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        add_restaurant_to_repository(create_test_restaurant(name="Test Restaurant"))
        add_restaurant_to_repository(create_test_restaurant(name="Another Restaurant"))
        token = token_for(user)
        search = "Test"

        response = client.get(
            self.parameterize_endpoint(search),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 1

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_customer(active=False)
        add_user_to_repository(user)
        token = token_for(user)
        search = "Test"

        response = client.get(
            self.parameterize_endpoint(search),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_wrong_role_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)
        token = token_for(user)

        search = "Test"
        response = client.get(
            self.parameterize_endpoint(search),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_no_restaurants_found(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)
        token = token_for(user)
        search = "NonExistentRestaurant"

        response = client.get(
            self.parameterize_endpoint(search),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rejects_missing_name_parameter(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.parameterize_endpoint(),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

class TestFilterByCuisineEndpoint:

    endpoint = "/api/restaurants/filter"

    def parameterize_endpoint(self, cuisine: str | None = None):
        return self.endpoint + (f"?cuisine={cuisine}" if cuisine else "")
    
    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value",]
    )
    def test_requires_authentication(self, authorization_header):
        cuisine = "Italian"
        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        add_restaurant_to_repository(create_test_restaurant(cuisine="Italian"))
        add_restaurant_to_repository(create_test_restaurant(cuisine="Mexican"))
        token = token_for(user)
        cuisine = "Italian"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 1

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_customer(active=False)
        add_user_to_repository(user)
        token = token_for(user)
        cuisine = "Italian"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_wrong_role_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)
        token = token_for(user)
        cuisine = "Italian"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_no_restaurants_found(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)
        token = token_for(user)
        cuisine = "NonExistentCuisine"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rejects_missing_cuisine_parameter(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_customer(active=True)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.parameterize_endpoint(),
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

class TestCreateRestaurantEndpoint:

    endpoint = "/api/restaurants"

    def restaurant_input_payload(self, *, name="Test Restaurant", address="123 Test St", cuisine="Italian"):
        return {
            "name": name,
            "address": address,
            "cuisine": cuisine
        }

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value",]
    )
    def test_requires_authentication(self, authorization_header):
        payload = self.restaurant_input_payload()
        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"{authorization_header}"}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_active_user_and_creates_restaurant(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]

    def test_rejects_duplicate_restaurant_for_owner(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(restaurant_id="existing-restaurant-id")
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json() == {"detail": "Current restaurant owner already has an associated restaurant"}

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(active=False)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_wrong_role_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_customer()
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize(
        "missing_field",
        ["name", "address", "cuisine"]
    )
    def test_rejects_invalid_payload(self, missing_field, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role="restaurant_owner", active=True)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_input_payload()
        del payload[missing_field]

        response = client.post(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

class TestGetMyRestaurantEndpoint:

    endpoint = "/api/restaurants/me"

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value"]
    )
    def test_requires_authentication(self, authorization_header):
        response = client.get(
            self.endpoint,
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_allows_correct_active_user_and_returns_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["id"] == restaurant.id

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(active=False)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_rejects_wrong_role_user(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_no_associated_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(restaurant_id=None)
        add_user_to_repository(user)
        token = token_for(user)

        response = client.get(
            self.endpoint,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

class TestUpdateMyRestaurantEndpoint:
    
    endpoint = "/api/restaurants/me"

    def restaurant_update_payload(self, *,
        name: str | None = "Updated Name", address: str | None = "456 Updated St",
        cuisine: str | None = "Mexican", active: bool | None = False
    ):
        payload = {}
        if name is not None:
            payload["name"] = name
        if address is not None:
            payload["address"] = address
        if cuisine is not None:
            payload["cuisine"] = cuisine
        if active is not None:
            payload["active"] = active
        return payload        

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value"]
    )
    def test_requires_authentication(self, authorization_header):
        payload = self.restaurant_update_payload()
        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_allows_correct_active_user_and_updates_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)
        token = token_for(user)

        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]
        #Note: The active field is not included in the response model, so we cannot assert it here.

    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(active=False)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_rejects_wrong_role_user(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["detail"] == "User does not have permission to access the resource (is not a restaurant owner)"

    def test_raises_404_if_no_associated_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner(restaurant_id=None)
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["detail"] == "Current restaurant owner does not have an associated restaurant"
        
    def test_restaurant_not_updated_with_missing_payload_fields(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)
        token = token_for(user)

        payload = self.restaurant_update_payload(name=None, address=None, cuisine=None, active=None)

        response = client.patch(
            self.endpoint,
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == restaurant.name
        assert response_data["address"] == restaurant.address
        assert response_data["cuisine"] == restaurant.cuisine


class TestUpdateRestaurantByIdEndpoint:

    endpoint = "/api/restaurants/"

    def parameterize_endpoint(self, restaurant_id: str):
        return self.endpoint + restaurant_id

    def restaurant_update_payload(
            self, *,
            name: str | None = "Updated Name", address: str | None = "456 Updated St",
            cuisine: str | None = "Mexican", active: bool | None = False
    ):
        payload = {}
        if name is not None:
            payload["name"] = name
        if address is not None:
            payload["address"] = address
        if cuisine is not None:
            payload["cuisine"] = cuisine
        if active is not None:
            payload["active"] = active
        return payload

    @pytest.mark.parametrize(
        "authorization_header",
        ["", "Bearer invalid.token.value"]
    )
    def test_requires_authentication(self, authorization_header):
        restaurant_id = "01a0fd78-2c5c-72f4-b913-672a802a7116"
        payload = self.restaurant_update_payload()
        response = client.patch(
            self.parameterize_endpoint(restaurant_id),
            json=payload,
            headers={"Authorization": authorization_header}
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_allows_correct_active_user_and_updates_restaurant(self, mocked_user_repository, mocked_restaurant_repository):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)

        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]
    
    def test_rejects_inactive_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_admin(active=False)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @pytest.mark.parametrize(
        "role",
        ["customer", "restaurant_owner"]
    )
    def test_rejects_wrong_role_user(self, role, mocked_user_repository, mocked_restaurant_repository):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_admin()
        add_user_to_repository(user)
        token = token_for(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint("non-existent-id"),
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_restaurant_not_updated_with_missing_payload_fields(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_admin(active=True)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        token = token_for(user)
        payload = self.restaurant_update_payload(name=None, address=None, cuisine=None, active=None)

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == restaurant.name
        assert response_data["address"] == restaurant.address
        assert response_data["cuisine"] == restaurant.cuisine
