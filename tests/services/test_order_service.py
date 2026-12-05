from decimal import Decimal

import pytest

from app.schemas.menu_item import MenuItem
from app.schemas.order import OrderCreate, OrderStatusUpdate
from app.schemas.restaurant import Restaurant
from app.schemas.user import CustomerAddress
from app.services import order_service
from app.services.exceptions import (
    CartNotFoundError,
    CartRestaurantMismatchError,
    CustomerNotFoundError,
    EmptyCartCheckoutError,
    InactiveMenuItemError,
    InactiveRestaurantError,
    InactiveUserError,
    InvalidRoleError,
    MenuItemNotFoundError,
    RestaurantNotFoundError,
    CustomerAddressNotFoundError,
    InvalidOrderStatusError,
    InvalidOrderTransitionError,
    OrderNotCancellableError,
    OrderNotFoundError
)
from tests.util.builders import create_test_customer, create_test_restaurant_owner, create_test_admin, create_test_cart, create_test_cart_item, create_test_order, create_test_order_item, create_test_customer_address
from tests.util.fixtures import (
    cart_repository, menu_item_repository, order_item_repository,
    order_repository, restaurant_repository, user_repository,
)
from tests.util.helpers import add_user_to_repository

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

@pytest.fixture
def repositories(order_repository, order_item_repository, cart_repository,
                 user_repository, restaurant_repository, menu_item_repository):
    return (order_repository, order_item_repository, cart_repository,
            user_repository, restaurant_repository, menu_item_repository)


async def seed_checkout_data(repositories):
    """Customers (active, inactive, owner), an active and an inactive restaurant, and menu items:
    m1 and m2 available in r1, m3 unavailable in r1, m4 available in r2."""
    _, _, _, user_repository, restaurant_repository, menu_item_repository = repositories

    customer = create_test_customer(email="customer@example.com", addresses=address)
    inactive_customer = create_test_customer(email="inactive@example.com", active=False, addresses=address)
    owner = create_test_restaurant_owner(email="owner@example.com")
    for user in (customer, inactive_customer, owner):
        await user_repository.add_record(user)

    await restaurant_repository.add_record(Restaurant(id="r1", name="Open", address="1 Main", cuisine="korean"))
    await restaurant_repository.add_record(Restaurant(id="r2", name="Closed", address="2 Main", cuisine="thai", active=False))

    await menu_item_repository.add_record(MenuItem(id="m1", restaurant_id="r1", name="Pizza", price=5.0))
    await menu_item_repository.add_record(MenuItem(id="m2", restaurant_id="r1", name="Soda", price=2.5))
    await menu_item_repository.add_record(MenuItem(id="m3", restaurant_id="r1", name="Soup", price=4.0, available=False))
    await menu_item_repository.add_record(MenuItem(id="m4", restaurant_id="r2", name="Curry", price=9.0))

    return customer, inactive_customer, owner


async def add_cart(repositories, customer_id, restaurant_id="r1", items=None):
    cart_repository = repositories[2]
    if items is None:
        items = [create_test_cart_item(menu_item_id="m1", quantity=2, price="4.00")]
    await cart_repository.add_record(create_test_cart(customer_id=customer_id, restaurant_id=restaurant_id, items=items))


async def checkout(repositories, customer_id):
    return await order_service.checkout_cart(*repositories, data=OrderCreate(customer_id=customer_id))


