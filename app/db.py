from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

DB_PATH = os.environ.get("DB_PATH", "/app/data/loterias.db")


def _connect() -> sqlite3.Connection:
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS draw_cache (
                modality TEXT NOT NULL,
                contest_number INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                is_latest INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL,
                PRIMARY KEY (modality, contest_number)
            );

            CREATE INDEX IF NOT EXISTS idx_draw_cache_latest
                ON draw_cache (modality, is_latest, contest_number DESC);

            CREATE TABLE IF NOT EXISTS saved_games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                modality TEXT NOT NULL,
                label TEXT NOT NULL DEFAULT '',
                numbers_json TEXT NOT NULL,
                trevos_json TEXT NOT NULL DEFAULT '[]',
                created_at INTEGER NOT NULL
            );
            """
        )


def get_cached_draw(modality: str, contest_number: int | None = None, *, max_age_seconds: int = 300) -> dict[str, Any] | None:
    with _connect() as conn:
        if contest_number is None:
            row = conn.execute(
                """
                SELECT payload_json, updated_at FROM draw_cache
                WHERE modality = ? AND is_latest = 1
                ORDER BY contest_number DESC LIMIT 1
                """,
                (modality,),
            ).fetchone()
            if not row:
                return None
            if (int(time.time()) - int(row["updated_at"])) > max_age_seconds:
                return None
            return json.loads(row["payload_json"])
        row = conn.execute(
            "SELECT payload_json FROM draw_cache WHERE modality = ? AND contest_number = ?",
            (modality, contest_number),
        ).fetchone()
        return json.loads(row["payload_json"]) if row else None


def get_any_latest_cached_draw(modality: str) -> dict[str, Any] | None:
    """Fallback stale cache if Caixa API is temporarily unreachable."""
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT payload_json FROM draw_cache
            WHERE modality = ?
            ORDER BY contest_number DESC LIMIT 1
            """,
            (modality,),
        ).fetchone()
        return json.loads(row["payload_json"]) if row else None


def save_cached_draw(modality: str, contest_number: int, payload: dict[str, Any], *, is_latest: bool = False) -> None:
    now = int(time.time())
    with _connect() as conn:
        if is_latest:
            conn.execute("UPDATE draw_cache SET is_latest = 0 WHERE modality = ?", (modality,))
        conn.execute(
            """
            INSERT INTO draw_cache (modality, contest_number, payload_json, is_latest, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(modality, contest_number) DO UPDATE SET
                payload_json = excluded.payload_json,
                is_latest = CASE WHEN excluded.is_latest = 1 THEN 1 ELSE draw_cache.is_latest END,
                updated_at = excluded.updated_at
            """,
            (modality, contest_number, json.dumps(payload, ensure_ascii=False), 1 if is_latest else 0, now),
        )


def list_cached_draws(modality: str, limit: int = 30) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT payload_json FROM draw_cache
            WHERE modality = ?
            ORDER BY contest_number DESC
            LIMIT ?
            """,
            (modality, limit),
        ).fetchall()
        return [json.loads(r["payload_json"]) for r in rows]


def list_saved_games(modality: str | None = None) -> list[dict[str, Any]]:
    with _connect() as conn:
        if modality:
            rows = conn.execute(
                "SELECT * FROM saved_games WHERE modality = ? ORDER BY id DESC",
                (modality,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM saved_games ORDER BY id DESC").fetchall()
        return [
            {
                "id": r["id"],
                "modality": r["modality"],
                "label": r["label"],
                "numbers": json.loads(r["numbers_json"]),
                "trevos": json.loads(r["trevos_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]


def create_saved_game(modality: str, label: str, numbers: list[int], trevos: list[int] | None = None) -> dict[str, Any]:
    now = int(time.time())
    t_list = trevos or []
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_games (modality, label, numbers_json, trevos_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (modality, label.strip()[:80], json.dumps(numbers), json.dumps(t_list), now),
        )
        new_id = cur.lastrowid
    return {
        "id": new_id,
        "modality": modality,
        "label": label.strip()[:80],
        "numbers": numbers,
        "trevos": t_list,
        "created_at": now,
    }


def delete_saved_game(game_id: int) -> bool:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM saved_games WHERE id = ?", (game_id,))
        return cur.rowcount > 0
