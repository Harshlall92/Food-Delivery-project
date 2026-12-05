import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from tests.util.builders import create_test_admin, create_test_customer, create_test_order, create_test_restaurant_owner
from tests.util.fixtures import *
from tests.util.helpers import add_order_to_repository, add_user_to_repository, auth_header

client = TestClient(app)

ENDPOINTS = [
    "/api/reports/order-status-counts",
    "/api/reports/revenue-by-restaurant",
    "/api/reports/top-menu-items",
]


@pytest.fixture
def repositories(mocked_user_repository, mocked_order_repository, mocked_order_item_repository):
    pass


class TestReportsAuthorization:

    def test_requires_login(self, repositories):
        for endpoint in ENDPOINTS:
            response = client.get(endpoint)
            assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_customer_is_forbidden(self, repositories):
        customer = create_test_customer(email="customer@example.com")
        add_user_to_repository(customer)

        for endpoint in ENDPOINTS:
            response = client.get(endpoint, headers=auth_header(customer))
            assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_admin_and_owner_are_allowed(self, repositories):
        admin = create_test_admin(email="admin@example.com")
        owner = create_test_restaurant_owner(email="owner@example.com")
        add_user_to_repository(admin)
        add_user_to_repository(owner)

        for user in [admin, owner]:
            for endpoint in ENDPOINTS:
                response = client.get(endpoint, headers=auth_header(user))
                assert response.status_code == status.HTTP_200_OK


class TestReportsResults:

    def test_order_status_counts(self, repositories):
        admin = create_test_admin(email="admin@example.com")
        add_user_to_repository(admin)
        add_order_to_repository(create_test_order(status="pending"))
        add_order_to_repository(create_test_order(status="delivered"))

        response = client.get("/api/reports/order-status-counts", headers=auth_header(admin))

        assert response.json()["pending"] == 1
        assert response.json()["delivered"] == 1
        assert response.json()["cancelled"] == 0

    def test_revenue_only_counts_delivered(self, repositories):
        admin = create_test_admin(email="admin@example.com")
        add_user_to_repository(admin)
        add_order_to_repository(create_test_order(restaurant_id="r1", status="delivered", total="10.00"))
        add_order_to_repository(create_test_order(restaurant_id="r1", status="cancelled", total="99.00"))

        response = client.get("/api/reports/revenue-by-restaurant", headers=auth_header(admin))

        assert response.json() == {"r1": "10.00"}

    def test_top_items_rejects_invalid_limit(self, repositories):
        admin = create_test_admin(email="admin@example.com")
        add_user_to_repository(admin)

        response = client.get("/api/reports/top-menu-items?limit=0", headers=auth_header(admin))

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

class TestReportsAreScopedForOwners:

    def test_owner_only_sees_own_restaurant(self, repositories):
        owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id="r1")
        admin = create_test_admin(email="admin@example.com")
        add_user_to_repository(owner)
        add_user_to_repository(admin)
        add_order_to_repository(create_test_order(restaurant_id="r1", status="delivered", total="10.00"))
        add_order_to_repository(create_test_order(restaurant_id="r2", status="delivered", total="70.00"))

        owner_revenue = client.get("/api/reports/revenue-by-restaurant", headers=auth_header(owner)).json()
        owner_counts = client.get("/api/reports/order-status-counts", headers=auth_header(owner)).json()
        admin_revenue = client.get("/api/reports/revenue-by-restaurant", headers=auth_header(admin)).json()

        assert owner_revenue == {"r1": "10.00"}
        assert owner_counts["delivered"] == 1
        assert admin_revenue == {"r1": "10.00", "r2": "70.00"}

    def test_owner_without_restaurant_sees_nothing(self, repositories):
        owner = create_test_restaurant_owner(email="owner@example.com")
        add_user_to_repository(owner)
        add_order_to_repository(create_test_order(restaurant_id="r1", status="delivered", total="10.00"))

        response = client.get("/api/reports/revenue-by-restaurant", headers=auth_header(owner))

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {}