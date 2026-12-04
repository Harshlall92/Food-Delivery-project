from datetime import datetime

from pydantic import BaseModel, Field, PlainSerializer, PositiveInt
from typing_extensions import Annotated, Literal
from uuid6 import uuid7

DeliveryStatus = Literal["unassigned", "assigned", "picked up", "delivered"]
DeliveryTime = Annotated[datetime, PlainSerializer(lambda x: x.isoformat(), return_type=str)]

class Delivery(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid7()), frozen=True)
    order_id: str
    driver_id: str | None = None
    status: DeliveryStatus = "unassigned"
    start_time: DeliveryTime = Field(default_factory=datetime.now)
    end_time: DeliveryTime | None = None  # set when the delivery is delivered

class DeliveryStatusUpdate(BaseModel):
    status: DeliveryStatus

class DeliveryCreate(BaseModel):
    order_id: str

class DeliveryDriverUpdate(BaseModel):
    driver_id: str

class DeliveryResponce(BaseModel):
    delivery_id: str
    order_id: str
    driver_id: str | None = None
    status: DeliveryStatus 
    start_time: DeliveryTime
    end_time: DeliveryTime | None = None
