"""Small SQLite repository for accounts, sessions, and saved race workspaces.

SQLite is deliberately used directly: it keeps local setup dependency-free,
provides transactional durability, and runs safely on a single Railway service
with a persistent volume. All SQL stays in this module so a future Postgres
adapter is a contained change rather than a rewrite of route code.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .config import get_settings
from .security import hash_password, token_digest


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    path = get_settings().database_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    try:
        yield conn
    finally:
        conn.close()


def init_database() -> None:
    with connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user'
                    CHECK (role IN ('user', 'admin')),
                favorite_driver TEXT,
                disabled INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            );

            CREATE TABLE IF NOT EXISTS auth_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                token_hash TEXT NOT NULL UNIQUE,
                csrf_token TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL,
                user_agent TEXT,
                ip_hint TEXT
            );

            CREATE TABLE IF NOT EXISTS saved_workspaces (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                route TEXT NOT NULL,
                year INTEGER,
                event TEXT,
                session_code TEXT,
                state_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_auth_sessions_user
                ON auth_sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry
                ON auth_sessions(expires_at);
            CREATE INDEX IF NOT EXISTS idx_saved_workspaces_user_updated
                ON saved_workspaces(user_id, updated_at DESC);
            """
        )
        conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", (iso_now(),))
    bootstrap_admin()


def bootstrap_admin() -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return
    email = settings.admin_email.strip().lower()
    with connection() as conn:
        existing = conn.execute(
            "SELECT id, role FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing:
            if existing["role"] != "admin":
                conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (existing["id"],))
            return
        conn.execute(
            """
            INSERT INTO users (email, display_name, password_hash, role, created_at)
            VALUES (?, ?, ?, 'admin', ?)
            """,
            (
                email,
                settings.admin_name.strip() or "Lapline Admin",
                hash_password(settings.admin_password),
                iso_now(),
            ),
        )


def row_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    with connection() as conn:
        return row_dict(conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone())


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    with connection() as conn:
        return row_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def create_user(email: str, display_name: str, password_hash: str) -> dict[str, Any]:
    now = iso_now()
    with connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO users (email, display_name, password_hash, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (email, display_name, password_hash, now),
        )
        user = conn.execute("SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)).fetchone()
    assert user is not None
    return dict(user)


def update_user_profile(
    user_id: int, *, display_name: str, favorite_driver: str | None
) -> dict[str, Any]:
    with connection() as conn:
        conn.execute(
            "UPDATE users SET display_name = ?, favorite_driver = ? WHERE id = ?",
            (display_name, favorite_driver, user_id),
        )
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    assert user is not None
    return dict(user)


def create_auth_session(
    user_id: int,
    *,
    token: str,
    csrf_token: str,
    user_agent: str | None,
    ip_hint: str | None,
) -> dict[str, Any]:
    settings = get_settings()
    now = utc_now()
    expires = now + timedelta(hours=settings.session_ttl_hours)
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO auth_sessions
                (user_id, token_hash, csrf_token, created_at, expires_at,
                 last_seen_at, user_agent, ip_hint)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                token_digest(token),
                csrf_token,
                now.isoformat(),
                expires.isoformat(),
                now.isoformat(),
                (user_agent or "")[:240] or None,
                ip_hint,
            ),
        )
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?", (now.isoformat(), user_id)
        )
    return {"expires_at": expires.isoformat(), "csrf_token": csrf_token}


def get_auth_session(token: str) -> dict[str, Any] | None:
    now = iso_now()
    digest = token_digest(token)
    with connection() as conn:
        row = conn.execute(
            """
            SELECT
                s.id AS session_id, s.csrf_token, s.expires_at,
                u.id, u.email, u.display_name, u.role, u.favorite_driver,
                u.disabled, u.created_at, u.last_login_at
            FROM auth_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (digest, now),
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE auth_sessions SET last_seen_at = ? WHERE id = ?",
                (now, row["session_id"]),
            )
        else:
            conn.execute(
                "DELETE FROM auth_sessions WHERE token_hash = ?", (digest,)
            )
    return row_dict(row)


def delete_auth_session(token: str) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE token_hash = ?", (token_digest(token),))


def delete_user_sessions(user_id: int) -> None:
    with connection() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))


def list_workspaces(user_id: int) -> list[dict[str, Any]]:
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM saved_workspaces
            WHERE user_id = ?
            ORDER BY updated_at DESC
            """,
            (user_id,),
        ).fetchall()
    return [workspace_from_row(row) for row in rows]


