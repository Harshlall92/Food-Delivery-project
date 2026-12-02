import asyncio

import pytest

from app.repositories.restaurant_repository import RestaurantRepository
from app.repositories.user_repository import UserRepository
from app.repositories.cart_repository import CartRepository
from app.repositories.menu_item_repository import MenuItemRepository
from tests.util.helpers import *

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.fixture
def restaurant_repository(tmp_path) -> RestaurantRepository:
    return create_restaurant_repository(create_restaurant_file(tmp_path))

@pytest.fixture
def user_repository(tmp_path) -> UserRepository:
    return create_user_repository(create_user_file(tmp_path))

@pytest.fixture
def cart_repository(tmp_path) -> CartRepository:
    return create_cart_repository(create_cart_file(tmp_path))


@pytest.fixture
def mocked_user_repository(tmp_path, monkeypatch):
    user_file = create_user_file(tmp_path)

    monkeypatch.setattr("app.repositories.user_repository.FILE_PATH", str(user_file))

@pytest.fixture
def mocked_restaurant_repository(tmp_path, monkeypatch):
    restaurant_file = create_restaurant_file(tmp_path)

    monkeypatch.setattr("app.repositories.restaurant_repository.FILE_PATH", str(restaurant_file))

@pytest.fixture
def mocked_cart_repository(tmp_path, monkeypatch):
    cart_file = create_cart_file(tmp_path)

    monkeypatch.setattr("app.repositories.cart_repository.FILE_PATH", str(cart_file))

@pytest.fixture
def menu_item_repository(tmp_path) -> MenuItemRepository:
    return create_menu_item_repository(create_menu_item_file(tmp_path))

@pytest.fixture
def mocked_menu_item_repository(tmp_path, monkeypatch):
    menu_item_file = create_menu_item_file(tmp_path)

    monkeypatch.setattr("app.repositories.menu_item_repository.FILE_PATH", str(menu_item_file))

@pytest.fixture
def order_repository(tmp_path) -> OrderRepository:
    return create_order_repository(create_order_file(tmp_path))

@pytest.fixture
def order_item_repository(tmp_path) -> OrderItemRepository:
    return create_order_item_repository(create_order_item_file(tmp_path))

@pytest.fixture
def mocked_order_repository(tmp_path, monkeypatch):
    order_file = create_order_file(tmp_path)

    monkeypatch.setattr("app.repositories.order_repository.FILE_PATH", str(order_file))

@pytest.fixture
def mocked_order_item_repository(tmp_path, monkeypatch):
    order_item_file = create_order_item_file(tmp_path)

    monkeypatch.setattr("app.repositories.order_item_repository.FILE_PATH", str(order_item_file))

@pytest.fixture
def choose_repositories(mocked_user_repository, mocked_restaurant_repository, mocked_cart_repository,
        mocked_menu_item_repository, mocked_order_repository, mocked_order_item_repository):
    """
    This fixture allows tests to choose which repositories to use. 
    It returns a function that takes a list of repository names and returns the corresponding mocked repositories. 
    If "all" is passed, it returns all mocked repositories.

    This function should be used in tests where multiple repositories are needed,
    and it allows for flexibility in choosing which repositories to use for a particular test.
    
    Note: When using this fixture, the test must call the returned function with the desired repository names to get the mocked repositories.
    Just calling the fixture itself will not provide the repositories; it returns a function that must be called with the desired repository names.
    """

    def _repositories(*name: str):
        repo_map = {
            "user": mocked_user_repository,
            "restaurant": mocked_restaurant_repository,
            "cart": mocked_cart_repository,
            "menu_item": mocked_menu_item_repository,
            "order": mocked_order_repository,
            "order_item": mocked_order_item_repository,
        }
        if any(n == "all" for n in name):
            return tuple(repo_map.values())
        return (repo_map[n] for n in name)

    return _repositories 
