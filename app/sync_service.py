from __future__ import annotations

import asyncio
import logging
from typing import Any

from .caixa_service import (
    BULK_BASE,
    fetch_official_or_fallback,
    fetch_remote_json,
    normalize_draw_payload,
)
from .db import (
    bulk_upsert_draws,
    get_existing_contest_numbers,
    get_modality_draw_count,
    update_sync_status,
    upsert_draw,
)
from .lotteries import MODALITIES, get_spec

logger = logging.getLogger(__name__)

_MODALITY_LOCKS: dict[str, asyncio.Lock] = {}
_BG_TASK: asyncio.Task[None] | None = None


def _get_lock(modality: str) -> asyncio.Lock:
    if modality not in _MODALITY_LOCKS:
        _MODALITY_LOCKS[modality] = asyncio.Lock()
    return _MODALITY_LOCKS[modality]


def _invalidate_cache(modality: str) -> None:
    try:
        from .analytics import invalidate_analytics_cache

        invalidate_analytics_cache(modality)
    except Exception:
        pass


async def sync_modality(modality: str, *, force_full: bool = False) -> dict[str, Any]:
    spec = get_spec(modality)
    lock = _get_lock(spec.id)
    if lock.locked():
        cnt, min_c, max_c = get_modality_draw_count(spec.id)
        return {"modality": spec.id, "status": "syncing", "total_draws": cnt, "min_contest": min_c, "max_contest": max_c}

    async with lock:
        cnt, min_c, max_c = get_modality_draw_count(spec.id)
        update_sync_status(
            spec.id,
            status="syncing",
            total_draws=cnt,
            min_contest=min_c,
            max_contest=max_c,
        )
        source_used = "caixa"
        try:
            latest_raw = await fetch_official_or_fallback(spec, None)
            if not latest_raw:
                raise RuntimeError(f"Sem resposta remota para {spec.name}")

            latest_norm = normalize_draw_payload(spec, latest_raw)
            latest_num = int(latest_norm["numero"])

            need_bulk = force_full or (latest_num > 0 and cnt < max(10, int(latest_num * 0.85)))
            if need_bulk:
                try:
                    bulk_data = await fetch_remote_json(f"{BULK_BASE}/{spec.api_slug}", timeout=60.0)
                    if isinstance(bulk_data, list) and bulk_data:
                        normalized_batch: list[dict[str, Any]] = []
                        for item in bulk_data:
                            if not isinstance(item, dict):
                                continue
                            norm_item = normalize_draw_payload(spec, item)
                            if norm_item["numero"] > 0:
                                normalized_batch.append(norm_item)
                        if normalized_batch:
                            bulk_upsert_draws(spec.id, normalized_batch)
                            source_used = "bulk+caixa"
                except Exception as bulk_exc:
                    logger.warning("Bulk sync warning for %s: %s", spec.id, bulk_exc)

            # Fill any missing recent contests (up to 40) from official Caixa/fallback
            if latest_num > 0:
                recent_start = max(1, latest_num - 39)
                existing_recent = get_existing_contest_numbers(spec.id, recent_start, latest_num)
                missing_nums = [n for n in range(recent_start, latest_num) if n not in existing_recent]

                # Also if bulk failed completely and DB is still empty, backfill last 30 contests
                if not missing_nums and cnt == 0:
                    missing_nums = list(range(max(1, latest_num - 29), latest_num))

                if missing_nums:
                    sem = asyncio.Semaphore(4)
                    fetched_missing: list[dict[str, Any]] = []

                    async def _fetch_one(c_num: int) -> None:
                        async with sem:
                            raw_item = await fetch_official_or_fallback(spec, c_num)
                            if raw_item:
                                norm_item = normalize_draw_payload(spec, raw_item)
                                if norm_item["numero"] > 0:
                                    fetched_missing.append(norm_item)

                    await asyncio.gather(*[_fetch_one(n) for n in missing_nums[:40]])
                    if fetched_missing:
                        bulk_upsert_draws(spec.id, fetched_missing)

            # Always upsert official latest so jackpot / rateio stays current
            if latest_num > 0:
                upsert_draw(latest_norm)

            cnt, min_c, max_c = get_modality_draw_count(spec.id)
            update_sync_status(
                spec.id,
                status="ready",
                total_draws=cnt,
                min_contest=min_c,
                max_contest=max_c,
                latest_remote_contest=latest_num,
                source=source_used,
                last_error=None,
            )
            _invalidate_cache(spec.id)
            return {
                "modality": spec.id,
                "status": "ready",
                "total_draws": cnt,
                "min_contest": min_c,
                "max_contest": max_c,
                "latest_remote_contest": latest_num,
                "source": source_used,
            }
        except Exception as exc:
            logger.exception("Sync failed for %s", spec.id)
            cnt, min_c, max_c = get_modality_draw_count(spec.id)
            update_sync_status(
                spec.id,
                status="error",
                total_draws=cnt,
                min_contest=min_c,
                max_contest=max_c,
                last_error=str(exc)[:240],
            )
            return {
                "modality": spec.id,
                "status": "error",
                "total_draws": cnt,
                "error": str(exc),
            }


async def sync_all_modalities(*, force_full: bool = False) -> list[dict[str, Any]]:
    sem = asyncio.Semaphore(2)

    async def _run(mod_id: str) -> dict[str, Any]:
        async with sem:
            return await sync_modality(mod_id, force_full=force_full)

    return await asyncio.gather(*[_run(m) for m in MODALITIES.keys()])


async def _background_loop() -> None:
    try:
        await asyncio.sleep(2)
        await sync_all_modalities(force_full=False)
        while True:
            await asyncio.sleep(1800)
            await sync_all_modalities(force_full=False)
    except asyncio.CancelledError:
        return


def start_background_sync_loop() -> None:
    global _BG_TASK
    if _BG_TASK is None or _BG_TASK.done():
        _BG_TASK = asyncio.create_task(_background_loop())


async def stop_background_sync_loop() -> None:
    global _BG_TASK
    if _BG_TASK is not None and not _BG_TASK.done():
        _BG_TASK.cancel()
        try:
            await _BG_TASK
        except asyncio.CancelledError:
            pass
    _BG_TASK = None
