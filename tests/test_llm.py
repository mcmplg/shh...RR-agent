"""Тесты клиента Chat Completions API: SDK-клиент подменяется моками, сети нет."""

from unittest.mock import Mock

import httpx
import openai
import pytest

from shh_rr.errors import ChatError
from shh_rr.llm_api import LLMClient

API_REQUEST = httpx.Request("POST", "https://api.example.com/v1/chat/completions")


def answered_client(content: str | None, choices: int = 1) -> Mock:
    """Мок SDK-клиента: create() возвращает ответ с указанным текстом."""
    client = Mock()
    response = Mock()
    message = Mock()
    message.content = content
    response.choices = [Mock(message=message)] if choices else []
    client.chat.completions.create.return_value = response
    return client


def test_llm_sends_model_and_messages_and_returns_text() -> None:
    """Запрос уходит в SDK с моделью и сообщениями; из ответа извлекается текст."""
    client = answered_client("Ответ от LLM")
    llm = LLMClient(client=client, model="test-model")
    messages = [
        {"role": "system", "content": "Системный промпт"},
        {"role": "user", "content": "Привет"},
    ]

    assert llm.ask(messages) == "Ответ от LLM"
    client.chat.completions.create.assert_called_once_with(model="test-model", messages=messages)


@pytest.mark.parametrize(
    "content, choices",
    [
        (None, 1),
        ("   ", 1),
        ("Текст", 0),
    ],
)
def test_llm_without_suitable_text_raises(content: str | None, choices: int) -> None:
    """Ответ без пригодного текста (нет choices, None, пробелы) даёт ChatError."""
    client = answered_client(content, choices)
    llm = LLMClient(client=client, model="test-model")

    with pytest.raises(ChatError, match="не вернула текст ответа"):
        llm.ask([{"role": "user", "content": "Привет"}])


def test_llm_timeout_becomes_chat_error() -> None:
    """Таймаут провайдера превращается в ChatError с понятным сообщением."""
    client = Mock()
    client.chat.completions.create.side_effect = openai.APITimeoutError(request=API_REQUEST)
    llm = LLMClient(client=client, model="test-model")

    with pytest.raises(ChatError, match="не ответила за 60 секунд"):
        llm.ask([{"role": "user", "content": "Привет"}])


def test_llm_auth_error_becomes_chat_error() -> None:
    """Отклонённый ключ API превращается в ChatError с подсказкой про LLM_API_KEY."""
    client = Mock()
    client.chat.completions.create.side_effect = openai.AuthenticationError(
        "Invalid API Key",
        response=httpx.Response(401, request=API_REQUEST),
        body=None,
    )
    llm = LLMClient(client=client, model="test-model")

    with pytest.raises(ChatError, match="LLM_API_KEY"):
        llm.ask([{"role": "user", "content": "Привет"}])


def test_llm_status_error_becomes_chat_error() -> None:
    """Ошибочный HTTP-статус превращается в ChatError с кодом статуса."""
    client = Mock()
    client.chat.completions.create.side_effect = openai.APIStatusError(
        "boom",
        response=httpx.Response(500, request=API_REQUEST),
        body=None,
    )
    llm = LLMClient(client=client, model="test-model")

    with pytest.raises(ChatError, match="HTTP 500"):
        llm.ask([{"role": "user", "content": "Привет"}])


def test_llm_connection_error_becomes_chat_error() -> None:
    """Сетевой сбой превращается в ChatError с сообщением о недоступности."""
    client = Mock()
    client.chat.completions.create.side_effect = openai.APIConnectionError(
        message="нет сети", request=API_REQUEST
    )
    llm = LLMClient(client=client, model="test-model")

    with pytest.raises(ChatError, match="не удалось связаться"):
        llm.ask([{"role": "user", "content": "Привет"}])


def test_llm_close_closes_sdk_client() -> None:
    """close() закрывает SDK-клиент провайдера."""
    client = answered_client("Ответ от LLM")
    llm = LLMClient(client=client, model="test-model")

    llm.close()

    client.close.assert_called_once_with()