class TestCheckoutSuccess:

    @pytest.mark.anyio
    async def test_checkout_persists_order_and_items_and_deletes_cart(self, repositories):
        order_repository, order_item_repository, cart_repository, *_ = repositories
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, items=[
            create_test_cart_item(menu_item_id="m1", quantity=2, price="4.00"),
            create_test_cart_item(menu_item_id="m2", quantity=1, price="2.50"),
        ])

        order = await checkout(repositories, customer.id)

        assert order.customer_id == customer.id
        assert order.restaurant_id == "r1"
        assert order.status == "pending"
        assert await order_repository.get_by_id(order.id) == order

        items = await order_item_repository.get_items_by_order_id(order.id)
        assert [(i.menu_item_id, i.quantity, i.price_per_item) for i in items] == [
            ("m1", 2, Decimal("5.00")),
            ("m2", 1, Decimal("2.50")),
        ]

        assert await cart_repository.get_cart_by_customer_id(customer.id) is None

    @pytest.mark.anyio
    async def test_checkout_recalculates_total_from_current_prices(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)
        # The cart stored pizza at 4.00, but the menu now says 5.00
        await add_cart(repositories, customer.id)

        order = await checkout(repositories, customer.id)

        assert order.total == Decimal("10.00")


class TestCheckoutCustomerErrors:

    @pytest.mark.anyio
    async def test_customer_not_found(self, repositories):
        await seed_checkout_data(repositories)

        with pytest.raises(CustomerNotFoundError):
            await checkout(repositories, "missing")

    @pytest.mark.anyio
    async def test_user_is_not_a_customer(self, repositories):
        _, _, owner = await seed_checkout_data(repositories)

        with pytest.raises(InvalidRoleError):
            await checkout(repositories, owner.id)

    @pytest.mark.anyio
    async def test_customer_is_inactive(self, repositories):
        _, inactive_customer, _ = await seed_checkout_data(repositories)

        with pytest.raises(InactiveUserError):
            await checkout(repositories, inactive_customer.id)


class TestCheckoutCartErrors:

    @pytest.mark.anyio
    async def test_cart_not_found(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)

        with pytest.raises(CartNotFoundError):
            await checkout(repositories, customer.id)

    @pytest.mark.anyio
    async def test_empty_cart(self, repositories):
        order_repository = repositories[0]
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, items=[])

        with pytest.raises(EmptyCartCheckoutError):
            await checkout(repositories, customer.id)
        assert await order_repository.get_all() == []


class TestCheckoutRestaurantErrors:

    @pytest.mark.anyio
    async def test_restaurant_not_found(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, restaurant_id="missing")

        with pytest.raises(RestaurantNotFoundError):
            await checkout(repositories, customer.id)

    @pytest.mark.anyio
    async def test_restaurant_inactive(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, restaurant_id="r2",
                       items=[create_test_cart_item(menu_item_id="m4", price="9.00")])

        with pytest.raises(InactiveRestaurantError):
            await checkout(repositories, customer.id)


class TestCheckoutMenuItemErrors:

    @pytest.mark.anyio
    async def test_menu_item_not_found(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, items=[create_test_cart_item(menu_item_id="missing")])

        with pytest.raises(MenuItemNotFoundError):
            await checkout(repositories, customer.id)

    @pytest.mark.anyio
    async def test_menu_item_inactive(self, repositories):
        order_repository, _, cart_repository, *_ = repositories
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, items=[create_test_cart_item(menu_item_id="m3")])

        with pytest.raises(InactiveMenuItemError):
            await checkout(repositories, customer.id)
        # A failed checkout saves nothing and keeps the cart
        assert await order_repository.get_all() == []
        assert await cart_repository.get_cart_by_customer_id(customer.id) is not None

    @pytest.mark.anyio
    async def test_menu_item_from_another_restaurant(self, repositories):
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id, items=[create_test_cart_item(menu_item_id="m4")])

        with pytest.raises(CartRestaurantMismatchError):
            await checkout(repositories, customer.id)


