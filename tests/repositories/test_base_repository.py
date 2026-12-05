import json
import pytest
from app.repositories.base_repository import BaseRepository
from tests.schemas import TestModel

@pytest.fixture
def anyio_backend():
    return "asyncio"

"""
Reading From File Tests
"""

@pytest.mark.anyio
async def test_repository_can_read_file(tmp_path):
    file_path = tmp_path / "test.json"
    data = [{"id": "1", "name": "Test"}]
    file_path.write_text(json.dumps(data), encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    content = await repository._read_file()

    assert content == data

@pytest.mark.anyio
async def test_repository_handles_file_not_found_on_read(tmp_path):
    file_path = tmp_path / "non_existent.json"

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    assert not file_path.exists()

    content = await repository._read_file()

    assert content == []
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "[]"

@pytest.mark.anyio
async def test_repository_handles_invalid_json_on_read(tmp_path):
    file_path = tmp_path / "invalid.json"
    file_path.write_text("not valid json", encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    content = await repository._read_file()

    assert content == []
    assert file_path.exists()
    assert file_path.read_text(encoding="utf-8") == "[]"

"""
Writing To File Tests
"""

@pytest.mark.anyio
async def test_repository_can_write_to_file(tmp_path):
    file_path = tmp_path / "test_write.json"
    data = [{"id": "1", "name": "Test"}]

    file_path.write_text("", encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    assert file_path.exists() == True

    await repository._write_file(data)

    content = json.loads(file_path.read_text(encoding="utf-8"))

    assert content == data

    """
    Database Operations Tests
    """
@pytest.mark.anyio
async def test_write_leaves_no_temp_file(tmp_path):
    file_path = tmp_path / "test_write.json"
    file_path.write_text("[]", encoding="utf-8")
    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    await repository._write_file([{"id": "1", "name": "Test"}])

    assert list(tmp_path.iterdir()) == [file_path]

@pytest.mark.anyio
async def test_failed_write_keeps_previous_contents(tmp_path, monkeypatch):
    file_path = tmp_path / "test_write.json"
    old_data = [{"id": "1", "name": "Old"}]
    file_path.write_text(json.dumps(old_data), encoding="utf-8")
    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    def crash(*args):
        raise OSError("disk full")
    monkeypatch.setattr("app.repositories.base_repository.os.replace", crash)

    with pytest.raises(OSError):
        await repository._write_file([{"id": "2", "name": "New"}])

    assert json.loads(file_path.read_text(encoding="utf-8")) == old_data

@pytest.mark.anyio
async def test_invalid_json_is_backed_up_before_reset(tmp_path):
    file_path = tmp_path / "invalid.json"
    file_path.write_text("not valid json", encoding="utf-8")
    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    await repository._read_file()

    assert (tmp_path / "invalid.json.corrupt").read_text(encoding="utf-8") == "not valid json"


@pytest.mark.anyio
async def test_repository_can_get_all_items(tmp_path):
    file_path = tmp_path / "test.json"
    data = [{"id": "1", "name": "Test"}]
    file_path.write_text(json.dumps(data), encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    items = await repository.get_all()

    assert items == [TestModel(**data[0])]

@pytest.mark.anyio
async def test_repository_returns_empty_list_if_file_is_empty(tmp_path):
    file_path = tmp_path / "empty.json"
    file_path.write_text("", encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    items = await repository.get_all()

    assert items == []

@pytest.mark.anyio
async def test_repository_can_add_item_to_database(tmp_path):
    file_path = tmp_path / "test.json"
    data = [{"id": "1", "name": "Test"}]
    file_path.write_text(json.dumps(data), encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    new_item = TestModel(id="2", name="Another Item")
    await repository.add_record(new_item)

    content = json.loads(file_path.read_text(encoding="utf-8"))

    assert len(content) == 2

@pytest.mark.anyio
async def test_repository_can_add_item_to_non_existent_database(tmp_path):
    file_path = tmp_path / "test.json"

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    new_item = TestModel(id="1", name="New Item")
    await repository.add_record(new_item)

    content = json.loads(file_path.read_text(encoding="utf-8"))

    assert len(content) == 1

@pytest.mark.anyio
async def test_repository_can_get_item_by_id(tmp_path):
    file_path = tmp_path / "test.json"
    data = [{"id": "1", "name": "Test"}, {"id": "2", "name": "Another Test"}]
    file_path.write_text(json.dumps(data), encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    item = await repository.get_by_id("2")

    assert item == TestModel(**data[1])

@pytest.mark.anyio
async def test_repository_returns_none_if_item_not_found(tmp_path):
    file_path = tmp_path / "test.json"
    data = [{"id": "1", "name": "Test"}]
    file_path.write_text(json.dumps(data), encoding="utf-8")

    repository = BaseRepository(file_path=str(file_path), model=TestModel)

    item = await repository.get_by_id("2")

    assert item is None

