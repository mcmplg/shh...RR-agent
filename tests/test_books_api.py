"""Тесты поиска книг: сетевой транспорт подменяется через httpx.MockTransport."""

from collections.abc import Callable

import httpx
import pytest

from shh_rr.books_api import BookSuggestion, init_api, search_books
from shh_rr.errors import NetworkError


def make_client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    """Клиент с подменённым транспортом: реальные сетевые запросы не выполняются."""
    return httpx.Client(
        base_url="https://openlibrary.org",
        transport=httpx.MockTransport(handler),
    )


def test_search_books_sends_get_and_returns_suggestions() -> None:
    """Запрос GET идёт на нужный адрес с нужными параметрами; ответ собирается в подсказки."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "docs": [
                    {
                        "title": "Мастер и Маргарита",
                        "author_name": ["Михаил Булгаков"],
                        "first_publish_year": 1966,
                    }
                ]
            },
        )

    init_api(make_client(handler))
    result = search_books("Мастер и Маргарита")

    assert result == [
        BookSuggestion(title="Мастер и Маргарита", author="Михаил Булгаков", year=1966)
    ]
    request = requests[0]
    assert request.method == "GET"
    assert request.url.host == "openlibrary.org"
    assert request.url.path == "/search.json"
    assert request.url.params["q"] == "Мастер и Маргарита"
    assert request.url.params["fields"] == "title,author_name,first_publish_year"
    assert request.url.params["limit"] == "3"


def test_search_books_limits_results_and_fills_defaults() -> None:
    """Возвращается не более трёх подсказок; отсутствующие поля заменяются заглушками."""
    docs = [
        {"title": "Книга без автора"},
        {"title": "Ночной дозор", "author_name": ["Сергей Лукьяненко"]},
        {"title": "Война и мир", "author_name": ["Лев Толстой"], "first_publish_year": 1869},
        {"title": "Четвёртая книга", "author_name": ["Кто-то"]},
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"docs": docs})

    init_api(make_client(handler))
    result = search_books("книга")

    assert len(result) == 3
    assert result[0] == BookSuggestion(
        title="Книга без автора", author="автор не указан", year=None
    )
    assert result[1] == BookSuggestion(title="Ночной дозор", author="Сергей Лукьяненко", year=None)
    assert result[2] == BookSuggestion(title="Война и мир", author="Лев Толстой", year=1869)


def test_search_books_without_results() -> None:
    """Пустой список docs даёт пустой результат без ошибок."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"docs": []})

    init_api(make_client(handler))
    assert search_books("несуществующая книга") == []


def test_search_books_timeout() -> None:
    """Таймаут превращается в NetworkError с понятным сообщением."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Сервис не ответил вовремя", request=request)

    init_api(make_client(handler))
    with pytest.raises(NetworkError, match="не ответил за 10 секунд"):
        search_books("Мастер и Маргарита")


def test_search_books_bad_status() -> None:
    """Ошибка HTTP-статуса превращается в NetworkError с кодом статуса."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    init_api(make_client(handler))
    with pytest.raises(NetworkError, match="HTTP 500"):
        search_books("Мастер и Маргарита")


def test_search_books_connection_error() -> None:
    """Сетевой сбой без таймаута тоже превращается в NetworkError."""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("сервер недоступен", request=request)

    init_api(make_client(handler))
    with pytest.raises(NetworkError, match="не удалось связаться"):
        search_books("Мастер и Маргарита")


def test_search_books_bad_json() -> None:
    """Ответ, который невозможно разобрать как JSON, даёт NetworkError."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text="это не json")

    init_api(make_client(handler))
    with pytest.raises(NetworkError, match="невозможно разобрать"):
        search_books("Мастер и Маргарита")


def test_search_books_without_docs_field() -> None:
    """Успешный статус без поля docs: поиск возвращает пустой список, а не падает."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"numFound": 0})

    init_api(make_client(handler))
    assert search_books("Мастер и Маргарита") == []


def test_search_books_without_client() -> None:
    """Без HTTP-клиента поиск сообщает об ошибке, а не завершает работу."""
    init_api(None)
    with pytest.raises(NetworkError, match="не создан"):
        search_books("Мастер и Маргарита")
