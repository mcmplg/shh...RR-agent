from .books import STATUSES, add_book, change_status, help_text, list_books, load_books


def run() -> None:
 
    load_books()
    print("shh...RR — помощник по чтению. Команда «справка» покажет, что я умею.")
    while True:
        try:
            command: str = input("> ").lower().strip()

            if command == "добавить":
                title = input("Название книги: ")
                author = input("Автор: ")
                pages = input("Сколько страниц: ")
                add_book(title, author, pages)
            elif command == "список":
                print(list_books())
            elif command == "статус":
                index = int(input("Номер книги: "))
                status = (
                    input(f"Новый статус ({', '.join(STATUSES)}): ").lower().strip()
                )
                change_status(index, status)
            elif command == "справка":
                print(help_text())
            elif command == "выход":
                print("Книги сохранены в файле library.json. До свидания!")
                break
            else:
                print("Неизвестная команда. Введите «справка».")

        except ValueError:
            print("Ошибка: нужно ввести число.")
        except (KeyboardInterrupt, EOFError):
            print()
            break
