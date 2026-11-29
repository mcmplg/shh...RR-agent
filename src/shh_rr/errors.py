"""Ошибки приложения, которые показываются пользователю в понятном виде."""


class AppError(Exception):
    """Базовая ошибка приложения, перехватываемая консольным интерфейсом."""


class ServiceError(AppError):
    """Ошибка операции над данными: неверные аргументы или отсутствие книги."""


class BookNotFoundError(ServiceError):
    """Книга с указанным номером не найдена или номер некорректен."""


class DuplicateBookError(ServiceError):
    """Книга с таким названием и автором уже есть в списке."""


class InvalidStatusError(ServiceError):
    """Передан неизвестный статус чтения."""


class InvalidPageError(ServiceError):
    """Номер страницы не является натуральным числом или больше объёма книги."""


class EmptyTextError(ServiceError):
    """Обязательное текстовое поле (название, автор, текст заметки) пусто."""


class StorageError(AppError):
    """Ошибка чтения или записи файла данных."""
