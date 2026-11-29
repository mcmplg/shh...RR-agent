"""Модели данных агента: статус чтения, заметка, закладка, книга, хранилище."""

from __future__ import annotations

import dataclasses
import enum

from shh_rr.errors import InvalidStatusError


class ReadingStatus(enum.Enum):
    """Статус чтения книги."""

    WISH = "хочу"
    READING = "читаю"
    DONE = "прочитано"
    DROPPED = "брошено"

    @property
    def label(self) -> str:
        """Полное название статуса для вывода пользователю."""
        return _LABELS[self]

    @classmethod
    def parse(cls, token: str) -> ReadingStatus:
        """Преобразует токен из команды пользователя в статус.

        Токен можно ввести коротко («хочу») или полностью («хочу читать»).
        """
        normalized = token.strip().lower()
        status = _TOKENS.get(normalized)
        if status is None:
            valid = ", ".join(f"«{name}»" for name in _LABELS.values())
            raise InvalidStatusError(f"неизвестный статус «{token}»; допустимые значения: {valid}")
        return status


_LABELS: dict[ReadingStatus, str] = {
    ReadingStatus.WISH: "хочу читать",
    ReadingStatus.READING: "читаю",
    ReadingStatus.DONE: "прочитано",
    ReadingStatus.DROPPED: "брошено",
}

_TOKENS: dict[str, ReadingStatus] = {
    "хочу": ReadingStatus.WISH,
    "хочу читать": ReadingStatus.WISH,
    "читаю": ReadingStatus.READING,
    "прочитано": ReadingStatus.DONE,
    "брошено": ReadingStatus.DROPPED,
}


@dataclasses.dataclass
class Note:
    """Заметка о книге."""

    id: int
    text: str


@dataclasses.dataclass
class Bookmark:
    """Закладка на странице книги."""

    id: int
    page: int


@dataclasses.dataclass
class Book:
    """Книга в списке чтения."""

    id: int
    title: str
    author: str
    status: ReadingStatus = ReadingStatus.WISH
    pages: int | None = None
    notes: list[Note] = dataclasses.field(default_factory=list)
    bookmarks: list[Bookmark] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Library:
    """Состояние хранилища: все книги и следующий свободный номер книги."""

    books: list[Book] = dataclasses.field(default_factory=list)
    next_book_id: int = 1
