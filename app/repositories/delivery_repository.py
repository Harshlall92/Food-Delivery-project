from app.repositories.base_repository import BaseRepository
from app.schemas.delivery import Delivery

FILE_PATH = "data/delivery.json"

class DeliveryRepository(BaseRepository[Delivery]):
    def __init__(self):
        super().__init__(file_path = FILE_PATH, model = Delivery)

    async def get_active_by_order_id(self, order_id: str) -> Delivery | None:
        for delivery in await self.get_all():
            if delivery.order_id == order_id and delivery.status != "delivered":
                return delivery
        return None
