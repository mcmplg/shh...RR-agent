

from __future__ import annotations

from pathlib import Path

from shh_rr import storage
from shh_rr.errors import (
    BookNotFoundError,
    DuplicateBookError,
    EmptyTextError,
    InvalidPageError,
)
from shh_rr.models import Book, Bookmark, Library, Note, ReadingStatus


class LibraryService:
 

    def __init__(self, library: Library, storage_path: Path) -> None:
  
        self._library = library
        self._storage_path = storage_path

    @property
    def book_count(self) -> int:
      
        return len(self._library.books)

    @property
    def storage_path(self) -> Path:
   
        return self._storage_path

    def add_book(self, title: str, author: str, pages_token: str | None) -> Book:
   
        title = _clean_text(title, "название книги")
        author = _clean_text(author, "автор книги")
        pages = _parse_page_number(pages_token, total_pages=None)
        for book in self._library.books:
            if book.title.lower() == title.lower() and book.author.lower() == author.lower():
                raise DuplicateBookError(
                    f"книга «{book.title}» ({book.author}) уже в списке, номер {book.id}"
                )
        new_book = Book(id=self._library.next_book_id, title=title, author=author, pages=pages)
        self._library.books.append(new_book)
        self._library.next_book_id += 1
        self._save()
        return new_book

    def books(self, status_token: str | None = None) -> list[Book]:
      
        if status_token is None:
            return list(self._library.books)
        status = ReadingStatus.parse(status_token)
        return [book for book in self._library.books if book.status is status]

    def get_book(self, book_id_token: str) -> Book:
     
        return self._find_book(book_id_token)

    def change_status(self, book_id_token: str, status_token: str) -> Book:
        
        book = self._find_book(book_id_token)
        book.status = ReadingStatus.parse(status_token)
        self._save()
        return book

    def add_note(self, book_id_token: str, text: str) -> tuple[Book, Note]:
      
        book = self._find_book(book_id_token)
        note = Note(id=_next_note_id(book), text=_clean_text(text, "текст заметки"))
        book.notes.append(note)
        self._save()
        return book, note

    def add_bookmark(self, book_id_token: str, page_token: str) -> tuple[Book, Bookmark]:
       
        book = self._find_book(book_id_token)
        page = _parse_page_number(page_token, total_pages=book.pages)
        bookmark = Bookmark(id=_next_bookmark_id(book), page=page)
        book.bookmarks.append(bookmark)
        self._save()
        return book, bookmark

    def _find_book(self, book_id_token: str) -> Book:
      
        try:
            book_id = int(book_id_token)
        except ValueError as parse_error:
            raise BookNotFoundError(
                f"номер книги должен быть целым числом, получено «{book_id_token}»"
            ) from parse_error
        for book in self._library.books:
            if book.id == book_id:
                return book
        raise BookNotFoundError(f"книга с номером {book_id} не найдена; {self._known_ids()}")

    def _known_ids(self) -> str:
      
        if not self._library.books:
            return "список чтения пуст"
        return "номера книг в списке: " + ", ".join(str(book.id) for book in self._library.books)

    def _save(self) -> None:
       
        storage.save_state(self._library, self._storage_path)


def _clean_text(text: str, field_name: str) -> str:
   
    cleaned = text.strip()
    if not cleaned:
        raise EmptyTextError(f"{field_name} не может быть пустым")
    return cleaned


def _parse_page_number(token: str | None, total_pages: int | None) -> int | None:
 
    if token is None:
        return None
    try:
        value = int(token)
    except ValueError as parse_error:
        raise InvalidPageError(f"«{token}» — не целое число") from parse_error
    if value <= 0:
        raise InvalidPageError(f"число страниц должно быть натуральным, получено {value}")
    if total_pages is not None and value > total_pages:
        raise InvalidPageError(f"страница {value} больше объёма книги ({total_pages} стр.)")
    return value


def _next_note_id(book: Book) -> int:
  
    return max((note.id for note in book.notes), default=0) + 1


def _next_bookmark_id(book: Book) -> int:
   
    return max((mark.id for mark in book.bookmarks), default=0) + 1
