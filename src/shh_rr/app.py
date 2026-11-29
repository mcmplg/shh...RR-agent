"""Точка входа приложения: подготовка хранилища и запуск цикла команд."""

from __future__ import annotations

from pathlib import Path

from shh_rr import storage
from shh_rr.cli import run_loop
from shh_rr.errors import StorageError
from shh_rr.models import Library
from shh_rr.service import LibraryService

DATA_PATH = Path("data") / "library.json"


def main() -> None:
    """Собирает приложение: загружает состояние и запускает цикл команд.

    При первом запуске файла данных ещё нет — создаётся пустое хранилище.
    Если файл повреждён, ошибка объясняется пользователю, и хранилище
    начинается с пустого списка.
    """
    try:
        library = storage.load_state(DATA_PATH)
    except StorageError as error:
        print(f"Внимание: {error}.")
        print("Начинаю с пустого списка чтения.")
        library = Library()
    service = LibraryService(library, DATA_PATH)
    run_loop(service)