class TestCheckoutSaveFailures:

    @pytest.mark.anyio
    async def test_order_items_save_fails_removes_order_and_keeps_cart(self, repositories, monkeypatch):
        order_repository, order_item_repository, cart_repository, *_ = repositories
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id)

        async def broken_save(order_items):
            raise OSError("disk full")
        monkeypatch.setattr(order_item_repository, "add_order_items", broken_save)

        with pytest.raises(OSError):
            await checkout(repositories, customer.id)

        assert await order_repository.get_all() == []
        assert await cart_repository.get_cart_by_customer_id(customer.id) is not None

    @pytest.mark.anyio
    async def test_order_save_fails_keeps_cart(self, repositories, monkeypatch):
        order_repository, _, cart_repository, *_ = repositories
        customer, _, _ = await seed_checkout_data(repositories)
        await add_cart(repositories, customer.id)

        async def broken_save(order):
            raise OSError("disk full")
        monkeypatch.setattr(order_repository, "add_record", broken_save)

        with pytest.raises(OSError):
            await checkout(repositories, customer.id)

        assert await cart_repository.get_cart_by_customer_id(customer.id) is not None

VALID_PATCH_TRANSITIONS = [
    ("pending", "confirmed"),
    ("pending", "cancelled"),
    ("confirmed", "preparing"),
    ("confirmed", "cancelled"),
    ("preparing", "ready"),
]

DELIVERY_TRANSITIONS = [
    ("ready", "picked up"),
    ("picked up", "delivered"),
]

INVALID_TRANSITIONS = [
    ("pending", "ready"),
    ("pending", "preparing"),
    ("pending", "pending"),
    ("preparing", "cancelled"),
    ("ready", "pending"),
    ("delivered", "pending"),
    ("delivered", "cancelled"),
    ("cancelled", "confirmed"),
]

class TestOrderSnapshot:

    async def checkout_with_address(self, repositories):
        user_repository = repositories[3]
        await seed_checkout_data(repositories)
        customer = create_test_customer(
            email="withaddress@example.com",
            addresses=[create_test_customer_address(address_line_1="1 Old St")],
        )
        await user_repository.add_record(customer)
        await add_cart(repositories, customer.id)
        order = await checkout(repositories, customer.id)
        return customer, order

    @pytest.mark.anyio
    async def test_checkout_saves_names_and_address(self, repositories):
        order_repository, order_item_repository, *_ = repositories
        _, order = await self.checkout_with_address(repositories)

        saved_order = await order_repository.get_by_id(order.id)
        saved_items = await order_item_repository.get_items_by_order_id(order.id)

        assert saved_order.restaurant_name == "Open"
        assert saved_order.delivery_address.address_line_1 == "1 Old St"
        assert saved_items[0].menu_item_name == "Pizza"

    @pytest.mark.anyio
    async def test_later_changes_do_not_change_old_order(self, repositories):
        order_repository, order_item_repository, _, user_repository, restaurant_repository, menu_item_repository = repositories
        customer, order = await self.checkout_with_address(repositories)

        await menu_item_repository.update_record("m1", MenuItem(id="m1", restaurant_id="r1", name="Margherita", price=8.0))
        await restaurant_repository.update_record("r1", Restaurant(id="r1", name="Renamed", address="1 Main", cuisine="korean"))
        await user_repository.update_record(customer.id, customer.model_copy(
            update={"addresses": [create_test_customer_address(address_line_1="2 New St")]}
        ))

        saved_order = await order_repository.get_by_id(order.id)
        saved_items = await order_item_repository.get_items_by_order_id(order.id)

        assert saved_order.restaurant_name == "Open"
        assert saved_order.total == Decimal("10.00")
        assert saved_order.delivery_address.address_line_1 == "1 Old St"
        assert saved_items[0].menu_item_name == "Pizza"
        assert saved_items[0].price_per_item == Decimal("5.00")

    @pytest.mark.anyio
    async def test_viewing_order_shows_snapshot_names(self, repositories):
        order_repository, order_item_repository, _, user_repository, restaurant_repository, menu_item_repository = repositories
        _, order = await self.checkout_with_address(repositories)

        await menu_item_repository.update_record("m1", MenuItem(id="m1", restaurant_id="r1", name="Margherita", price=8.0))
        await restaurant_repository.update_record("r1", Restaurant(id="r1", name="Renamed", address="1 Main", cuisine="korean"))

        response = await order_service.get_order(
            order_repository, order_item_repository, user_repository,
            restaurant_repository, menu_item_repository, create_test_admin(), order.id,
        )

        assert response.restaurant_name == "Open"
        assert response.items[0].menu_item_name == "Pizza"
        assert response.delivery_address.address_line_1 == "1 Old St"

    @pytest.mark.anyio
    async def test_customer_without_address_cannot_checkout(self, repositories):
        cart_repository, user_repository = repositories[2], repositories[3]
        await seed_checkout_data(repositories)
        customer = create_test_customer(email="no-address@example.com")
        await user_repository.add_record(customer)
        await add_cart(repositories, customer.id)

        with pytest.raises(CustomerAddressNotFoundError):
            await checkout(repositories, customer.id)

        assert await cart_repository.get_cart_by_customer_id(customer.id) is not None

