from fastapi import status
from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.schemas.restaurant import *
from tests.util.builders import create_test_admin, create_user_with_role, create_test_restaurant_owner, create_test_restaurant, create_test_customer
from tests.util.helpers import add_user_to_repository, token_for, add_restaurant_to_repository, auth_header
from tests.util.fixtures import *

client = TestClient(app)

@pytest.fixture(autouse=True)
def repository_mocks(choose_repositories):
    return choose_repositories("user", "restaurant", "menu_item")

@pytest.mark.parametrize(
    "authorization_header",
    [None, "", "Bearer invalid_token"],
)
@pytest.mark.parametrize(
    "method, endpoint, payload",
    [
        ("GET", "/api/restaurants", None),
        ("GET", "/api/restaurants/search?name={name}", None),
        ("GET", "/api/restaurants/filter?cuisine={cuisine}", None),
        ("POST", "/api/restaurants", {"name": "Test Restaurant", "address": "123 Test St", "cuisine": "Italian"}),
        ("GET", "/api/restaurants/me", None),
        ("PATCH", "/api/restaurants/me", {"name": "Updated Name"}),
        ("GET", "/api/restaurants/{restaurant_id}", None),
        ("PATCH", "/api/restaurants/{restaurant_id}", {"name": "Updated Name"}),
    ] 
)
def test_requires_authentication(method, endpoint, payload, authorization_header):
    if "{name}" in endpoint:
        endpoint = endpoint.format(name="Test")
    elif "{cuisine}" in endpoint:
        endpoint = endpoint.format(cuisine="Italian")
    elif "{restaurant_id}" in endpoint:
        endpoint = endpoint.format(restaurant_id="test-restaurant-id")

    headers = {}
    if authorization_header is not None:
        headers["Authorization"] = authorization_header

    response = client.request(method, endpoint, headers=headers, json=payload)

    assert response.status_code == status.HTTP_401_UNAUTHORIZED

