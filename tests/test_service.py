"""Тесты сервиса: результаты операций, ошибки и сохранение состояния."""

from pathlib import Path

import pytest

from shh_rr import storage
from shh_rr.errors import (
    BookNotFoundError,
    DuplicateBookError,
    EmptyTextError,
    InvalidPageError,
    InvalidStatusError,
)
from shh_rr.models import Library, ReadingStatus
from shh_rr.service import LibraryService


def make_service(path: Path) -> LibraryService:
    """Сервис с пустым списком чтения, сохраняющий состояние в файл path."""
    return LibraryService(Library(), path)


def test_add_book_saves_state_for_reload(tmp_path: Path) -> None:
    """Книга добавляется с номером 1 и статусом «хочу читать», состояние сохраняется."""
    service = make_service(tmp_path / "library.json")

    book = service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    assert book.id == 1
    assert book.status is ReadingStatus.WISH
    assert book.pages == 480
    assert service.book_count == 1
    assert service.storage_path == tmp_path / "library.json"

    loaded = storage.load_state(tmp_path / "library.json")
    assert loaded.next_book_id == 2
    assert [item.title for item in loaded.books] == ["Мастер и Маргарита"]


def test_add_book_without_pages(tmp_path: Path) -> None:
    """Объём книги указывать не обязательно."""
    service = make_service(tmp_path / "library.json")

    book = service.add_book("Ночной дозор", "Сергей Лукьяненко", None)

    assert book.pages is None


def test_duplicate_book_is_rejected(tmp_path: Path) -> None:
    """Повторная пара «название — автор» даёт ошибку дубликата."""
    service = make_service(tmp_path / "library.json")
    service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    with pytest.raises(DuplicateBookError):
        service.add_book("мастер и маргарита", "Михаил Булгаков", None)


def test_status_change_survives_reload(tmp_path: Path) -> None:
    """Смена статуса меняет выдачу книг и сохраняется в файле данных."""
    path = tmp_path / "library.json"
    service = make_service(path)
    service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    changed = service.change_status("1", "читаю")

    assert changed.status is ReadingStatus.READING
    assert changed.status.label == "читаю"
    assert [book.id for book in service.books("читаю")] == [1]
    assert [book.id for book in service.books()] == [1]

    loaded = storage.load_state(path)
    assert loaded.books[0].status is ReadingStatus.READING


def test_status_and_book_errors(tmp_path: Path) -> None:
    """Неизвестный статус и отсутствующий или некорректный номер — ошибки."""
    service = make_service(tmp_path / "library.json")
    service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    with pytest.raises(InvalidStatusError):
        service.change_status("1", "не знаю")
    with pytest.raises(BookNotFoundError):
        service.change_status("99", "читаю")
    with pytest.raises(BookNotFoundError):
        service.get_book("abc")


def test_notes_and_bookmarks_are_saved(tmp_path: Path) -> None:
    """Заметка и закладка добавляются и сохраняются; закладка за объёмом — ошибка."""
    service = make_service(tmp_path / "library.json")
    service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    _, note = service.add_note("1", "Обратить внимание на бал Воланда")
    _, mark = service.add_bookmark("1", "40")

    assert note.id == 1
    assert mark.page == 40
    found = service.get_book("1")
    assert [item.text for item in found.notes] == ["Обратить внимание на бал Воланда"]
    assert [item.page for item in found.bookmarks] == [40]

    with pytest.raises(InvalidPageError):
        service.add_bookmark("1", "900")


def test_empty_text_is_rejected(tmp_path: Path) -> None:
    """Пустые название, автор и текст заметки дают ошибку."""
    service = make_service(tmp_path / "library.json")
    service.add_book("Мастер и Маргарита", "Михаил Булгаков", "480")

    with pytest.raises(EmptyTextError):
        service.add_book("   ", "Михаил Булгаков", None)
    with pytest.raises(EmptyTextError):
        service.add_note("1", "   ")


def test_invalid_pages_token_is_rejected(tmp_path: Path) -> None:
    """Объём книги должен быть натуральным числом."""
    service = make_service(tmp_path / "library.json")

    with pytest.raises(InvalidPageError):
        service.add_book("Книга", "Автор", "abc")
    with pytest.raises(InvalidPageError):
        service.add_book("Книга", "Автор", "0")
    with pytest.raises(BookNotFoundError):
        service.get_book("1")  # список чтения пуст — номера книг нет
