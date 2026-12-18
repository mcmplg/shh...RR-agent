"""Точка входа приложения: подготовка хранилища, чата с моделью и запуск цикла команд."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from openai import OpenAI

from shh_rr import storage
from shh_rr.books_api import TIMEOUT, init_api
from shh_rr.chat import ChatSession
from shh_rr.cli import run_loop
from shh_rr.errors import StorageError
from shh_rr.llm_api import CHAT_TIMEOUT, DEFAULT_MODEL, LLMClient
from shh_rr.models import Library
from shh_rr.service import LibraryService

DEFAULT_DATA_PATH = Path("data") / "library.json"
DATA_PATH_ENV = "SHH_RR_DATA"
API_KEY_ENV = "LLM_API_KEY"
BASE_URL_ENV = "LLM_BASE_URL"
MODEL_ENV = "LLM_MODEL"


def data_path() -> Path:
    """Возвращает путь файла данных.

    Если задана переменная окружения SHH_RR_DATA, используется её значение,
    иначе состояние хранится в data/library.json относительно места запуска.
    """
    custom = os.environ.get(DATA_PATH_ENV, "").strip()
    if custom:
        return Path(custom)
    return DEFAULT_DATA_PATH


def build_chat() -> ChatSession | None:
    """Собирает сессию чата с языковой моделью из настроек окружения.

    Читает LLM_API_KEY, LLM_BASE_URL и LLM_MODEL (файл .env загружается
    в main). Если ключ или адрес не заданы, возвращает None: основные
    команды агента работают, а при вызове «chat» пользователь увидит
    подсказку о настройке.
    """
    api_key = os.environ.get(API_KEY_ENV, "").strip()
    base_url = os.environ.get(BASE_URL_ENV, "").strip()
    model = os.environ.get(MODEL_ENV, "").strip() or DEFAULT_MODEL
    if not api_key or not base_url:
        return None
    openai_client = OpenAI(api_key=api_key, base_url=base_url, timeout=CHAT_TIMEOUT)
    return ChatSession(LLMClient(client=openai_client, model=model))


def main() -> None:
    """Собирает приложение: загружает состояние, готовит чат и запускает цикл.

    HTTP-клиенты (каталог OpenLibrary и провайдер модели) создаются один раз
    на время работы программы и закрываются при выходе. При первом запуске
    файла данных ещё нет - создаётся пустое хранилище. Если файл повреждён,
    ошибка объясняется пользователю, и хранилище начинается с пустого списка.
    """
    load_dotenv()
    chat = build_chat()
    try:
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
            run_loop(service, chat)
    finally:
        if chat is not None:
            chat.close()
