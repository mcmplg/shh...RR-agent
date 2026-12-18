"""Тесты сессии чата: состав запросов, история и очистка контекста без обращения к API."""

from unittest.mock import Mock

import pytest

from shh_rr.chat import SYSTEM_PROMPT, ChatSession
from shh_rr.errors import ChatError


def make_session(answer: str = "Ответ модели") -> tuple[ChatSession, Mock]:
    """Сессия чата с моком клиента модели; мок возвращается для проверок вызовов."""
    llm = Mock()
    llm.ask.return_value = answer
    return ChatSession(llm=llm), llm


def test_chat_starts_with_system_prompt_only() -> None:
    """История начинается с одного системного промпта с ролью system."""
    chat, _ = make_session()

    assert chat.messages == [{"role": "system", "content": SYSTEM_PROMPT}]


def test_chat_updates_history_after_successful_exchange() -> None:
    """После успешного обмена история содержит пару user/assistant."""
    chat, _ = make_session()

    reply = chat.send("Привет")

    assert reply == "Ответ модели"
    assert chat.messages == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Привет"},
        {"role": "assistant", "content": "Ответ модели"},
    ]


def test_chat_second_request_contains_system_prompt_and_history() -> None:
    """Второй запрос: системный промпт, первая пара user/assistant и новая реплика."""
    chat, llm = make_session()
    chat.send("Меня зовут Ваня")

    chat.send("Как меня зовут?")

    second_request = llm.ask.call_args_list[1].args[0]
    assert second_request == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Меня зовут Ваня"},
        {"role": "assistant", "content": "Ответ модели"},
        {"role": "user", "content": "Как меня зовут?"},
    ]


def test_chat_keeps_history_on_api_failure() -> None:
    """При сбое API история не меняется: обмен добавляется только после ответа."""
    chat, llm = make_session()
    chat.send("Привет")
    llm.ask.side_effect = ChatError("модель не ответила")

    with pytest.raises(ChatError):
        chat.send("Как меня зовут?")

    assert chat.messages == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Привет"},
        {"role": "assistant", "content": "Ответ модели"},
    ]


def test_chat_clear_keeps_only_system_prompt() -> None:
    """Очистка контекста оставляет один системный промпт и не обращается к модели."""
    chat, llm = make_session()
    chat.send("Привет")

    chat.clear()

    assert llm.ask.call_count == 1
    assert chat.messages == [{"role": "system", "content": SYSTEM_PROMPT}]


def test_chat_close_closes_llm_client() -> None:
    """Закрытие сессии закрывает клиент модели."""
    chat, llm = make_session()

    chat.close()

    llm.close.assert_called_once_with()
