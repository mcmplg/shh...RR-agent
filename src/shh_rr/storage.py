"""Хранение состояния: загрузка и сохранение списка книг в JSON-файле."""

from __future__ import annotations

import json
import os
from contextlib import suppress
from pathlib import Path

from shh_rr.errors import InvalidStatusError, StorageError
from shh_rr.models import Book, Bookmark, Library, Note, ReadingStatus

_ENCODING = "utf-8"


def load_state(path: Path) -> Library:
    """Загружает состояние из JSON-файла.

    Если файла ещё нет (первый запуск), возвращается пустое хранилище.
    Если файл повреждён, он переносится в копию `<имя>.bak`, а хранилище
    создаётся заново — ошибка объясняется пользователю.
    """
    if not path.exists():
        return Library()
    try:
        raw = path.read_text(encoding=_ENCODING)
    except OSError as read_error:
        raise StorageError(f"не удалось открыть файл данных «{path}»: {read_error}") from read_error
    try:
        return _to_library(json.loads(raw))
    except json.JSONDecodeError as json_error:
        raise _quarantine(
            path, f"файл данных «{path}» — некорректный JSON: {json_error}"
        ) from json_error
    except (KeyError, TypeError, ValueError, InvalidStatusError) as data_error:
        raise _quarantine(
            path, f"файл данных «{path}» имеет неверную структуру: {data_error}"
        ) from data_error


def save_state(library: Library, path: Path) -> None:
    """Сохраняет состояние в JSON-файл, при необходимости создавая каталог.

    Запись выполняется атомарно: состояние сначала целиком пишется во
    временный файл `library.json.tmp`, затем готовый файл переименовывается
    в `library.json`. Если процесс прервётся во время записи, прежнее
    сохранённое состояние не пострадает.
    """
    payload = {
        "next_book_id": library.next_book_id,
        "books": [_from_book(book) for book in library.books],
    }
    tmp_path = Path(f"{path}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        tmp_path.write_text(text + "\n", encoding=_ENCODING)
        os.replace(tmp_path, path)
    except OSError as write_error:
        with suppress(OSError):
            tmp_path.unlink(missing_ok=True)
        raise StorageError(
            f"не удалось сохранить файл данных «{path}»: {write_error}"
        ) from write_error


def _quarantine(path: Path, reason: str) -> StorageError:
    """Переносит повреждённый файл данных в копию `.bak` и возвращает ошибку."""
    backup = Path(f"{path}.bak")
    try:
        path.replace(backup)
    except OSError:
        return StorageError(f"{reason}; сохранить копию не удалось")
    return StorageError(f"{reason}; повреждённый файл перенесён в «{backup}»")


def _to_library(data: object) -> Library:
    """Собирает хранилище из словаря, прочитанного из JSON."""
    if not isinstance(data, dict):
        raise TypeError("ожидался JSON-объект с полем «books»")
    books = [_to_book(item) for item in data.get("books", [])]
    next_book_id = max(
        int(data.get("next_book_id", 1)), max((book.id for book in books), default=0) + 1
    )
    return Library(books=books, next_book_id=next_book_id)


def _to_book(item: object) -> Book:
    """Собирает книгу из JSON-объекта, проверяя обязательные поля."""
    if not isinstance(item, dict):
        raise TypeError("книга должна быть JSON-объектом")
    pages_raw = item.get("pages")
    return Book(
        id=int(item["id"]),
        title=str(item["title"]),
        author=str(item["author"]),
        status=ReadingStatus.parse(str(item["status"])),
        pages=int(pages_raw) if pages_raw is not None else None,
        notes=[Note(id=int(note["id"]), text=str(note["text"])) for note in item.get("notes", [])],
        bookmarks=[
            Bookmark(id=int(mark["id"]), page=int(mark["page"]))
            for mark in item.get("bookmarks", [])
        ],
    )


def _from_book(book: Book) -> dict[str, object]:
    """Преобразует книгу в словарь для записи в JSON."""
    return {
        "id": book.id,
        "title": book.title,
        "author": book.author,
        "status": book.status.value,
        "pages": book.pages,
        "notes": [{"id": note.id, "text": note.text} for note in book.notes],
        "bookmarks": [{"id": mark.id, "page": mark.page} for mark in book.bookmarks],
    }
