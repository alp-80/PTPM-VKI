from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

MAX_NAME_LENGTH = 256
MAX_MESSAGE_LENGTH = 8096

_SCHEMA_SQL = f"""
CREATE TABLE IF NOT EXISTS comments (
    id      INTEGER PRIMARY KEY,
    name    TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND {MAX_NAME_LENGTH}),
    message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND {MAX_MESSAGE_LENGTH})
);
"""


class RepositoryError(Exception):
    pass


class DuplicateIdError(RepositoryError):
    pass


class DatabaseRepository:
    def __init__(self, db_path: Union[str, Path] = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.db_path)
        self._connection.row_factory = sqlite3.Row
        with self._connection:
            self._connection.executescript(_SCHEMA_SQL)

    @staticmethod
    def _validate_id(comment_id: Any) -> int:
        if isinstance(comment_id, bool) or not isinstance(comment_id, int):
            raise TypeError(f"id должен быть целым числом, получено {type(comment_id).__name__}")
        if comment_id <= 0:
            raise ValueError("id должен быть положительным")
        return comment_id

    @staticmethod
    def _validate_text(value: Any, field: str, max_length: int) -> str:
        if not isinstance(value, str):
            raise TypeError(f"Поле '{field}' должно быть строкой, получено {type(value).__name__}")
        if not value.strip():
            raise ValueError(f"Поле '{field}' не может быть пустым")
        if len(value) > max_length:
            raise ValueError(f"Длина поля '{field}' ({len(value)}) > {max_length}")
        return value

    def get_by_id(self, comment_id: int) -> Optional[Dict[str, Any]]:
        self._validate_id(comment_id)
        row = self._connection.execute(
            "SELECT id, name, message FROM comments WHERE id = ?", (comment_id,)
        ).fetchone()
        return dict(row) if row is not None else None

    def get_by_name(self, username: str) -> List[Dict[str, Any]]:
        self._validate_text(username, "name", MAX_NAME_LENGTH)
        rows = self._connection.execute(
            "SELECT id, name, message FROM comments WHERE name = ? ORDER BY id",
            (username,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_all(self) -> List[Dict[str, Any]]:
        rows = self._connection.execute(
            "SELECT id, name, message FROM comments ORDER BY id"
        ).fetchall()
        return [dict(r) for r in rows]

    def add(self, comment_id: int, username: str, message: str) -> bool:
        self._validate_id(comment_id)
        self._validate_text(username, "name", MAX_NAME_LENGTH)
        self._validate_text(message, "message", MAX_MESSAGE_LENGTH)
        try:
            with self._connection:
                self._connection.execute(
                    "INSERT INTO comments (id, name, message) VALUES (?, ?, ?)",
                    (comment_id, username, message),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateIdError(f"Комментарий с id={comment_id} уже существует") from exc
        return True

    def update(self, comment_id: int, new_message: str) -> bool:
        self._validate_id(comment_id)
        self._validate_text(new_message, "message", MAX_MESSAGE_LENGTH)
        with self._connection:
            cursor = self._connection.execute(
                "UPDATE comments SET message = ? WHERE id = ?",
                (new_message, comment_id),
            )
        return cursor.rowcount > 0

    def delete(self, comment_id: int) -> bool:
        self._validate_id(comment_id)
        with self._connection:
            cursor = self._connection.execute(
                "DELETE FROM comments WHERE id = ?", (comment_id,)
            )
        return cursor.rowcount > 0

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "DatabaseRepository":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()