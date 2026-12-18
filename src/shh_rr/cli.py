"""Консольный интерфейс агента: цикл команд, разбор ввода и вывод результатов.

Модуль отвечает только за общение с пользователем. Операции над данными
выполняются в `service.py`, хранение — в `storage.py`.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable

from shh_rr.books_api import search_books
from shh_rr.chat import ChatSession
from shh_rr.errors import AppError, ChatError
from shh_rr.models import Book, ReadingStatus
from shh_rr.service import LibraryService

PROMPT = "> "

_BOOK_FORMS = ("книга", "книги", "книг")
_NOTE_FORMS = ("заметка", "заметки", "заметок")

_HELP = """Доступные команды:
  добавить "Название" "Автор" [страниц] - добавить книгу в список чтения
  книги [статус]                        - показать книги и статусы (можно фильтровать)
  книга <номер>                         - подробности о книге: заметки и закладки
  статус <номер> <новый статус>         - изменить статус чтения книги
  заметка <номер> <текст>               - добавить заметку к книге (текст до конца строки)
  закладка <номер> <страница>           - добавить закладку на страницу
  найти <название>                      - найти книги в каталоге OpenLibrary (до 3 подсказок)
  chat                                  - диалог с языковой моделью (/clear, /exit)
  справка                               - показать эту справку
  выход                                 - завершить работу (также Ctrl+C или Ctrl+D)

Статусы: хочу, читаю, прочитано, брошено.
Примеры:
  добавить "Мастер и Маргарита" "Михаил Булгаков" 480
  статус 1 читаю
  заметка 1 Пересчитать метафоры во второй главе
  закладка 1 40
  найти Мастер и Маргарита"""

_UNKNOWN = "Неизвестная команда «{command}». Введите «справка», чтобы увидеть список команд."

_USAGE_ADD = (
    'Использование: добавить "Название" "Автор" [страниц], например:\n'
    '  добавить "Мастер и Маргарита" "Михаил Булгаков" 480'
)
_USAGE_STATUS = (
    "Использование: статус <номер> <новый статус>; "
    "допустимые статусы: хочу, читаю, прочитано, брошено."
)


def run_loop(service: LibraryService, chat: ChatSession | None = None) -> None:
    """Цикл ввода команд: читает строку, выбирает операцию, обрабатывает ошибки.

    Продолжает работу, пока пользователь не введёт «выход» или не прервёт
    программу сочетанием клавиш. Аргумент chat - сессия диалога с языковой
    моделью; если настройки чата не заданы, передаётся None.
    """
    print(f"shh...RR - помощник по чтению. В списке {count_noun(service.book_count, _BOOK_FORMS)}.")
    print("Введите «справка» для списка команд, «выход» для завершения.")
    while True:
        try:
            line = input(PROMPT)
        except (EOFError, KeyboardInterrupt):
            print()
            print("Работа прервана, данные сохранены. До свидания!")
            return
        try:
            command, tokens, tail = _parse_input(line)
        except ValueError:
            print("Не удалось разобрать команду: проверьте, что кавычки расставлены парами.")
            continue
        if command is None:
            continue
        if command == "chat":
            _run_chat(chat)
            continue
        handler = _HANDLERS.get(command)
        if handler is None:
            print(_UNKNOWN.format(command=command))
            continue
        try:
            keep_running = handler(service, tokens, tail)
        except AppError as error:
            print(f"Ошибка: {error}")
            continue
        except (EOFError, KeyboardInterrupt):
            print()
            print("Работа прервана, данные сохранены. До свидания!")
            return
        if not keep_running:
            return


def _parse_input(line: str) -> tuple[str | None, list[str], str]:
    """Разбирает строку ввода на имя команды и аргументы.

    Для «заметка» и «найти» текст берётся до конца строки, поэтому кавычки
    в нём не нужны; для остальных команд аргументы делятся по правилам shlex -
    названия и автор с пробелами заключаются в кавычки.
    """
    text = line.strip()
    if not text:
        return None, [], ""
    head, _, tail = text.partition(" ")
    if head.lower() in ("заметка", "найти"):
        return head.lower(), [], tail
    tokens = shlex.split(text)
    return tokens[0].lower(), tokens[1:], tail


def _cmd_add(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `добавить "Название" "Автор" [страниц]`."""
    if len(tokens) < 2 or len(tokens) > 3:
        print(_USAGE_ADD)
        return True
    book = service.add_book(tokens[0], tokens[1], tokens[2] if len(tokens) == 3 else None)
    print(f"Книга добавлена: {_short(book)}")
    return True


