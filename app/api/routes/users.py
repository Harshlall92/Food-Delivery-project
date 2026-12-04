from fastapi import APIRouter, HTTPException, status

from app.repositories.restaurant_repository import RestaurantRepository
from app.services.authentication import CurrentUser, validate_role
from app.services.exceptions import DuplicateItemError, InvalidCredentialsError, ItemNotFoundError
from app.repositories.user_repository import UserRepository
from app.schemas.user import AnyUser, Customer, CustomerAddress, RestaurantOwner, RestaurantOwnerUpdate, UserCreate, UserUpdate, Driver
import app.services.user_service as uService

router = APIRouter(prefix="/api/users", tags=["users"])

customer_router = APIRouter(prefix="/c", tags=["users", "customers"])
restaurant_owner_router = APIRouter(prefix="/r", tags=["users", "restaurant_owners"])
driver_router = APIRouter(prefix="/d", tags=["users", "drivers"])

router.include_router(customer_router)
router.include_router(restaurant_owner_router)
router.include_router(driver_router)


@router.get("/me",
    response_model=AnyUser,
    response_model_exclude={"password"},
    description="Get the current authenticated user's information",
    responses={
        200: {"description": "Successfully retrieved user information"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
    }
)
async def get_current_user(current_user: CurrentUser):
    return current_user

@router.get("/me",
    response_model=AnyUser,
    response_model_exclude={"password"},
    description="Get the current authenticated user's information",
    responses={
        200: {"description": "Successfully retrieved user information"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
    }
)
async def get_current_user(current_user: CurrentUser):
    return current_user

@customer_router.post("",
        status_code=status.HTTP_201_CREATED,
        responses={
            201: {"description": "Customer created successfully"},
            409: {"description": "Customer with this email already exists"},
            422: {"description": "Invalid input data"}
        },
        response_model=Customer,
        description="Create a new customer account",
)
async def create_customer(user: UserCreate):
    try:
        customer = await uService.create_customer(UserRepository(), user)
        return customer
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@customer_router.patch("/{customer_id}", 
    responses={
        200: {"description": "Customer updated successfully"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to update this customer account"},
        404: {"description": "Customer not found"},
        409: {"description": "Customer with this email already exists"},
        422: {"description": "Invalid input data"},
    },
    response_model=Customer,
    description="Update customer account information excluding addresses",
)
async def update_customer(current_user: CurrentUser, customer_id: str, user: UserUpdate):
    validate_role(current_user, "customer", "admin")
    if current_user.role == "customer" and current_user.id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this customer account",
        )
    try:
        updated_customer = await uService.update_customer(UserRepository(), customer_id, user)
        return updated_customer
    except (InvalidCredentialsError, ValueError) as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@customer_router.post("/{customer_id}",
        status_code=status.HTTP_201_CREATED,
        responses={
            201: {"description": "Address added successfully"},
            400: {"description": "User is not active"},
            401: {"description": "User is not authenticated"},
            403: {"description": "User does not have permission to add an address for this customer"},
            404: {"description": "Customer not found"},
            409: {"description": "Address with this label already exists for this customer"},
            422: {"description": "Invalid input data"},
        },
        description="Add a new address for a customer",
    )
async def add_address(current_user: CurrentUser, customer_id: str, address: CustomerAddress):
    validate_role(current_user, "customer", "admin")
    if current_user.role == "customer" and current_user.id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to add an address for this customer",
        )
    try:
        updated_customer = await uService.add_customer_address(UserRepository(), customer_id, address)
        return updated_customer
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@customer_router.patch("/{customer_id}/{address_label}",
        description="Update an existing address for a customer",
        responses={
            200: {"description": "Address updated successfully"},
            400: {"description": "User is not active"},
            401: {"description": "User is not authenticated"},
            403: {"description": "User does not have permission to update this address for this customer"},
            404: {"description": "Customer or address label not found"},
            422: {"description": "Invalid input data"},
        },
        response_model=Customer
    )
async def update_address(current_user: CurrentUser, customer_id: str, address_label: str, new_address: CustomerAddress):
    validate_role(current_user, "customer", "admin")
    if current_user.role == "customer" and current_user.id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this address for this customer",
        )
    try:
        updated_customer = await uService.update_customer_address(UserRepository(), customer_id, address_label, new_address)
        return updated_customer
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@restaurant_owner_router.post(
    "",
    description="Create a new restaurant owner account",
    responses={
        201: {"description": "Restaurant owner created successfully"},
        409: {"description": "Restaurant owner with this email already exists"},
        422: {"description": "Invalid input data"},
    },
    status_code=status.HTTP_201_CREATED,
    response_model=RestaurantOwner
)
async def create_restaurant_owner(user: UserCreate):
    try:
        owner = await uService.create_restaurant_owner(UserRepository(), user)
        return owner
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@restaurant_owner_router.patch("/{owner_id}",
    description="Update an existing restaurant owner account",
    responses={
        200: {"description": "Restaurant owner updated successfully"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to update this restaurant owner account"},
        404: {"description": "Restaurant owner not found, or associated restaurant does not exist"},
        409: {"description": "Restaurant owner with this email already exists"},
        422: {"description": "Invalid input data"},
    },
    response_model=RestaurantOwner
)
async def update_restaurant_owner(current_user: CurrentUser,owner_id: str, user: RestaurantOwnerUpdate):
    validate_role(current_user, "restaurant_owner", "admin")
    if current_user.role == "restaurant_owner" and current_user.id != owner_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this account",
        )
    try:
        updated_owner = await uService.update_restaurant_owner(UserRepository(), RestaurantRepository(), owner_id, user)
        return updated_owner
    except (InvalidCredentialsError, ValueError) as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@driver_router.post("",
        status_code= status.HTTP_201_CREATED,
        responses={
            201: {"description": "Driver created successfully"},
            409: {"description": "Driver with this email already exists"},
            422: {"description": "Invalid input data"}
        },
        response_model=Driver,
        description="Create a new driver account",
)
async def create_driver(user: UserCreate):
    try:
        driver = await uService.create_driver(UserRepository(), user)
        return driver
    except InvalidCredentialsError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))

@driver_router.patch("/{driver_id}",
    description="Update an existing driver account",
    responses={
        200: {"description": "Driver updated successfully"},
        400: {"description": "User is not active"},
        401: {"description": "User is not authenticated"},
        403: {"description": "User does not have permission to update this restaurant owner account"},
        404: {"description": "Driver not found, or associated restaurant does not exist"},
        409: {"description": "Driver with this email already exists"},
        422: {"description": "Invalid input data"},
    },
    response_model=Driver)
async def update_driver(current_user: CurrentUser, driver_id: str, user: UserUpdate):
    validate_role(current_user, "driver", "admin")
    if current_user.role == "driver" and current_user.id != driver_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this driver account",
        )
    try:
        update_driver = await uService.update_driver(UserRepository(), driver_id, user)
        return update_driver
    except (InvalidCredentialsError, ValueError) as e:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(e))
    except ItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except DuplicateItemError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))