class TestValidateStatusTransition:

    @pytest.mark.parametrize("current, new", VALID_PATCH_TRANSITIONS)
    def test_allows_every_valid_transition(self, current, new):
        order_service.validate_status_transition(current, new)

    @pytest.mark.parametrize("current, new", DELIVERY_TRANSITIONS)
    def test_allows_delivery_transitions_only_through_delivery(self, current, new):
        order_service.validate_status_transition(current, new, via_delivery=True)

        with pytest.raises(InvalidOrderTransitionError, match="through the order's delivery"):
            order_service.validate_status_transition(current, new)

    @pytest.mark.parametrize("current, new", INVALID_TRANSITIONS)
    def test_rejects_invalid_transitions(self, current, new):
        with pytest.raises(InvalidOrderTransitionError, match=f"Cannot change order status from '{current}' to '{new}'"):
            order_service.validate_status_transition(current, new, via_delivery=True)

    @pytest.mark.parametrize("final_status", ["delivered", "cancelled"])
    def test_final_statuses_have_no_next_status(self, final_status):
        assert order_service.ORDER_STATUS_TRANSITIONS[final_status] == set()


class TestUpdateOrderStatus:

    current_user = create_test_admin()

    @pytest.mark.anyio
    async def test_update_status_returns_updated_order(self, order_repository):
        order = create_test_order()
        await order_repository.add_record(order)

        result = await order_service.update_order_status(order_repository, order.id, OrderStatusUpdate(status="confirmed"), current_user=self.current_user)

        assert result.status == "confirmed"
        assert result.id == order.id
        assert result.total == order.total
        assert result.customer_id == order.customer_id

    @pytest.mark.anyio
    async def test_update_status_is_persisted(self, order_repository):
        order = create_test_order()
        await order_repository.add_record(order)

        await order_service.update_order_status(order_repository, order.id, OrderStatusUpdate(status="confirmed"), self.current_user)

        assert (await order_repository.get_by_id(order.id)).status == "confirmed"

    @pytest.mark.anyio
    @pytest.mark.parametrize("current, new", VALID_PATCH_TRANSITIONS)
    async def test_every_valid_transition(self, order_repository, current, new):
        order = create_test_order(status=current)
        await order_repository.add_record(order)

        result = await order_service.update_order_status(order_repository, order.id, OrderStatusUpdate(status=new), self.current_user)

        assert result.status == new
        assert (await order_repository.get_by_id(order.id)).status == new

    @pytest.mark.anyio
    @pytest.mark.parametrize("current, new", INVALID_TRANSITIONS + DELIVERY_TRANSITIONS)
    async def test_invalid_transition_is_rejected_and_order_unchanged(self, order_repository, current, new):
        order = create_test_order(status=current)
        await order_repository.add_record(order)

        with pytest.raises(InvalidOrderTransitionError):
            await order_service.update_order_status(order_repository, order.id, OrderStatusUpdate(status=new), self.current_user)

        assert await order_repository.get_by_id(order.id) == order

    @pytest.mark.anyio
    @pytest.mark.parametrize("bad_status", ["shipped", "Pending", "picked_up", ""])
    async def test_invalid_status_is_rejected(self, order_repository, bad_status):
        order = create_test_order()
        await order_repository.add_record(order)

        # model_construct skips Pydantic validation, so the service's own check is what's tested
        with pytest.raises(InvalidOrderStatusError):
            await order_service.update_order_status(
                order_repository, order.id, OrderStatusUpdate.model_construct(status=bad_status), self.current_user
            )
        assert (await order_repository.get_by_id(order.id)).status == "pending"

    @pytest.mark.anyio
    async def test_missing_order_raises(self, order_repository):
        with pytest.raises(OrderNotFoundError, match="Order with id missing not found."):
            await order_service.update_order_status(order_repository, "missing", OrderStatusUpdate(status="ready"), self.current_user)

    @pytest.mark.anyio
    async def test_restaurant_owner_cannot_update_other_restaurant_order(self, order_repository):
        owner = create_test_restaurant_owner(restaurant_id="r1")
        other_order = create_test_order(restaurant_id="r2")
        await order_repository.add_record(other_order)

        with pytest.raises(InvalidRoleError, match=f"Restaurant owner with id {owner.id} does not own the restaurant for this order."):
            await order_service.update_order_status(order_repository, other_order.id, OrderStatusUpdate(status="ready"), owner)