def workspace_from_row(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["state"] = json.loads(item.pop("state_json") or "{}")
    item.pop("user_id", None)
    return item


def create_workspace(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    now = iso_now()
    with connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS value FROM saved_workspaces WHERE user_id = ?",
            (user_id,),
        ).fetchone()["value"]
        if count >= 60:
            raise ValueError("workspace_limit")
        cursor = conn.execute(
            """
            INSERT INTO saved_workspaces
                (user_id, name, route, year, event, session_code,
                 state_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                payload["name"],
                payload["route"],
                payload.get("year"),
                payload.get("event"),
                payload.get("session_code"),
                json.dumps(payload.get("state") or {}, separators=(",", ":")),
                now,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM saved_workspaces WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    assert row is not None
    return workspace_from_row(row)


def update_workspace(
    user_id: int, workspace_id: int, payload: dict[str, Any]
) -> dict[str, Any] | None:
    now = iso_now()
    with connection() as conn:
        cursor = conn.execute(
            """
            UPDATE saved_workspaces
            SET name = ?, route = ?, year = ?, event = ?, session_code = ?,
                state_json = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                payload["name"],
                payload["route"],
                payload.get("year"),
                payload.get("event"),
                payload.get("session_code"),
                json.dumps(payload.get("state") or {}, separators=(",", ":")),
                now,
                workspace_id,
                user_id,
            ),
        )
        if not cursor.rowcount:
            return None
        row = conn.execute(
            "SELECT * FROM saved_workspaces WHERE id = ?", (workspace_id,)
        ).fetchone()
    assert row is not None
    return workspace_from_row(row)


def delete_workspace(user_id: int, workspace_id: int) -> bool:
    with connection() as conn:
        cursor = conn.execute(
            "DELETE FROM saved_workspaces WHERE id = ? AND user_id = ?",
            (workspace_id, user_id),
        )
    return bool(cursor.rowcount)


def admin_overview() -> dict[str, Any]:
    with connection() as conn:
        users = conn.execute("SELECT COUNT(*) value FROM users").fetchone()["value"]
        admins = conn.execute(
            "SELECT COUNT(*) value FROM users WHERE role = 'admin'"
        ).fetchone()["value"]
        active_sessions = conn.execute(
            "SELECT COUNT(*) value FROM auth_sessions WHERE expires_at > ?", (iso_now(),)
        ).fetchone()["value"]
        workspaces = conn.execute(
            "SELECT COUNT(*) value FROM saved_workspaces"
        ).fetchone()["value"]
        new_users = conn.execute(
            "SELECT COUNT(*) value FROM users WHERE created_at >= ?",
            ((utc_now() - timedelta(days=7)).isoformat(),),
        ).fetchone()["value"]
    return {
        "users": users,
        "admins": admins,
        "active_sessions": active_sessions,
        "saved_workspaces": workspaces,
        "new_users_7d": new_users,
    }


def admin_list_users(limit: int = 100) -> list[dict[str, Any]]:
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT
                u.id, u.email, u.display_name, u.role, u.favorite_driver,
                u.disabled, u.created_at, u.last_login_at,
                COUNT(DISTINCT w.id) AS saved_workspaces,
                COUNT(DISTINCT s.id) AS active_sessions
            FROM users u
            LEFT JOIN saved_workspaces w ON w.user_id = u.id
            LEFT JOIN auth_sessions s ON s.user_id = u.id AND s.expires_at > ?
            GROUP BY u.id
            ORDER BY u.created_at DESC
            LIMIT ?
            """,
            (iso_now(), limit),
        ).fetchall()
    return [dict(row) for row in rows]


def admin_update_user(
    user_id: int, *, role: str | None = None, disabled: bool | None = None
) -> dict[str, Any] | None:
    assignments: list[str] = []
    values: list[Any] = []
    if role is not None:
        assignments.append("role = ?")
        values.append(role)
    if disabled is not None:
        assignments.append("disabled = ?")
        values.append(int(disabled))
    if not assignments:
        return get_user_by_id(user_id)
    values.append(user_id)
    with connection() as conn:
        cursor = conn.execute(
            f"UPDATE users SET {', '.join(assignments)} WHERE id = ?", values
        )
        if not cursor.rowcount:
            return None
        if disabled:
            conn.execute("DELETE FROM auth_sessions WHERE user_id = ?", (user_id,))
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return row_dict(row)
