"""Диалог с языковой моделью через Chat Completions API (OpenAI-совместимый).

Модуль отделён от консольного интерфейса: LLMClient принимает готовый SDK-клиент
провайдера, отправляет запрос к модели и извлекает текст ответа. Настройки
подключения - адрес API, модель и ключ - задаются переменными окружения
LLM_BASE_URL, LLM_MODEL и LLM_API_KEY, таймаут - константой CHAT_TIMEOUT.
Любая проблема (пустой ответ, таймаут, сетевой сбой, ошибочный HTTP-статус,
отклонённый ключ) сообщается исключением ChatError с понятным текстом.
"""

from __future__ import annotations

import openai

from shh_rr.errors import ChatError

CHAT_TIMEOUT = 60.0
DEFAULT_MODEL = "openai/gpt-oss-120b"


class LLMClient:
    """Клиент Chat Completions API: отправляет сообщения модели и возвращает текст ответа."""

    def __init__(self, client: openai.OpenAI, model: str) -> None:
        """Запоминает SDK-клиент провайдера и идентификатор модели.

        Таймаут, адрес API и ключ задаются в SDK-клиенте при его создании,
        поэтому здесь остаётся только модель.
        """
        self._client = client
        self._model = model

    def ask(self, messages: list[dict[str, str]]) -> str:
        """Отправляет сообщения модели и возвращает текст ответа.

        Сообщения передаются в исходном порядке: системный промпт, сохранённые
        пары user/assistant и текущая реплика пользователя. Ответ без пригодного
        текста, таймаут, сетевой сбой и ошибочный HTTP-статус превращаются
        в ChatError - консольный цикл печатает сообщение и продолжает работу.
        """
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
            )
        except openai.APITimeoutError as error:
            raise ChatError(
                f"модель не ответила за {int(CHAT_TIMEOUT)} секунд; "
                "проверьте подключение и повторите позже"
            ) from error
        except openai.AuthenticationError as error:
            raise ChatError(
                "провайдер модели отклонил ключ API; проверьте переменную LLM_API_KEY"
            ) from error
        except openai.APIStatusError as error:
            raise ChatError(
                f"провайдер модели вернул ошибку HTTP {error.response.status_code}; повторите позже"
            ) from error
        except openai.APIConnectionError as error:
            raise ChatError(f"не удалось связаться с провайдером модели: {error}") from error
        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            raise ChatError("модель не вернула текст ответа; попробуйте ещё раз")
        return content

    def close(self) -> None:
        """Закрывает HTTP-пул SDK-клиента провайдера."""
        self._client.close()
