from app.repositories.base_repository import BaseRepository
from app.schemas.delivery import Delivery, DeliveryStatusUpdate

FILE_PATH = "data/delivery.json"

class DeliveryRepository(BaseRepository[Delivery]):
    def __init__(self):
        super().__init__(file_path = FILE_PATH, model = Delivery)

