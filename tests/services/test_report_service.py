import pytest

from app.services import report_service
from tests.util.builders import create_test_order
from tests.util.fixtures import order_repository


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