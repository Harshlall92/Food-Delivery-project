from app.repositories.restaurant_repository import RestaurantRepository
from app.services.exceptions import InvalidCredentialsError, ItemNotFoundError, DuplicateItemError
from app.repositories.user_repository import UserRepository
from app.schemas.user import Customer, CustomerAddress, RestaurantOwner, RestaurantOwnerUpdate, Driver, UserCreate, UserUpdate

async def create_customer(repository: UserRepository, data: UserCreate) -> Customer:
    if await repository.contains_email(data.email):
        raise DuplicateItemError(f"User with email {data.email} already exists.")
    customer = Customer(**data.model_dump())
    await repository.add_record(customer)
    return customer

async def update_customer(repository: UserRepository, customer_id: str, data: UserUpdate) -> Customer:
    customer = await repository.get_by_id(customer_id)
    if customer is None:
        raise ItemNotFoundError(f"User with id {customer_id} not found.")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    updated = Customer(**{**customer.model_dump(), **changes})

    if await repository.contains_email(updated.email) and updated.email != customer.email:
        raise DuplicateItemError(f"User with email {updated.email} already exists.")

    await repository.update_record(customer_id, updated)

    return updated

async def add_customer_address(repository: UserRepository, customer_id: str, address: CustomerAddress) -> Customer:
    customer = await repository.get_by_id(customer_id)
    if customer is None:
        raise ItemNotFoundError(f"User with id {customer_id} not found.")

    if customer.role != "customer":
        raise InvalidCredentialsError(f"User with id {customer_id} is not a customer.")

    for addr in customer.addresses:
        if addr.label == address.label:
            raise DuplicateItemError(f"Address with label {address.label} already exists for this customer.")

    customer.addresses.append(address)

    updated_customer = Customer(**customer.model_dump())

    await repository.update_record(customer_id, updated_customer)

    return updated_customer

async def update_customer_address(repository: UserRepository, customer_id: str, address_label: str, new_address: CustomerAddress) -> Customer:
    customer = await repository.get_by_id(customer_id)
    if customer is None:
        raise ItemNotFoundError(f"User with id {customer_id} not found.")

    if customer.role != "customer":
        raise InvalidCredentialsError(f"User with id {customer_id} is not a customer.")

    address_found = False
    for i, addr in enumerate(customer.addresses):
        if addr.label == address_label:
            customer.addresses[i] = new_address
            address_found = True
            break

    if not address_found:
        raise ItemNotFoundError(f"Address with label {address_label} not found for this customer.")

    updated_customer = Customer(**customer.model_dump())

    await repository.update_record(customer_id, updated_customer)

    return updated_customer

async def create_restaurant_owner(repository: UserRepository, data: UserCreate) -> RestaurantOwner:
    if await repository.contains_email(data.email):
        raise DuplicateItemError(f"User with email {data.email} already exists.")
    owner = RestaurantOwner(**data.model_dump())
    await repository.add_record(owner)
    return owner

async def update_restaurant_owner(user_repository: UserRepository, restaurant_repository: RestaurantRepository, owner_id: str, data: RestaurantOwnerUpdate) -> RestaurantOwner:
    owner = await user_repository.get_by_id(owner_id)
    if owner is None:
        raise ItemNotFoundError(f"User with id {owner_id} not found.")

    if data.restaurant_id is not None:
        if await restaurant_repository.get_by_id(data.restaurant_id) is None:
            raise ItemNotFoundError(f"Restaurant with id {data.restaurant_id} not found.")

    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    updated = RestaurantOwner(**{**owner.model_dump(), **changes})

    if await user_repository.contains_email(updated.email) and updated.email != owner.email:
        raise DuplicateItemError(f"User with email {updated.email} already exists.")

    await user_repository.update_record(owner_id, updated)

    return updated

async def create_driver(repository: UserRepository, data: UserCreate) -> Driver:
    if await repository.contains_email(data.email):
        raise DuplicateItemError(f"User with email {data.email} already exists.")
    driver = Driver(**data.model_dump())
    await repository.add_record(driver)
    return driver

async def update_driver(repository: UserRepository, driver_id: str, data=UserUpdate) -> Driver:
    driver = await repository.get_by_id(driver_id)
    if driver is None:
        raise ItemNotFoundError(f"User with id {driver_id} not found.")
    changes = data.model_dump(exclude_unset=True, exclude_none=True)
    updated = Driver(**{**driver.model_dump(), **changes})

    if await repository.contains_email(updated.email) and updated.email != driver.email:
        raise DuplicateItemError(f"User with email {updated.email} already exists.")

    await repository.update_record(driver_id, updated)
    return updated