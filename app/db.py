from __future__ import annotations

from contextlib import contextmanager
import json
import os
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .lotteries import MODALITIES

DB_PATH = os.environ.get("DB_PATH", "/app/data/loterias.db")


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    path = Path(DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=20.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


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

            CREATE TABLE IF NOT EXISTS draws (
                modality TEXT NOT NULL,
                contest_number INTEGER NOT NULL,
                draw_date TEXT NOT NULL DEFAULT '',
                draw_date_iso TEXT NOT NULL DEFAULT '',
                numbers_json TEXT NOT NULL,
                second_numbers_json TEXT NOT NULL DEFAULT '[]',
                trevos_json TEXT NOT NULL DEFAULT '[]',
                extra_value TEXT,
                accumulated INTEGER NOT NULL DEFAULT 0,
                estimated_next_prize REAL NOT NULL DEFAULT 0.0,
                total_collected REAL NOT NULL DEFAULT 0.0,
                next_draw_date TEXT NOT NULL DEFAULT '',
                winners_main INTEGER NOT NULL DEFAULT 0,
                prize_main REAL NOT NULL DEFAULT 0.0,
                rateio_json TEXT NOT NULL DEFAULT '[]',
                local_sorteio TEXT NOT NULL DEFAULT '',
                municipio_uf TEXT NOT NULL DEFAULT '',
                updated_at INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (modality, contest_number)
            );

            CREATE INDEX IF NOT EXISTS idx_draws_mod_contest
                ON draws (modality, contest_number DESC);

            CREATE INDEX IF NOT EXISTS idx_draws_mod_date
                ON draws (modality, draw_date_iso DESC);

            CREATE TABLE IF NOT EXISTS sync_status (
                modality TEXT PRIMARY KEY,
                total_draws INTEGER NOT NULL DEFAULT 0,
                min_contest INTEGER,
                max_contest INTEGER,
                latest_remote_contest INTEGER,
                status TEXT NOT NULL DEFAULT 'idle',
                source TEXT NOT NULL DEFAULT '',
                last_synced_at INTEGER NOT NULL DEFAULT 0,
                last_error TEXT
            );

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


def _row_to_draw(row: sqlite3.Row) -> dict[str, Any]:
    mod = row["modality"]
    spec_name = MODALITIES[mod].name if mod in MODALITIES else mod
    contest = int(row["contest_number"])
    return {
        "modality": mod,
        "modality_name": spec_name,
        "numero": contest,
        "dataApuracao": row["draw_date"],
        "data_iso": row["draw_date_iso"],
        "dataProximoConcurso": row["next_draw_date"],
        "acumulado": bool(row["accumulated"]),
        "dezenas": json.loads(row["numbers_json"]),
        "dezenas_segundo_sorteio": json.loads(row["second_numbers_json"]),
        "trevos": json.loads(row["trevos_json"]),
        "extra_valor": row["extra_value"],
        "localSorteio": row["local_sorteio"],
        "nomeMunicipioUFSorteio": row["municipio_uf"],
        "valorEstimadoProximoConcurso": float(row["estimated_next_prize"] or 0.0),
        "valorArrecadado": float(row["total_collected"] or 0.0),
        "numeroConcursoAnterior": contest - 1 if contest > 1 else None,
        "numeroConcursoProximo": contest + 1,
        "winners_main": int(row["winners_main"] or 0),
        "prize_main": float(row["prize_main"] or 0.0),
        "listaRateioPremio": json.loads(row["rateio_json"]),
        "updated_at": int(row["updated_at"] or 0),
    }


def _draw_to_tuple(d: dict[str, Any], now: int) -> tuple[Any, ...]:
    return (
        d["modality"],
        int(d["numero"]),
        str(d.get("dataApuracao") or ""),
        str(d.get("data_iso") or ""),
        json.dumps(d.get("dezenas") or []),
        json.dumps(d.get("dezenas_segundo_sorteio") or []),
        json.dumps(d.get("trevos") or []),
        d.get("extra_valor"),
        1 if d.get("acumulado") else 0,
        float(d.get("valorEstimadoProximoConcurso") or 0.0),
        float(d.get("valorArrecadado") or 0.0),
        str(d.get("dataProximoConcurso") or ""),
        int(d.get("winners_main") or 0),
        float(d.get("prize_main") or 0.0),
        json.dumps(d.get("listaRateioPremio") or [], ensure_ascii=False),
        str(d.get("localSorteio") or ""),
        str(d.get("nomeMunicipioUFSorteio") or ""),
        now,
    )


_UPSERT_DRAW_SQL = """
INSERT INTO draws (
    modality, contest_number, draw_date, draw_date_iso,
    numbers_json, second_numbers_json, trevos_json, extra_value,
    accumulated, estimated_next_prize, total_collected, next_draw_date,
    winners_main, prize_main, rateio_json, local_sorteio, municipio_uf, updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(modality, contest_number) DO UPDATE SET
    draw_date = CASE WHEN excluded.draw_date != '' THEN excluded.draw_date ELSE draws.draw_date END,
    draw_date_iso = CASE WHEN excluded.draw_date_iso != '' THEN excluded.draw_date_iso ELSE draws.draw_date_iso END,
    numbers_json = excluded.numbers_json,
    second_numbers_json = excluded.second_numbers_json,
    trevos_json = excluded.trevos_json,
    extra_value = COALESCE(excluded.extra_value, draws.extra_value),
    accumulated = excluded.accumulated,
    estimated_next_prize = CASE WHEN excluded.estimated_next_prize > 0 THEN excluded.estimated_next_prize ELSE draws.estimated_next_prize END,
    total_collected = CASE WHEN excluded.total_collected > 0 THEN excluded.total_collected ELSE draws.total_collected END,
    next_draw_date = CASE WHEN excluded.next_draw_date != '' THEN excluded.next_draw_date ELSE draws.next_draw_date END,
    winners_main = excluded.winners_main,
    prize_main = excluded.prize_main,
    rateio_json = CASE WHEN excluded.rateio_json != '[]' THEN excluded.rateio_json ELSE draws.rateio_json END,
    local_sorteio = CASE WHEN excluded.local_sorteio != '' THEN excluded.local_sorteio ELSE draws.local_sorteio END,
    municipio_uf = CASE WHEN excluded.municipio_uf != '' THEN excluded.municipio_uf ELSE draws.municipio_uf END,
    updated_at = excluded.updated_at
"""


def upsert_draw(draw: dict[str, Any]) -> None:
    now = int(time.time())
    with _connect() as conn:
        conn.execute(_UPSERT_DRAW_SQL, _draw_to_tuple(draw, now))


def bulk_upsert_draws(modality: str, draws: list[dict[str, Any]]) -> int:
    if not draws:
        return 0
    now = int(time.time())
    rows = [_draw_to_tuple({**d, "modality": modality}, now) for d in draws if int(d.get("numero") or 0) > 0]
    if not rows:
        return 0
    with _connect() as conn:
        conn.executemany(_UPSERT_DRAW_SQL, rows)
    return len(rows)


def get_draw_from_db(modality: str, contest_number: int | None = None) -> dict[str, Any] | None:
    with _connect() as conn:
        if contest_number is None:
            row = conn.execute(
                "SELECT * FROM draws WHERE modality = ? ORDER BY contest_number DESC LIMIT 1",
                (modality,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM draws WHERE modality = ? AND contest_number = ?",
                (modality, contest_number),
            ).fetchone()
        return _row_to_draw(row) if row else None


def list_draws_from_db(
    modality: str,
    limit: int = 30,
    offset: int = 0,
    search: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    with _connect() as conn:
        where = "modality = ?"
        params: list[Any] = [modality]
        if search and search.strip():
            q = search.strip()
            if q.isdigit():
                where += " AND (contest_number = ? OR draw_date LIKE ?)"
                params.extend([int(q), f"%{q}%"])
            else:
                where += " AND (draw_date LIKE ? OR COALESCE(extra_value, '') LIKE ?)"
                params.extend([f"%{q}%", f"%{q}%"])

        total_row = conn.execute(f"SELECT COUNT(*) AS c FROM draws WHERE {where}", params).fetchone()
        total = int(total_row["c"]) if total_row else 0
        rows = conn.execute(
            f"SELECT * FROM draws WHERE {where} ORDER BY contest_number DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
        return [_row_to_draw(r) for r in rows], total


def get_all_draws_for_analytics(modality: str, limit: int | None = None) -> list[dict[str, Any]]:
    """Fast compact loader ordered contest_number DESC for statistics and all-time backtests."""
    with _connect() as conn:
        sql = (
            "SELECT contest_number, draw_date, draw_date_iso, numbers_json, "
            "second_numbers_json, trevos_json, extra_value, accumulated, "
            "estimated_next_prize, winners_main, prize_main, rateio_json "
            "FROM draws WHERE modality = ? ORDER BY contest_number DESC"
        )
        if limit is not None and limit > 0:
            sql += f" LIMIT {int(limit)}"
        rows = conn.execute(sql, (modality,)).fetchall()
        return [
            {
                "numero": int(r["contest_number"]),
                "dataApuracao": r["draw_date"],
                "data_iso": r["draw_date_iso"],
                "dezenas": json.loads(r["numbers_json"]),
                "dezenas_segundo_sorteio": json.loads(r["second_numbers_json"]),
                "trevos": json.loads(r["trevos_json"]),
                "extra_valor": r["extra_value"],
                "acumulado": bool(r["accumulated"]),
                "valorEstimadoProximoConcurso": float(r["estimated_next_prize"] or 0.0),
                "winners_main": int(r["winners_main"] or 0),
                "prize_main": float(r["prize_main"] or 0.0),
                "listaRateioPremio": json.loads(r["rateio_json"]),
            }
            for r in rows
        ]


def get_modality_draw_count(modality: str) -> tuple[int, int | None, int | None]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c, MIN(contest_number) AS min_c, MAX(contest_number) AS max_c FROM draws WHERE modality = ?",
            (modality,),
        ).fetchone()
        if not row:
            return 0, None, None
        return int(row["c"]), row["min_c"], row["max_c"]


def get_existing_contest_numbers(modality: str, min_c: int, max_c: int) -> set[int]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT contest_number FROM draws WHERE modality = ? AND contest_number BETWEEN ? AND ?",
            (modality, min_c, max_c),
        ).fetchall()
        return {int(r["contest_number"]) for r in rows}


def get_dashboard_latest_draws() -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT d.* FROM draws d
            INNER JOIN (
                SELECT modality, MAX(contest_number) AS max_c
                FROM draws
                GROUP BY modality
            ) m ON d.modality = m.modality AND d.contest_number = m.max_c
            """
        ).fetchall()
        for r in rows:
            result[r["modality"]] = _row_to_draw(r)
    return result


def update_sync_status(
    modality: str,
    *,
    status: str,
    total_draws: int | None = None,
    min_contest: int | None = None,
    max_contest: int | None = None,
    latest_remote_contest: int | None = None,
    source: str | None = None,
    last_error: str | None = None,
) -> None:
    now = int(time.time())
    with _connect() as conn:
        existing = conn.execute("SELECT * FROM sync_status WHERE modality = ?", (modality,)).fetchone()
        cur_total = total_draws if total_draws is not None else (existing["total_draws"] if existing else 0)
        cur_min = min_contest if min_contest is not None else (existing["min_contest"] if existing else None)
        cur_max = max_contest if max_contest is not None else (existing["max_contest"] if existing else None)
        cur_remote = (
            latest_remote_contest
            if latest_remote_contest is not None
            else (existing["latest_remote_contest"] if existing else None)
        )
        cur_source = source if source is not None else (existing["source"] if existing else "")
        synced_at = now if status == "ready" else (existing["last_synced_at"] if existing else 0)
        conn.execute(
            """
            INSERT INTO sync_status (
                modality, total_draws, min_contest, max_contest,
                latest_remote_contest, status, source, last_synced_at, last_error
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(modality) DO UPDATE SET
                total_draws = excluded.total_draws,
                min_contest = excluded.min_contest,
                max_contest = excluded.max_contest,
                latest_remote_contest = excluded.latest_remote_contest,
                status = excluded.status,
                source = excluded.source,
                last_synced_at = excluded.last_synced_at,
                last_error = excluded.last_error
            """,
            (modality, cur_total, cur_min, cur_max, cur_remote, status, cur_source, synced_at, last_error),
        )


def list_sync_status() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM sync_status").fetchall()
        by_mod = {r["modality"]: dict(r) for r in rows}
    out: list[dict[str, Any]] = []
    for mod_id, spec in MODALITIES.items():
        row = by_mod.get(mod_id)
        if row:
            out.append({**row, "name": spec.name})
        else:
            cnt, min_c, max_c = get_modality_draw_count(mod_id)
            out.append(
                {
                    "modality": mod_id,
                    "name": spec.name,
                    "total_draws": cnt,
                    "min_contest": min_c,
                    "max_contest": max_c,
                    "latest_remote_contest": None,
                    "status": "ready" if cnt > 0 else "idle",
                    "source": "",
                    "last_synced_at": 0,
                    "last_error": None,
                }
            )
    return out


# --- Backwards-compatible draw_cache helpers ---

def get_cached_draw(modality: str, contest_number: int | None = None, *, max_age_seconds: int = 300) -> dict[str, Any] | None:
    row = get_draw_from_db(modality, contest_number)
    if row:
        if contest_number is None and (int(time.time()) - int(row.get("updated_at") or 0)) > max_age_seconds:
            return None
        return row
    with _connect() as conn:
        if contest_number is None:
            c_row = conn.execute(
                """
                SELECT payload_json, updated_at FROM draw_cache
                WHERE modality = ? AND is_latest = 1
                ORDER BY contest_number DESC LIMIT 1
                """,
                (modality,),
            ).fetchone()
            if not c_row or (int(time.time()) - int(c_row["updated_at"])) > max_age_seconds:
                return None
            return json.loads(c_row["payload_json"])
        c_row = conn.execute(
            "SELECT payload_json FROM draw_cache WHERE modality = ? AND contest_number = ?",
            (modality, contest_number),
        ).fetchone()
        return json.loads(c_row["payload_json"]) if c_row else None


def get_any_latest_cached_draw(modality: str) -> dict[str, Any] | None:
    row = get_draw_from_db(modality, None)
    if row:
        return row
    with _connect() as conn:
        c_row = conn.execute(
            "SELECT payload_json FROM draw_cache WHERE modality = ? ORDER BY contest_number DESC LIMIT 1",
            (modality,),
        ).fetchone()
        return json.loads(c_row["payload_json"]) if c_row else None


def save_cached_draw(modality: str, contest_number: int, payload: dict[str, Any], *, is_latest: bool = False) -> None:
    upsert_draw(payload)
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
    draws, _ = list_draws_from_db(modality, limit=limit, offset=0)
    if draws:
        return draws
    with _connect() as conn:
        rows = conn.execute(
            "SELECT payload_json FROM draw_cache WHERE modality = ? ORDER BY contest_number DESC LIMIT ?",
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
