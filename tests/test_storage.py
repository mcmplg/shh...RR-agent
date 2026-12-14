"""Тесты хранилища: сохранение, повторная загрузка и ожидаемые ошибки."""

from pathlib import Path

import pytest

from shh_rr import storage
from shh_rr.errors import StorageError
from shh_rr.models import Book, Library


def test_first_run_returns_empty_library(tmp_path: Path) -> None:
    """При первом запуске файла данных ещё нет — возвращается пустое хранилище."""
    assert storage.load_state(tmp_path / "library.json") == Library()


def test_state_survives_save_and_reload(tmp_path: Path) -> None:
    """Состояние после сохранения и повторной загрузки полностью совпадает."""
    book = Book(id=1, title="Мастер и Маргарита", author="Михаил Булгаков", pages=480)
    library = Library(books=[book], next_book_id=2)

    path = tmp_path / "library.json"
    storage.save_state(library, path)
    loaded = storage.load_state(path)

    assert loaded.next_book_id == 2
    assert len(loaded.books) == 1
    saved = loaded.books[0]
    assert saved.id == 1
    assert saved.title == "Мастер и Маргарита"
    assert saved.author == "Михаил Булгаков"
    assert saved.pages == 480


def test_save_creates_no_temp_file(tmp_path: Path) -> None:
    """После сохранения временный файл .tmp не остаётся."""
    path = tmp_path / "library.json"
    storage.save_state(Library(), path)
    assert list(tmp_path.iterdir()) == [path]


def test_corrupted_file_moves_to_bak(tmp_path: Path) -> None:
    """Повреждённый файл данных переносится в копию .bak, а не портит запуск."""
    path = tmp_path / "library.json"
    path.write_text("это не json", encoding="utf-8")

    with pytest.raises(StorageError):
        storage.load_state(path)

    backup = Path(f"{path}.bak")
    assert not path.exists()
    assert backup.read_text(encoding="utf-8") == "это не json"


def test_wrong_structure_moves_to_bak(tmp_path: Path) -> None:
    """Корректный JSON с неверной структурой тоже переносится в .bak."""
    path = tmp_path / "library.json"
    path.write_text('{"books": [123]}', encoding="utf-8")

    with pytest.raises(StorageError):
        storage.load_state(path)

    assert not path.exists()
    assert Path(f"{path}.bak").exists()


def test_json_not_object_moves_to_bak(tmp_path: Path) -> None:
    """JSON-документ, не являющийся объектом (например, строка), переносится в .bak."""
    path = tmp_path / "library.json"
    path.write_text('"просто строка"', encoding="utf-8")

    with pytest.raises(StorageError):
        storage.load_state(path)

    assert Path(f"{path}.bak").exists()


def test_save_error_reports_storage_error(tmp_path: Path) -> None:
    """Невозможный путь сохранения даёт StorageError с понятным текстом."""
    blocker = tmp_path / "blocker"
    blocker.write_text("обычный файл, а не каталог", encoding="utf-8")

    with pytest.raises(StorageError):
        storage.save_state(Library(), blocker / "library.json")
