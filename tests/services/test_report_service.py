import pytest
from decimal import Decimal

from app.services import report_service
from tests.util.builders import create_test_order, create_test_order_item
from tests.util.fixtures import order_item_repository, order_repository



class TestOrderStatusCounts:

    @pytest.mark.anyio
    async def test_counts_orders_by_status(self, order_repository):
        await order_repository.add_record(create_test_order(status="pending"))
        await order_repository.add_record(create_test_order(status="pending"))
        await order_repository.add_record(create_test_order(status="delivered"))

        counts = await report_service.get_order_status_counts(order_repository)

        assert counts["pending"] == 2
        assert counts["delivered"] == 1

    @pytest.mark.anyio
    async def test_statuses_with_no_orders_show_zero(self, order_repository):
        await order_repository.add_record(create_test_order(status="pending"))

        counts = await report_service.get_order_status_counts(order_repository)

        assert counts["cancelled"] == 0
        assert len(counts) == 7

    @pytest.mark.anyio
    async def test_no_orders_returns_all_zeros(self, order_repository):
        counts = await report_service.get_order_status_counts(order_repository)

        assert all(count == 0 for count in counts.values())



class TestRevenueByRestaurant:

    @pytest.mark.anyio
    async def test_adds_up_delivered_orders_per_restaurant(self, order_repository):
        await order_repository.add_record(create_test_order(restaurant_id="r1", status="delivered", total="10.00"))
        await order_repository.add_record(create_test_order(restaurant_id="r1", status="delivered", total="5.50"))
        await order_repository.add_record(create_test_order(restaurant_id="r2", status="delivered", total="8.00"))

        revenue = await report_service.get_revenue_by_restaurant(order_repository)

        assert revenue["r1"] == Decimal("15.50")
        assert revenue["r2"] == Decimal("8.00")

    @pytest.mark.anyio
    async def test_cancelled_and_unfinished_orders_do_not_count(self, order_repository):
        await order_repository.add_record(create_test_order(restaurant_id="r1", status="delivered", total="10.00"))
        await order_repository.add_record(create_test_order(restaurant_id="r1", status="cancelled", total="99.00"))
        await order_repository.add_record(create_test_order(restaurant_id="r1", status="pending", total="50.00"))

        revenue = await report_service.get_revenue_by_restaurant(order_repository)

        assert revenue["r1"] == Decimal("10.00")

    @pytest.mark.anyio
    async def test_no_delivered_orders_returns_empty(self, order_repository):
        await order_repository.add_record(create_test_order(status="pending"))

        revenue = await report_service.get_revenue_by_restaurant(order_repository)

        assert revenue == {}

class TestTopMenuItems:

    @pytest.mark.anyio
    async def test_ranks_items_by_quantity(self, order_repository, order_item_repository):
        order = create_test_order(status="delivered")
        await order_repository.add_record(order)
        await order_item_repository.add_record(create_test_order_item(order_id=order.id, menu_item_id="m1", quantity=2))
        await order_item_repository.add_record(create_test_order_item(order_id=order.id, menu_item_id="m2", quantity=5))

        top = await report_service.get_top_menu_items(order_repository, order_item_repository)

        assert top == [
            {"menu_item_id": "m2", "quantity": 5},
            {"menu_item_id": "m1", "quantity": 2},
        ]

    @pytest.mark.anyio
    async def test_cancelled_orders_do_not_count(self, order_repository, order_item_repository):
        good_order = create_test_order(status="delivered")
        cancelled_order = create_test_order(status="cancelled")
        await order_repository.add_record(good_order)
        await order_repository.add_record(cancelled_order)
        await order_item_repository.add_record(create_test_order_item(order_id=good_order.id, menu_item_id="m1", quantity=1))
        await order_item_repository.add_record(create_test_order_item(order_id=cancelled_order.id, menu_item_id="m2", quantity=10))

        top = await report_service.get_top_menu_items(order_repository, order_item_repository)

        assert top == [{"menu_item_id": "m1", "quantity": 1}]

    @pytest.mark.anyio
    async def test_ties_are_sorted_by_menu_item_id(self, order_repository, order_item_repository):
        order = create_test_order(status="delivered")
        await order_repository.add_record(order)
        await order_item_repository.add_record(create_test_order_item(order_id=order.id, menu_item_id="m2", quantity=3))
        await order_item_repository.add_record(create_test_order_item(order_id=order.id, menu_item_id="m1", quantity=3))

        top = await report_service.get_top_menu_items(order_repository, order_item_repository)

        assert [item["menu_item_id"] for item in top] == ["m1", "m2"]

    @pytest.mark.anyio
    async def test_no_orders_returns_empty_list(self, order_repository, order_item_repository):
        top = await report_service.get_top_menu_items(order_repository, order_item_repository)

        assert top == []

class TestReportsForOneRestaurant:

    async def seed(self, order_repository, order_item_repository):
        """A delivered order at r1 (m1 x 2) and a delivered order at r2 (m2 x 7)."""
        for restaurant_id, menu_item_id, quantity, total in [("r1", "m1", 2, "10.00"), ("r2", "m2", 7, "70.00")]:
            order = create_test_order(restaurant_id=restaurant_id, status="delivered", total=total)
            await order_repository.add_record(order)
            await order_item_repository.add_record(
                create_test_order_item(order_id=order.id, menu_item_id=menu_item_id, quantity=quantity)
            )

    @pytest.mark.anyio
    async def test_counts_only_that_restaurant(self, order_repository, order_item_repository):
        await self.seed(order_repository, order_item_repository)

        counts = await report_service.get_order_status_counts(order_repository, "r1")

        assert counts["delivered"] == 1

    @pytest.mark.anyio
    async def test_revenue_only_for_that_restaurant(self, order_repository, order_item_repository):
        await self.seed(order_repository, order_item_repository)

        revenue = await report_service.get_revenue_by_restaurant(order_repository, "r1")

        assert revenue == {"r1": Decimal("10.00")}

    @pytest.mark.anyio
    async def test_top_items_only_for_that_restaurant(self, order_repository, order_item_repository):
        await self.seed(order_repository, order_item_repository)

        top = await report_service.get_top_menu_items(order_repository, order_item_repository, restaurant_id="r1")

        assert top == [{"menu_item_id": "m1", "quantity": 2}]