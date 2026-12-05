"""One test that walks a single order through the whole system using only the API:
cart -> checkout -> restaurant progression -> delivery -> reports."""
import pytest
from fastapi import status
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.user import CustomerAddress
from tests.util.builders import (
    create_test_admin, create_test_customer, create_test_driver, create_test_menu_item,
    create_test_restaurant, create_test_restaurant_owner,
)
from tests.util.fixtures import *
from tests.util.helpers import add_menu_item_to_repository, add_restaurant_to_repository, add_user_to_repository, auth_header

client = TestClient(app)


@pytest.fixture
def repositories(choose_repositories, mocked_delivery_repository):
    choose_repositories("all")


def test_order_goes_from_cart_to_delivered_and_shows_in_reports(repositories):
    # Setup: one restaurant with two menu items, and one user per role.
    restaurant = create_test_restaurant(name="Kin&Folk")
    add_restaurant_to_repository(restaurant)
    pizza = create_test_menu_item(restaurant.id, name="Pizza", price=12.50)
    soda = create_test_menu_item(restaurant.id, name="Soda", price=2.00)
    add_menu_item_to_repository(pizza)
    add_menu_item_to_repository(soda)

    home = CustomerAddress(label="Home", address_line_1="1 Home St", city="Kelowna", province="BC", postal_code="V1V 1V1")
    customer = create_test_customer(email="customer@example.com", addresses=[home])
    owner = create_test_restaurant_owner(email="owner@example.com", restaurant_id=restaurant.id)
    driver = create_test_driver(email="driver@example.com")
    admin = create_test_admin(email="admin@example.com")
    for user in (customer, owner, driver, admin):
        add_user_to_repository(user)

    def call(method, path, user, **kwargs):
        response = client.request(method, path, headers=auth_header(user), **kwargs)
        assert response.status_code < 400, f"{method} {path} -> {response.status_code}: {response.text}"
        return response

    # 1. Customer builds a cart: 1 pizza, 3 sodas, then changes sodas to 2.
    call("POST", "/api/carts", customer, json={"menu_item_id": pizza.id, "quantity": 1})
    call("POST", "/api/carts/me", customer, json={"menu_item_id": soda.id, "quantity": 3})
    cart = call("PATCH", f"/api/carts/me/items/{soda.id}", customer, json={"quantity": 2}).json()
    assert cart["subtotal"] == "16.50"

    # 2. Checkout creates a pending order and removes the cart.
    order = call("POST", "/api/orders?address_label=Home", customer).json()
    assert order["status"] == "pending"
    assert order["total"] == "16.50"
    assert client.get(f"/api/carts/{customer.id}", headers=auth_header(customer)).status_code == status.HTTP_404_NOT_FOUND

    # 3. The restaurant owner moves the order to ready.
    for next_status in ("confirmed", "preparing", "ready"):
        call("PATCH", f"/api/orders/{order['id']}/status", owner, json={"status": next_status})

    # 4. Delivery: owner creates it, admin assigns the driver, driver picks up and delivers.
    delivery = call("POST", "/api/deliveries", owner, json={"order_id": order["id"]}).json()
    call("PATCH", f"/api/deliveries/{delivery['id']}/driver", admin, json={"driver_id": driver.id})
    call("PATCH", f"/api/deliveries/{delivery['id']}/status", driver, json={"status": "picked up"})
    call("PATCH", f"/api/deliveries/{delivery['id']}/status", driver, json={"status": "delivered"})

    # 5. The customer sees a delivered order with the address and items from checkout.
    details = call("GET", f"/api/orders/{order['id']}", customer).json()
    assert details["status"] == "delivered"
    assert details["delivery_address"]["label"] == "Home"
    assert [(item["menu_item_name"], item["quantity"]) for item in details["items"]] == [("Pizza", 1), ("Soda", 2)]

    # 6. The owner's reports include the delivered order.
    assert call("GET", "/api/reports/order-status-counts", owner).json()["delivered"] == 1
    assert call("GET", "/api/reports/revenue-by-restaurant", owner).json() == {restaurant.id: "16.50"}
    top = call("GET", "/api/reports/top-menu-items", owner).json()
    assert {item["menu_item_id"]: item["quantity"] for item in top} == {pizza.id: 1, soda.id: 2}