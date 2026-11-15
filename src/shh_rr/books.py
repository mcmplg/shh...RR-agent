import json
from pathlib import Path

STATUSES = ("хочу", "читаю", "прочитал", "бросил")
DATA_FILE = Path("library.json")

books: list[dict] = []


def load_books() -> None:
    global books
    if DATA_FILE.exists():
        books = json.loads(DATA_FILE.read_text(encoding="utf-8"))


def save_books() -> None:
    DATA_FILE.write_text(
        json.dumps(books, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def add_book(title: str, author: str, pages: str) -> None:
    title = title.strip()
    if len(title) == 0:
        print("Ошибка: введите название книги.")
        return
    books.append(
        {
            "title": title,
            "author": author.strip(),
            "pages": pages.strip(),
            "status": "хочу",
        }
    )
    save_books()
    print(f"Книга «{title}» добавлена. Статус: «хочу».")


def list_books() -> str:
    if len(books) == 0:
        return "Список книг пуст."
    result: str = ""
    for i, book in enumerate(books):
        result += (
            f"{i}. «{book['title']}» — {book['author']}, "
            f"{book['pages']} стр., статус «{book['status']}»\n"
        )
    return result


def change_status(index: int, status: str) -> None:
    if index < 0 or index >= len(books):
        print("Ошибка: книги с таким номером нет.")
        return
    if status not in STATUSES:
        print(f"Ошибка: статус должен быть одним из: {', '.join(STATUSES)}")
        return
    books[index]["status"] = status
    save_books()
    print(f"Книга «{books[index]['title']}»: статус теперь «{status}».")


def help_text() -> str:
    return """
Это shh...RR — агент-помощник по чтению. Он ведёт список книг и статусы чтения.
Доступные команды:
добавить - добавить книгу (название, автор, количество страниц)
список - показать все книги и их статусы
статус - изменить статус чтения (номер книги и новый статус)
справка - показать эту справку
выход - завершить работу приложения

Статусы книги: хочу, читаю, прочитал, бросил.
"""