class TestCancelOrder:

    @pytest.mark.anyio
    @pytest.mark.parametrize("current", ["pending", "confirmed"])
    async def test_customer_cancels_own_eligible_order(self, order_repository, current):
        customer = create_test_customer(addresses=address)
        order = create_test_order(customer_id=customer.id, status=current)
        await order_repository.add_record(order)

        result = await order_service.cancel_order(order_repository, order.id, customer)

        assert result.status == "cancelled"
        assert (await order_repository.get_by_id(order.id)).status == "cancelled"

    @pytest.mark.anyio
    @pytest.mark.parametrize("current", ["preparing", "ready", "picked up", "delivered", "cancelled"])
    async def test_ineligible_order_is_not_cancelled(self, order_repository, current):
        customer = create_test_customer(addresses=address)
        order = create_test_order(customer_id=customer.id, status=current)
        await order_repository.add_record(order)

        with pytest.raises(OrderNotCancellableError, match=f"cannot be cancelled because it is '{current}'"):
            await order_service.cancel_order(order_repository, order.id, customer)

        assert await order_repository.get_by_id(order.id) == order

    @pytest.mark.anyio
    async def test_admin_and_restaurant_owner_can_cancel(self, order_repository):
        owner = create_test_restaurant_owner(restaurant_id="r1")
        owner_order = create_test_order(restaurant_id="r1")
        admin_order = create_test_order(restaurant_id="r2")
        await order_repository.add_record(owner_order)
        await order_repository.add_record(admin_order)

        assert (await order_service.cancel_order(order_repository, owner_order.id, owner)).status == "cancelled"
        assert (await order_service.cancel_order(order_repository, admin_order.id, create_test_admin())).status == "cancelled"

    @pytest.mark.anyio
    async def test_customer_cannot_cancel_another_customers_order(self, order_repository):
        customer = create_test_customer(addresses=address)
        order = create_test_order(customer_id="someone_else")
        await order_repository.add_record(order)

        with pytest.raises(InvalidRoleError, match=f"Customer with id {customer.id} does not own this order."):
            await order_service.cancel_order(order_repository, order.id, customer)

        assert (await order_repository.get_by_id(order.id)).status == "pending"

    @pytest.mark.anyio
    async def test_restaurant_owner_cannot_cancel_other_restaurant_order(self, order_repository):
        owner = create_test_restaurant_owner(restaurant_id="r1")
        order = create_test_order(restaurant_id="r2")
        await order_repository.add_record(order)

        with pytest.raises(InvalidRoleError):
            await order_service.cancel_order(order_repository, order.id, owner)

    @pytest.mark.anyio
    async def test_missing_order_raises(self, order_repository):
        with pytest.raises(OrderNotFoundError, match="Order with id missing not found."):
            await order_service.cancel_order(order_repository, "missing", create_test_admin())


