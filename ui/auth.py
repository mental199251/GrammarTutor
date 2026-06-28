from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SESSION_MAX_AGE = 7 * 24 * 60 * 60


class AuthError(ValueError):
    pass


class AuthService:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    nickname TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    avatar_color TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
                """
            )

    def register(self, username: str, password: str, nickname: str = "") -> tuple[dict[str, Any], str]:
        username = self._clean_username(username)
        nickname = self._clean_nickname(nickname or username)
        if len(password) < 6:
            raise AuthError("密码长度不能少于 6 位。")

        salt = secrets.token_hex(16)
        password_hash = _hash_password(password, salt)
        now = datetime.now(timezone.utc).isoformat()
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO users(username, nickname, password_hash, password_salt, avatar_color, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (username, nickname, password_hash, salt, _avatar_color(username), now),
                )
                user_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise AuthError("用户名已存在。") from exc

        token = self.create_session(user_id)
        user = self.get_user_by_id(user_id)
        if user is None:
            raise AuthError("用户创建失败。")
        return user, token

    def login(self, username: str, password: str) -> tuple[dict[str, Any], str]:
        username = self._clean_username(username)
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, username, nickname, password_hash, password_salt, avatar_color, created_at
                FROM users
                WHERE username = ?
                """,
                (username,),
            ).fetchone()
        if row is None or not secrets.compare_digest(
            row["password_hash"], _hash_password(password, row["password_salt"])
        ):
            raise AuthError("用户名或密码错误。")
        token = self.create_session(int(row["id"]))
        return _public_user(row), token

    def logout(self, token: str) -> None:
        if not token:
            return
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_token(token),))

    def get_user_by_token(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        now = int(time.time())
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
            row = connection.execute(
                """
                SELECT u.id, u.username, u.nickname, u.avatar_color, u.created_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ? AND s.expires_at >= ?
                """,
                (_hash_token(token), now),
            ).fetchone()
        return _public_user(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, username, nickname, avatar_color, created_at
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
        return _public_user(row) if row else None

    def create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO sessions(token_hash, user_id, expires_at, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (
                    _hash_token(token),
                    user_id,
                    now + SESSION_MAX_AGE,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        return token

    @staticmethod
    def _clean_username(username: str) -> str:
        value = username.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.@-]{3,32}", value):
            raise AuthError("用户名需为 3-32 位字母、数字或 _ . @ -。")
        return value

    @staticmethod
    def _clean_nickname(nickname: str) -> str:
        value = nickname.strip()
        if not value:
            raise AuthError("昵称不能为空。")
        if len(value) > 24:
            raise AuthError("昵称不能超过 24 个字符。")
        return value


def _hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        120_000,
    )
    return digest.hex()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _avatar_color(username: str) -> str:
    palette = ["#2563eb", "#7c3aed", "#0891b2", "#16803c", "#b7791f", "#be123c"]
    index = int(hashlib.sha256(username.encode("utf-8")).hexdigest(), 16) % len(palette)
    return palette[index]


def _public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": row["username"],
        "nickname": row["nickname"],
        "avatar_color": row["avatar_color"],
        "created_at": row["created_at"],
    }