@pytest.mark.parametrize(
    "endpoint, method, payload, role",
    [
        ("/api/restaurants", "GET", None, "customer"),
        ("/api/restaurants/search?name={name}", "GET", None, "customer"),
        ("/api/restaurants/filter?cuisine={cuisine}", "GET", None, "customer"),
        ("/api/restaurants", "POST", {"name": "Test Restaurant", "address": "123 Test St", "cuisine": "Italian"}, "restaurant_owner"),
        ("/api/restaurants/me", "GET", None, "restaurant_owner"),
        ("/api/restaurants/me", "PATCH", {"name": "Updated Name"}, "restaurant_owner"),
        ("/api/restaurants/{restaurant_id}", "GET", None, "admin"),
        ("/api/restaurants/{restaurant_id}", "PATCH", {"name": "Updated Name"}, "admin"),
    ]
)
def test_rejects_inactive_user(endpoint, method, payload, role):
    user = create_user_with_role(role=role, active=False)
    add_user_to_repository(user)

    if "{name}" in endpoint:
        endpoint = endpoint.format(name="Test")
    elif "{cuisine}" in endpoint:
        endpoint = endpoint.format(cuisine="Italian")
    elif "{restaurant_id}" in endpoint:
        endpoint = endpoint.format(restaurant_id="test-restaurant-id")

    response = client.request(
        method,
        endpoint,
        headers=auth_header(user),
        json=payload
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST

class TestGetAllRestaurantsEndpoint:

    endpoint = "/api/restaurants"

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)

        response = client.get(
            self.endpoint,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 0

    def test_rejects_wrong_role_user(self, mocked_user_repository, mocked_restaurant_repository):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)

        response = client.get(
            self.endpoint,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

class TestSearchByNameEndpoint:

    endpoint = "/api/restaurants/search"

    def parameterize_endpoint(self, name: str | None = None):
        return self.endpoint + (f"?name={name}" if name else "")

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        add_restaurant_to_repository(create_test_restaurant(name="Test Restaurant"))
        add_restaurant_to_repository(create_test_restaurant(name="Another Restaurant"))
        search = "Test"

        response = client.get(
            self.parameterize_endpoint(search),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 1

    def test_rejects_wrong_role_user(self):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)

        search = "Test"
        response = client.get(
            self.parameterize_endpoint(search),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_no_restaurants_found(self):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)
        search = "NonExistentRestaurant"

        response = client.get(
            self.parameterize_endpoint(search),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rejects_missing_name_parameter(self):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)

        response = client.get(
            self.parameterize_endpoint(),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestFilterByCuisineEndpoint:

    endpoint = "/api/restaurants/filter"

    def parameterize_endpoint(self, cuisine: str | None = None):
        return self.endpoint + (f"?cuisine={cuisine}" if cuisine else "")
    
    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurants(self, role):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        add_restaurant_to_repository(create_test_restaurant(cuisine="Italian"))
        add_restaurant_to_repository(create_test_restaurant(cuisine="Mexican"))
        cuisine = "Italian"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.json(), list)
        assert len(response.json()) == 1

    def test_rejects_wrong_role_user(self):
        user = create_test_restaurant_owner()
        add_user_to_repository(user)
        cuisine = "Italian"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_no_restaurants_found(self):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)
        cuisine = "NonExistentCuisine"

        response = client.get(
            self.parameterize_endpoint(cuisine),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_rejects_missing_cuisine_parameter(self):
        user = create_test_customer(active=True)
        add_user_to_repository(user)

        response = client.get(
            self.parameterize_endpoint(),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestCreateRestaurantEndpoint:

    endpoint = "/api/restaurants"

    def restaurant_input_payload(self, *, name="Test Restaurant", address="123 Test St", cuisine="Italian"):
        return {
            "name": name,
            "address": address,
            "cuisine": cuisine
        }

    @pytest.mark.parametrize(
        "role",
        ["restaurant_owner", "admin"]
    )
    def test_allows_correct_active_user_and_creates_restaurant(self, role):
        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_201_CREATED
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]

    def test_rejects_duplicate_restaurant_for_owner(self):
        user = create_test_restaurant_owner(restaurant_id="existing-restaurant-id")
        add_user_to_repository(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json() == {"detail": "Current restaurant owner already has an associated restaurant"}

    def test_rejects_wrong_role_user(self):
        user = create_test_customer()
        add_user_to_repository(user)
        payload = self.restaurant_input_payload()

        response = client.post(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize(
        "missing_field",
        ["name", "address", "cuisine"]
    )
    def test_rejects_invalid_payload(self, missing_field):
        user = create_user_with_role(role="restaurant_owner", active=True)
        add_user_to_repository(user)

        payload = self.restaurant_input_payload()
        del payload[missing_field]

        response = client.post(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestGetMyRestaurantEndpoint:

    endpoint = "/api/restaurants/me"

    def test_allows_correct_active_user_and_returns_restaurant(self):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)

        response = client.get(
            self.endpoint,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["id"] == restaurant.id

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_rejects_wrong_role_user(self, role):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        response = client.get(
            self.endpoint,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_error_if_no_associated_restaurant(self):
        user = create_test_restaurant_owner(restaurant_id=None)
        add_user_to_repository(user)

        response = client.get(
            self.endpoint,
            headers=auth_header(user)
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

    def test_allows_correct_active_user_and_updates_restaurant(self):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)

        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]
        #Note: The active field is not included in the response model, so we cannot assert it here.

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_rejects_wrong_role_user(self, role):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["detail"] == "User does not have permission to access the resource (is not a restaurant owner)"

    def test_raises_error_if_no_associated_restaurant(self):
        user = create_test_restaurant_owner(restaurant_id=None)
        add_user_to_repository(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.json()["detail"] == "Current restaurant owner does not have an associated restaurant"
        
    def test_restaurant_not_updated_with_missing_payload_fields(self):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_restaurant_owner(restaurant_id=restaurant.id)
        add_user_to_repository(user)

        payload = self.restaurant_update_payload(name=None, address=None, cuisine=None, active=None)

        response = client.patch(
            self.endpoint,
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == restaurant.name
        assert response_data["address"] == restaurant.address
        assert response_data["cuisine"] == restaurant.cuisine

class TestGetRestaurantByIdEndpoint:

    def parameterize_endpoint(self, restaurant_id: str):
        return f"/api/restaurants/{restaurant_id}"

    @pytest.mark.parametrize(
        "role",
        ["customer", "admin"]
    )
    def test_allows_correct_active_user_and_returns_restaurant(self, role):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_user_with_role(role=role, active=True)
        add_user_to_repository(user)


        response = client.get(
            self.parameterize_endpoint(restaurant.id),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["id"] == restaurant.id

    def test_rejects_wrong_role_user(self):
        #Note: Restaurant owners should use the /me endpoint to get their own restaurant, so they should not be able to access this endpoint for other restaurants.
        #This includes getting their own restaurant by ID, which should be done through the /me endpoint.

        user = create_test_restaurant_owner()
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        response = client.get(
            self.parameterize_endpoint(restaurant.id),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        
    def test_raises_error_if_restaurant_not_found(self):
        user = create_user_with_role(role="customer", active=True)
        add_user_to_repository(user)

        response = client.get(
            self.parameterize_endpoint("non-existent-id"),
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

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

    def test_allows_correct_active_user_and_updates_restaurant(self):
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)

        user = create_test_admin()
        add_user_to_repository(user)

        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == payload["name"]
        assert response_data["address"] == payload["address"]
        assert response_data["cuisine"] == payload["cuisine"]
    
    @pytest.mark.parametrize(
        "role",
        ["customer", "restaurant_owner"]
    )
    def test_rejects_wrong_role_user(self, role):
        user = create_user_with_role(role=role)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_raises_404_if_restaurant_not_found(self):
        user = create_test_admin()
        add_user_to_repository(user)
        payload = self.restaurant_update_payload()

        response = client.patch(
            self.parameterize_endpoint("non-existent-id"),
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_restaurant_not_updated_with_missing_payload_fields(self):
        user = create_test_admin(active=True)
        add_user_to_repository(user)
        restaurant = create_test_restaurant()
        add_restaurant_to_repository(restaurant)
        payload = self.restaurant_update_payload(name=None, address=None, cuisine=None, active=None)

        response = client.patch(
            self.parameterize_endpoint(restaurant.id),
            json=payload,
            headers=auth_header(user)
        )

        assert response.status_code == status.HTTP_200_OK
        response_data = response.json()
        assert response_data["name"] == restaurant.name
        assert response_data["address"] == restaurant.address
        assert response_data["cuisine"] == restaurant.cuisine