async def seed_orders(repositories):
    """Three orders on top of the checkout data: two for the customer (r1 pending, r2 ready)
    and one for the second customer (r1 ready), each with one item."""
    order_repository, order_item_repository, *_ = repositories
    customer, other_customer, _ = await seed_checkout_data(repositories)

    orders = [
        create_test_order(customer_id=customer.id, restaurant_id="r1", status="pending", total="10.00"),
        create_test_order(customer_id=customer.id, restaurant_id="r2", status="ready", total="9.00"),
        create_test_order(customer_id=other_customer.id, restaurant_id="r1", status="ready", total="2.50"),
    ]
    for order, (menu_item_id, quantity, price) in zip(orders, [("m1", 2, "5.00"), ("m4", 1, "9.00"), ("m2", 1, "2.50")]):
        await order_repository.add_record(order)
        await order_item_repository.add_order_items([
            create_test_order_item(order_id=order.id, menu_item_id=menu_item_id, quantity=quantity, price_per_item=price)
        ])

    return customer, other_customer, orders


async def get_order(repositories, current_user, order_id):
    order_repository, order_item_repository, _, user_repository, restaurant_repository, menu_item_repository = repositories
    return await order_service.get_order(
        order_repository, order_item_repository, user_repository, restaurant_repository, menu_item_repository, current_user, order_id
    )


async def query_orders(repositories, current_user, **filters):
    order_repository, order_item_repository, _, user_repository, restaurant_repository, menu_item_repository = repositories
    return await order_service.query_orders(
        order_repository, order_item_repository, user_repository, restaurant_repository, menu_item_repository, current_user, **filters
    )


class TestGetOrder:

    @pytest.mark.anyio
    async def test_get_order_returns_response_with_items(self, repositories):
        _, _, orders = await seed_orders(repositories)
        admin = create_test_admin()

        response = await get_order(repositories, admin, orders[0].id)

        assert response.order_id == orders[0].id
        assert response.customer_name == "Test User"
        assert response.restaurant_name == "Open"
        assert response.status == "pending"
        assert response.total == Decimal("10.00")
        assert [(i.menu_item_name, i.quantity, i.price_per_item) for i in response.items] == [
            ("Pizza", 2, Decimal("5.00"))
        ]

    @pytest.mark.anyio
    async def test_get_order_missing_raises(self, repositories):
        admin = create_test_admin()
        with pytest.raises(OrderNotFoundError, match="Order with id missing not found."):
            await get_order(repositories, admin,"missing")

    @pytest.mark.anyio
    async def test_customer_can_get_own_order(self, repositories):
        customer, _, orders = await seed_orders(repositories)

        response = await get_order(repositories, customer, orders[0].id)

        assert response.order_id == orders[0].id

    @pytest.mark.anyio
    async def test_customer_cannot_get_other_customer_order(self, repositories):
        customer, other_customer, orders = await seed_orders(repositories)

        with pytest.raises(InvalidRoleError, match="Customer with id .* does not own this order."):
            await get_order(repositories, customer, orders[2].id)

    @pytest.mark.anyio
    async def test_restaurant_owner_can_get_own_restaurant_order(self, repositories):
        _, _, orders = await seed_orders(repositories)
        owner = create_test_restaurant_owner(restaurant_id="r1")

        response = await get_order(repositories, owner, orders[0].id)

        assert response.order_id == orders[0].id

    @pytest.mark.anyio
    async def test_restaurant_owner_cannot_get_other_restaurant_order(self, repositories):
        _, _, orders = await seed_orders(repositories)
        owner = create_test_restaurant_owner(restaurant_id="r1")

        with pytest.raises(InvalidRoleError, match="Restaurant owner with id .* does not own the restaurant for this order."):
            await get_order(repositories, owner, orders[1].id)