def _cmd_books(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `книги [статус]` - список книг с их статусами."""
    if len(tokens) > 1:
        print("Использование: книги [статус]; допустимые статусы: хочу, читаю, прочитано, брошено.")
        return True
    status_token = tokens[0] if tokens else None
    books = service.books(status_token)
    if status_token is None:
        header = "Список чтения"
        empty_hint = 'Список чтения пуст. Добавьте книгу: добавить "Название" "Автор" [страниц]'
    else:
        label = ReadingStatus.parse(status_token).label
        header = f"Книги со статусом «{label}»"
        empty_hint = f"Книг со статусом «{label}» нет."
    if not books:
        print(empty_hint)
        return True
    print(f"{header} - {count_noun(len(books), _BOOK_FORMS)}:")
    for book in books:
        print(f"  {_line(book)}")
    return True


def _cmd_show(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `книга <номер>` - подробности о книге."""
    if len(tokens) != 1:
        print("Использование: книга <номер>")
        return True
    book = service.get_book(tokens[0])
    pages = f"{book.pages} стр." if book.pages else "не указан"
    print(f"[{book.id}] «{book.title}» - {book.author}")
    print(f"Объём: {pages}")
    print(f"Статус: {book.status.label}")
    if book.notes:
        print(f"Заметки ({count_noun(len(book.notes), _NOTE_FORMS)}):")
        for note in book.notes:
            print(f"  {note.id}. {note.text}")
    else:
        print("Заметок нет.")
    if book.bookmarks:
        pages = ", ".join(f"стр. {mark.page}" for mark in book.bookmarks)
        print(f"Закладки: {pages}")
    else:
        print("Закладок нет.")
    return True


def _cmd_status(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `статус <номер> <новый статус>`."""
    if len(tokens) != 2:
        print(_USAGE_STATUS)
        return True
    book = service.change_status(tokens[0], tokens[1])
    print(f"Статус книги [{book.id}] «{book.title}» - теперь «{book.status.label}».")
    return True


def _cmd_note(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `заметка <номер> <текст>` - текст берётся до конца строки."""
    id_token, _, text = tail.partition(" ")
    book, note = service.add_note(id_token, text)
    print(f"Заметка {note.id} добавлена в книгу «{book.title}».")
    return True


def _cmd_bookmark(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `закладка <номер> <страница>`."""
    if len(tokens) != 2:
        print("Использование: закладка <номер> <страница>")
        return True
    book, bookmark = service.add_bookmark(tokens[0], tokens[1])
    print(f"Закладка на странице {bookmark.page} добавлена в книгу «{book.title}».")
    return True


def _cmd_find(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `найти <название>` - поиск книг в каталоге OpenLibrary."""
    query = tail.strip()
    if not query:
        print("Использование: найти <название>, например:\n  найти Мастер и Маргарита")
        return True
    suggestions = search_books(query)
    if not suggestions:
        print(f"По запросу «{query}» ничего не найдено.")
        return True
    print(f"Найденные книги по запросу «{query}»:")
    for number, suggestion in enumerate(suggestions, start=1):
        year = f", {suggestion.year} г." if suggestion.year else ""
        print(f"  {number}. «{suggestion.title}» - {suggestion.author}{year}")
    return True


def _run_chat(chat: ChatSession | None) -> None:
    """Режим чата с языковой моделью: ввод реплик, служебные команды, вывод ответов.

    Обращение к модели и историю ведёт ChatSession (chat.py); здесь только
    ввод-вывод. Служебные команды /clear и /exit обрабатываются без запроса
    к API, пустые реплики в модель не отправляются. Если настройки чата
    не заданы, сообщает о проблеме, и агент продолжает работу.
    """
    if chat is None:
        print(
            "Чат недоступен: задайте переменные окружения LLM_API_KEY и LLM_BASE_URL "
            "(см. README, раздел «Диалог с языковой моделью»)."
        )
        return
    print("Чат запущен. Введите /clear для очистки истории или /exit для возврата к командам.")
    while True:
        try:
            line = input("чат> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if line == "/exit":
            return
        if line == "/clear":
            chat.clear()
            print("История чата очищена.")
            continue
        if not line:
            continue
        try:
            print(chat.send(line))
        except ChatError as error:
            print(f"Ошибка: {error}")


def _cmd_help(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `справка` - перечень команд и примеры."""
    print(_HELP)
    return True


def _cmd_exit(service: LibraryService, tokens: list[str], tail: str) -> bool:
    """Команда `выход` - штатное завершение работы."""
    print(f"Данные сохранены в «{service.storage_path}». До свидания!")
    return False


_HANDLERS: dict[str, Callable[[LibraryService, list[str], str], bool]] = {
    "добавить": _cmd_add,
    "книги": _cmd_books,
    "книга": _cmd_show,
    "статус": _cmd_status,
    "заметка": _cmd_note,
    "закладка": _cmd_bookmark,
    "найти": _cmd_find,
    "справка": _cmd_help,
    "выход": _cmd_exit,
}


def count_noun(count: int, forms: tuple[str, str, str]) -> str:
    """Согласует существительное с числом: «1 книга», «2 книги», «5 книг»."""
    if count % 10 == 1 and count % 100 != 11:
        return f"{count} {forms[0]}"
    if 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        return f"{count} {forms[1]}"
    return f"{count} {forms[2]}"


def _short(book: Book) -> str:
    """Краткое описание книги для сообщений о добавлении."""
    pages = f"{book.pages} стр." if book.pages else "объём не указан"
    return f"[{book.id}] «{book.title}» - {book.author}, {pages}, статус «{book.status.label}»"


def _line(book: Book) -> str:
    """Строка книги для списка чтения."""
    pages = f"{book.pages} стр." if book.pages else "объём не указан"
    return (
        f"[{book.id}] «{book.title}» - {book.author}, {pages}, "
        f"статус «{book.status.label}», заметок: {len(book.notes)}, закладок: {len(book.bookmarks)}"
    )
