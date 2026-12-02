"""Local storage for StudyHelp.

Everything lives in a single SQLite database inside ``storage/studyhelp.db``:

* ``users``    - accounts (passwords are salted + hashed with PBKDF2-SHA256)
* ``sessions`` - long-lived login tokens so a browser refresh keeps you signed in
* ``messages`` - chat history, always scoped to one user and one subject
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
STORAGE_DIR = os.path.join(PROJECT_ROOT, "storage")
DB_PATH = os.path.join(STORAGE_DIR, "studyhelp.db")

SESSION_DAYS = 30
PBKDF2_ITERATIONS = 260_000
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")


# ---------------------------------------------------------------------------
# Low level helpers
# ---------------------------------------------------------------------------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _connect() -> sqlite3.Connection:
    os.makedirs(STORAGE_DIR, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    connection = _connect()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    """Create the database and tables if they do not exist yet."""
    with _db() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
                display_name  TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                salt          TEXT NOT NULL,
                created_at    TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token      TEXT PRIMARY KEY,
                user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                subject    TEXT NOT NULL,
                role       TEXT NOT NULL,
                content    TEXT NOT NULL,
                sources    TEXT,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_messages_user_subject
                ON messages (user_id, subject, id);
            CREATE INDEX IF NOT EXISTS idx_sessions_user
                ON sessions (user_id);
            """
        )


def _hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    ).hex()


def _row_to_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "username": row["username"],
        "display_name": row["display_name"],
        "created_at": row["created_at"],
    }


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------
def create_user(
    username: str, password: str, display_name: str | None = None
) -> tuple[dict[str, Any] | None, str | None]:
    """Create an account. Returns ``(user, error)``; exactly one is not None."""
    username = (username or "").strip()
    display_name = (display_name or "").strip() or username
    password = password or ""

    if not USERNAME_PATTERN.match(username):
        return None, (
            "Username must be 3-32 characters and may only contain letters, "
            "numbers, dots, dashes and underscores."
        )
    if len(password) < 6:
        return None, "Password must be at least 6 characters long."
    if len(display_name) > 60:
        return None, "Display name must be 60 characters or fewer."

    salt = secrets.token_bytes(16)
    password_hash = _hash_password(password, salt)

    try:
        with _db() as connection:
            cursor = connection.execute(
                """
                INSERT INTO users (username, display_name, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    username,
                    display_name,
                    password_hash,
                    salt.hex(),
                    _now(),
                ),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return None, "That username is already taken. Try another one."

    return (
        {
            "id": user_id,
            "username": username,
            "display_name": display_name,
            "created_at": _now(),
        },
        None,
    )


def authenticate(username: str, password: str) -> dict[str, Any] | None:
    """Return the matching user, or None when the credentials are wrong."""
    username = (username or "").strip()
    password = password or ""
    if not username or not password:
        return None

    with _db() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

    if row is None:
        return None

    candidate = _hash_password(password, bytes.fromhex(row["salt"]))
    if not hmac.compare_digest(candidate, row["password_hash"]):
        return None
    return _row_to_user(row)


# ---------------------------------------------------------------------------
# Sessions (kept in the URL query string so a refresh does not sign you out)
# ---------------------------------------------------------------------------
def create_session(user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires_at = (
        datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    ).isoformat(timespec="seconds")

    with _db() as connection:
        connection.execute(
            "DELETE FROM sessions WHERE expires_at < ?", (_now(),)
        )
        connection.execute(
            """
            INSERT INTO sessions (token, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (token, user_id, _now(), expires_at),
        )
    return token


def get_user_by_token(token: str) -> dict[str, Any] | None:
    if not token:
        return None

    with _db() as connection:
        row = connection.execute(
            """
            SELECT u.* FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ? AND s.expires_at > ?
            """,
            (token, _now()),
        ).fetchone()

    return _row_to_user(row) if row else None


def delete_session(token: str) -> None:
    if not token:
        return
    with _db() as connection:
        connection.execute("DELETE FROM sessions WHERE token = ?", (token,))


# ---------------------------------------------------------------------------
# Chat history
# ---------------------------------------------------------------------------
def add_message(
    user_id: int,
    subject: str,
    role: str,
    content: str,
    sources: list[dict[str, Any]] | None = None,
) -> int:
    payload = json.dumps(sources, ensure_ascii=False) if sources else None
    with _db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO messages (user_id, subject, role, content, sources, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, subject, role, content, payload, _now()),
        )
        return int(cursor.lastrowid)


def get_messages(user_id: int, subject: str) -> list[dict[str, Any]]:
    with _db() as connection:
        rows = connection.execute(
            """
            SELECT id, role, content, sources, created_at
            FROM messages
            WHERE user_id = ? AND subject = ?
            ORDER BY id ASC
            """,
            (user_id, subject),
        ).fetchall()

    messages: list[dict[str, Any]] = []
    for row in rows:
        message = dict(row)
        try:
            message["sources"] = (
                json.loads(message["sources"]) if message["sources"] else []
            )
        except (TypeError, ValueError):
            message["sources"] = []
        messages.append(message)
    return messages


def get_questions(user_id: int, subject: str) -> list[dict[str, Any]]:
    """Return only the student's questions for one subject, newest first."""
    with _db() as connection:
        rows = connection.execute(
            """
            SELECT id, content, created_at
            FROM messages
            WHERE user_id = ? AND subject = ? AND role = 'user'
            ORDER BY id DESC
            """,
            (user_id, subject),
        ).fetchall()
    return [dict(row) for row in rows]


def clear_chat(user_id: int, subject: str) -> None:
    with _db() as connection:
        connection.execute(
            "DELETE FROM messages WHERE user_id = ? AND subject = ?",
            (user_id, subject),
        )


def subject_message_counts(user_id: int) -> dict[str, int]:
    with _db() as connection:
        rows = connection.execute(
            """
            SELECT subject, COUNT(*) AS total
            FROM messages
            WHERE user_id = ?
            GROUP BY subject
            """,
            (user_id,),
        ).fetchall()
    return {row["subject"]: row["total"] for row in rows}


def last_active_subject(user_id: int) -> str | None:
    with _db() as connection:
        row = connection.execute(
            """
            SELECT subject FROM messages
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id,),
        ).fetchone()
    return row["subject"] if row else None