class TestQueryOrders:

    @pytest.mark.anyio
    async def test_no_matching_orders_returns_empty_list(self, repositories):
        await seed_orders(repositories)
        admin = create_test_admin()

        assert await query_orders(repositories, current_user=admin, customer_id="nobody") == []

    @pytest.mark.anyio
    async def test_no_filters_returns_all_orders_with_items(self, repositories):
        _, _, orders = await seed_orders(repositories)
        admin = create_test_admin()

        responses = await query_orders(repositories, current_user=admin)

        assert [r.order_id for r in responses] == [o.id for o in orders]
        assert all(len(r.items) == 1 for r in responses)
        
    class TestRequestByAdmin:

        @pytest.mark.anyio
        async def test_admin_can_filter_by_customer(self, repositories):
            customer, other_customer, orders = await seed_orders(repositories)
            admin = create_test_admin()

            responses = await query_orders(repositories, current_user=admin, customer_id=customer.id)

            assert [r.order_id for r in responses] == [orders[0].id, orders[1].id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_admin_can_filter_by_restaurant(self, repositories):
            _, _, orders = await seed_orders(repositories)
            admin = create_test_admin()

            responses = await query_orders(repositories, current_user=admin, restaurant_id="r1")

            assert [r.order_id for r in responses] == [orders[0].id, orders[2].id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_admin_can_filter_by_status(self, repositories):
            _, _, orders = await seed_orders(repositories)
            admin = create_test_admin()

            responses = await query_orders(repositories, current_user=admin, status="ready")

            assert [r.order_id for r in responses] == [orders[1].id, orders[2].id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_admin_can_combine_filters(self, repositories):
            customer, _, orders = await seed_orders(repositories)
            admin = create_test_admin()

            responses = await query_orders(repositories, current_user=admin, customer_id=customer.id, restaurant_id="r1", status="pending")

            assert [r.order_id for r in responses] == [orders[0].id]
            assert all(len(r.items) == 1 for r in responses)

    class TestRequestByCustomer:

        @pytest.mark.anyio
        async def test_no_filters_returns_all_orders_for_customer(self, repositories):
            customer, _, orders = await seed_orders(repositories)

            responses = await query_orders(repositories, current_user=customer)

            assert [r.order_id for r in responses] == [o.id for o in orders if o.customer_id == customer.id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_customer_cannot_see_other_customers_orders(self, repositories):
            customer, other_customer, orders = await seed_orders(repositories)

            with pytest.raises(InvalidRoleError, match="Customers can only query their own orders."):
                responses = await query_orders(repositories, current_user=customer, customer_id=other_customer.id)

        @pytest.mark.anyio
        async def test_customer_can_filter_by_status(self, repositories):
            customer, _, orders = await seed_orders(repositories)

            responses = await query_orders(repositories, current_user=customer, status="ready")

            assert [r.order_id for r in responses] == [orders[1].id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_customer_can_filter_by_restaurant(self, repositories):
            customer, _, orders = await seed_orders(repositories)

            responses = await query_orders(repositories, current_user=customer, restaurant_id="r1")

            assert [r.order_id for r in responses] == [orders[0].id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_customer_can_combine_filters(self, repositories):
            customer, _, orders = await seed_orders(repositories)

            responses = await query_orders(repositories, current_user=customer, restaurant_id="r1", status="pending")

            assert [r.order_id for r in responses] == [orders[0].id]
            assert all(len(r.items) == 1 for r in responses)

    class TestRequestByRestaurantOwner:

        @pytest.mark.anyio
        async def test_no_filters_returns_all_orders_with_items_for_restaurant_owner(self, repositories):
            _, _, orders = await seed_orders(repositories)
            owner = create_test_restaurant_owner(restaurant_id="r1")

            responses = await query_orders(repositories, current_user=owner)

            assert [r.order_id for r in responses] == [o.id for o in orders if o.restaurant_id == owner.restaurant_id]
            assert all(len(r.items) == 1 for r in responses)

        @pytest.mark.anyio
        async def test_restaurant_owner_cannot_see_other_restaurants_orders(self, repositories):
            _, _, orders = await seed_orders(repositories)
            owner = create_test_restaurant_owner(restaurant_id="r1")

            with pytest.raises(InvalidRoleError, match="Restaurant owners can only query their own restaurant's orders."):
                responses = await query_orders(repositories, current_user=owner, restaurant_id="r2")

        @pytest.mark.anyio
        async def test_restaurant_owner_can_filter_by_customer(self, repositories):
            customer, _, orders = await seed_orders(repositories)
            owner = create_test_restaurant_owner(restaurant_id="r1")

            responses = await query_orders(repositories, current_user=owner, customer_id=customer.id)

            assert [r.order_id for r in responses] == [orders[0].id]

        @pytest.mark.anyio
        async def test_restaurant_owner_can_filter_by_status(self, repositories):
            _, _, orders = await seed_orders(repositories)
            owner = create_test_restaurant_owner(restaurant_id="r1")

            responses = await query_orders(repositories, current_user=owner, status="ready")

            assert [r.order_id for r in responses] == [orders[2].id]

        @pytest.mark.anyio
        async def test_restaurant_owner_can_combine_filters(self, repositories):
            customer, _, orders = await seed_orders(repositories)
            owner = create_test_restaurant_owner(restaurant_id="r1")

            responses = await query_orders(repositories, current_user=owner, customer_id=customer.id, status="pending")

            assert [r.order_id for r in responses] == [orders[0].id]


HOME = CustomerAddress(label="Home", address_line_1="1 Home St", city="Kelowna", province="BC", postal_code="V1V 1V1")
WORK = CustomerAddress(label="Work", address_line_1="2 Work Ave", city="Kelowna", province="BC", postal_code="V1V 2V2")


class TestCheckoutDeliveryAddress:

    async def add_customer_with_addresses(self, repositories):
        user_repository = repositories[3]
        await seed_checkout_data(repositories)
        customer = create_test_customer(email="addresses@example.com", addresses=[HOME, WORK])
        await user_repository.add_record(customer)
        await add_cart(repositories, customer.id)
        return customer

    @pytest.mark.anyio
    async def test_uses_first_saved_address_by_default(self, repositories):
        customer = await self.add_customer_with_addresses(repositories)

        order = await checkout(repositories, customer.id)

        assert order.delivery_address == HOME

    @pytest.mark.anyio
    async def test_uses_chosen_address(self, repositories):
        customer = await self.add_customer_with_addresses(repositories)

        order = await order_service.checkout_cart(*repositories, data=OrderCreate(customer_id=customer.id, address_label="Work"))

        assert order.delivery_address == WORK

    @pytest.mark.anyio
    async def test_unknown_address_label_raises_and_keeps_cart(self, repositories):
        cart_repository = repositories[2]
        customer = await self.add_customer_with_addresses(repositories)

        with pytest.raises(CustomerAddressNotFoundError):
            await order_service.checkout_cart(*repositories, data=OrderCreate(customer_id=customer.id, address_label="Cottage"))

        assert await cart_repository.get_cart_by_customer_id(customer.id) is not None

    @pytest.mark.anyio
    async def test_order_saves_customer_name(self, repositories):
        order_repository, _, _, user_repository, *_ = repositories
        customer = await self.add_customer_with_addresses(repositories)

        order = await checkout(repositories, customer.id)
        await user_repository.update_record(customer.id, customer.model_copy(update={"first_name": "Renamed"}))

        assert (await order_repository.get_by_id(order.id)).customer_name == "Test User"