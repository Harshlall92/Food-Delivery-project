from fastapi import APIRouter, HTTPException, status

from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.user_repository import UserRepository
from app.schemas.delivery import Delivery, DeliveryCreate, DeliveryDriverUpdate, DeliveryStatusUpdate
from app.services import delivery_service as dService
from app.services.authentication import CurrentUser, validate_role
from app.services.exceptions import (
    ActiveDeliveryExistsError,
    DeliveryNotFoundError,
    DriverNotAssignedError,
    DriverNotFoundError,
    InvalidDeliveryTransitionError,
    InvalidOrderTransitionError,
    InvalidRoleError,
    OrderNotFoundError,
    OrderNotReadyError,
)

router = APIRouter(
    prefix = "/api/deliveries",
    tags = ["delivery"],
)
@router.post(
    "",
    response_model=Delivery,
    status_code=status.HTTP_201_CREATED,
    summary="Create a delivery",
    description=(
        "Creates an unassigned delivery for a ready order. Restaurant owners can create deliveries "
        "for their own restaurant's orders, and admins for any order."
    ),
    responses={
        201: {"description": "Delivery created"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user is not a restaurant owner or admin, or the order is not from the owner's restaurant"},
        404: {"description": "The order does not exist"},
        409: {"description": "The order is not ready, or it already has an active delivery"},
        422: {"description": "Pydantic validation error"},
    },
)
async def create_delivery(current_user: CurrentUser, data: DeliveryCreate):
    validate_role(current_user, "restaurant_owner", "admin")
    try:
        return await dService.create_delivery(DeliveryRepository(), OrderRepository(), data, current_user)
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except OrderNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except (OrderNotReadyError, ActiveDeliveryExistsError) as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.patch(
    "/{delivery_id}/driver",
    response_model=Delivery,
    summary="Assign a driver",
    description="Assigns an existing, active driver to a delivery and returns the updated delivery.",
    responses={
        200: {"description": "Driver assigned"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to assign a driver"},
        404: {"description": "The delivery does not exist, or the driver does not exist, is inactive, or is not a driver"},
        409: {"description": "The delivery is already picked up or delivered"},
        422: {"description": "Pydantic validation error"},
    },
)
async def assign_driver(current_user: CurrentUser, delivery_id: str, data: DeliveryDriverUpdate):
    validate_role(current_user, "admin")
    try:
        return await dService.assign_driver(DeliveryRepository(), UserRepository(), delivery_id, data)
    except (DeliveryNotFoundError, DriverNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidDeliveryTransitionError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.patch(
    "/{delivery_id}/status",
    response_model=Delivery,
    summary="Update a delivery's status",
    description=(
        "Moves a delivery to its next status and moves its order with it. Allowed transitions: "
        "assigned → picked up (the order goes ready → picked up) and picked up → delivered "
        "(the order goes picked up → delivered). A driver is assigned through the driver endpoint, not here. "
        "delivered is final."
    ),
    responses={
        200: {"description": "Delivery status updated"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to update the delivery"},
        404: {"description": "The delivery or its order does not exist"},
        409: {"description": "The delivery cannot make that move, has no driver, or its order cannot move to the matching status; nothing is changed"},
        422: {"description": "The status is invalid or the request is malformed"},
    },
)
async def update_delivery_status(current_user: CurrentUser, delivery_id: str, data: DeliveryStatusUpdate):
    validate_role(current_user, "driver", "admin")
    try:
        return await dService.update_delivery_status(
            DeliveryRepository(), OrderRepository(), delivery_id, data, current_user
        )
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except (DeliveryNotFoundError, OrderNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except (DriverNotAssignedError, InvalidDeliveryTransitionError, InvalidOrderTransitionError) as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get(
    "/{delivery_id}",
    response_model=Delivery,
    summary="Get a delivery",
    description=(
        "Returns a delivery. Customers can view deliveries for their own orders, restaurant owners for their "
        "restaurant's orders, drivers the deliveries assigned to them, and admins any delivery."
    ),
    responses={
        200: {"description": "The delivery"},
        400: {"description": "The user is inactive"},
        401: {"description": "The user is not authenticated"},
        403: {"description": "The user does not have permission to view the delivery"},
        404: {"description": "The delivery does not exist"},
    },
)
async def get_delivery(current_user: CurrentUser, delivery_id: str):
    validate_role(current_user, "customer", "restaurant_owner", "driver", "admin")
    try:
        return await dService.get_delivery(DeliveryRepository(), OrderRepository(), current_user, delivery_id)
    except DeliveryNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidRoleError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
