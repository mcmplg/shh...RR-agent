"""Поиск книг во внешнем каталоге OpenLibrary: HTTPS GET, таймаут, разбор ответа.

Сетевой вызов отделён от консольного интерфейса: HTTP-клиент создаётся один
раз в точке входа (app.py) и передаётся модулю через init_api(). Команда
«найти» лишь печатает готовые подсказки. Ошибки сети, таймаут, HTTP-статус
и разбор ответа сообщаются исключением NetworkError с понятным текстом.
"""

from __future__ import annotations

import dataclasses
import json

import httpx

from shh_rr.errors import NetworkError

TIMEOUT = 10.0
_LIMIT = 3
_FIELDS = "title,author_name,first_publish_year"
_HEADERS = {"User-Agent": "shh-rr/0.2"}

_client: httpx.Client | None = None


@dataclasses.dataclass
class BookSuggestion:
    """Подсказка из внешнего каталога: название, автор и год первой публикации."""

    title: str
    author: str
    year: int | None


def init_api(client: httpx.Client | None = None) -> None:
    """Запоминает HTTP-клиент, созданный в точке входа приложения."""
    global _client
    _client = client


def search_books(query: str) -> list[BookSuggestion]:
    """Ищет книги по названию и возвращает не более трёх подсказок.

    Запрос выполняется методом GET по HTTPS на openlibrary.org с таймаутом;
    проверка TLS-сертификата включена в httpx по умолчанию. Сначала
    проверяется HTTP-статус ответа, затем разбирается JSON.
    """
    if _client is None:
        raise NetworkError("HTTP-клиент не создан; команда «найти» недоступна")
    try:
        response = _client.get(
            "/search.json",
            params={"q": query, "fields": _FIELDS, "limit": _LIMIT},
            headers=_HEADERS,
        )
        response.raise_for_status()
        docs = response.json().get("docs", [])
        return [_to_suggestion(doc) for doc in docs[:_LIMIT]]
    except httpx.TimeoutException as error:
        raise NetworkError(
            f"сервис поиска не ответил за {int(TIMEOUT)} секунд; "
            "проверьте подключение и повторите позже"
        ) from error
    except httpx.HTTPStatusError as error:
        raise NetworkError(
            f"сервис поиска вернул ошибку HTTP {error.response.status_code}; повторите позже"
        ) from error
    except httpx.HTTPError as error:
        raise NetworkError(f"не удалось связаться с сервисом поиска: {error}") from error
    except (json.JSONDecodeError, AttributeError, TypeError) as error:
        raise NetworkError(f"ответ сервиса невозможно разобрать: {error}") from error


def _to_suggestion(doc: dict) -> BookSuggestion:
    """Извлекает из записи поиска название, первого автора и год публикации.

    Поля могут отсутствовать в ответе — вместо них используются заглушки.
    """
    authors = doc.get("author_name") or ["автор не указан"]
    return BookSuggestion(
        title=doc.get("title") or "название не указано",
        author=authors[0],
        year=doc.get("first_publish_year"),
    )
