"""Точка входа приложения: подготовка хранилища и запуск цикла команд."""

from __future__ import annotations

import os
from pathlib import Path

import httpx

from shh_rr import storage
from shh_rr.books_api import TIMEOUT, init_api
from shh_rr.cli import run_loop
from shh_rr.errors import StorageError
from shh_rr.models import Library
from shh_rr.service import LibraryService

DEFAULT_DATA_PATH = Path("data") / "library.json"
DATA_PATH_ENV = "SHH_RR_DATA"


def data_path() -> Path:
    """Возвращает путь файла данных.

    Если задана переменная окружения SHH_RR_DATA, используется её значение,
    иначе состояние хранится в data/library.json относительно места запуска.
    """
    custom = os.environ.get(DATA_PATH_ENV, "").strip()
    if custom:
        return Path(custom)
    return DEFAULT_DATA_PATH


def main() -> None:
    """Собирает приложение: создаёт HTTP-клиент, загружает состояние и запускает цикл.

    HTTP-клиент создаётся один раз на время работы программы и закрывается
    при выходе. При первом запуске файла данных ещё нет — создаётся пустое
    хранилище. Если файл повреждён, ошибка объясняется пользователю,
    и хранилище начинается с пустого списка.
    """
    with httpx.Client(base_url="https://openlibrary.org", timeout=TIMEOUT) as client:
        init_api(client)
        path = data_path()
        try:
            library = storage.load_state(path)
        except StorageError as error:
            print(f"Внимание: {error}.")
            print("Начинаю с пустого списка чтения.")
            library = Library()
        service = LibraryService(library, path)
        run_loop(service)
