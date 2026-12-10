from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .db import (
    get_any_latest_cached_draw,
    get_cached_draw,
    list_cached_draws,
    save_cached_draw,
)
from .lotteries import ModalitySpec, get_spec

CAIXA_BASE = "https://servicebus2.caixa.gov.br/portaldeloterias/api"
FALLBACK_BASE = "https://api.guidi.dev.br/loteria"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LoteriasCartaoIn/1.0)",
    "Accept": "application/json",
}


def _clean_text(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).replace("\x00", "").strip()
    return s or None


def _parse_int_list(raw: Any) -> list[int]:
    if not raw:
        return []
    out: list[int] = []
    for item in raw:
        try:
            out.append(int(str(item).strip()))
        except (TypeError, ValueError):
            continue
    return out


def normalize_draw_payload(spec: ModalitySpec, raw: dict[str, Any]) -> dict[str, Any]:
    dezenas = _parse_int_list(raw.get("listaDezenas") or raw.get("dezenas"))
    dezenas2 = _parse_int_list(raw.get("listaDezenasSegundoSorteio"))
    trevos = _parse_int_list(raw.get("trevosSorteados"))
    rateio = raw.get("listaRateioPremio") or []

    clean_rateio = [
        {
            "faixa": item.get("faixa"),
            "descricaoFaixa": _clean_text(item.get("descricaoFaixa")) or "",
            "numeroDeGanhadores": int(item.get("numeroDeGanhadores") or 0),
            "valorPremio": float(item.get("valorPremio") or 0.0),
        }
        for item in rateio
        if isinstance(item, dict)
    ]

    return {
        "modality": spec.id,
        "modality_name": spec.name,
        "numero": int(raw.get("numero") or 0),
        "dataApuracao": _clean_text(raw.get("dataApuracao")) or "",
        "dataProximoConcurso": _clean_text(raw.get("dataProximoConcurso")) or "",
        "acumulado": bool(raw.get("acumulado", False)),
        "dezenas": dezenas,
        "dezenas_segundo_sorteio": dezenas2,
        "trevos": trevos,
        "extra_valor": _clean_text(raw.get("nomeTimeCoracaoMesSorte")),
        "localSorteio": _clean_text(raw.get("localSorteio")) or "",
        "nomeMunicipioUFSorteio": _clean_text(raw.get("nomeMunicipioUFSorteio")) or "",
        "valorEstimadoProximoConcurso": float(raw.get("valorEstimadoProximoConcurso") or 0.0),
        "valorArrecadado": float(raw.get("valorArrecadado") or 0.0),
        "numeroConcursoAnterior": raw.get("numeroConcursoAnterior"),
        "numeroConcursoProximo": raw.get("numeroConcursoProximo"),
        "listaRateioPremio": clean_rateio,
    }


async def _fetch_remote(url: str) -> dict[str, Any] | None:
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=_HEADERS) as client:
        resp = await client.get(url)
        if resp.status_code != 200:
            return None
        data = resp.json()
        return data if isinstance(data, dict) else None


async def fetch_draw(modality: str, contest_number: int | None = None) -> dict[str, Any]:
    spec = get_spec(modality)
    cached = get_cached_draw(spec.id, contest_number)
    if cached:
        return cached

    suffix = f"/{contest_number}" if contest_number is not None else ""
    raw: dict[str, Any] | None = None
    try:
        raw = await _fetch_remote(f"{CAIXA_BASE}/{spec.api_slug}{suffix}")
    except Exception:
        raw = None

    if not raw or not raw.get("numero"):
        try:
            fb_suffix = f"/{contest_number}" if contest_number is not None else "/ultimo"
            raw = await _fetch_remote(f"{FALLBACK_BASE}/{spec.api_slug}{fb_suffix}")
        except Exception:
            raw = None

    if not raw or not raw.get("numero"):
        stale = get_any_latest_cached_draw(spec.id) if contest_number is None else None
        if stale:
            return stale
        raise RuntimeError(f"Não foi possível obter o concurso para {spec.name} no momento.")

    normalized = normalize_draw_payload(spec, raw)
    if normalized["numero"] > 0:
        save_cached_draw(
            spec.id,
            normalized["numero"],
            normalized,
            is_latest=(contest_number is None),
        )
    return normalized


async def fetch_recent_draws(modality: str, count: int = 15) -> list[dict[str, Any]]:
    spec = get_spec(modality)
    count = max(1, min(30, count))
    latest = await fetch_draw(spec.id, None)
    latest_num = int(latest["numero"])

    target_nums = [n for n in range(latest_num, max(0, latest_num - count), -1) if n > 0]
    results_by_num: dict[int, dict[str, Any]] = {latest_num: latest}

    missing: list[int] = []
    for n in target_nums:
        if n in results_by_num:
            continue
        c = get_cached_draw(spec.id, n)
        if c:
            results_by_num[n] = c
        else:
            missing.append(n)

    if missing:
        sem = asyncio.Semaphore(5)

        async def _load(num: int) -> None:
            async with sem:
                try:
                    d = await fetch_draw(spec.id, num)
                    results_by_num[num] = d
                except Exception:
                    pass

        await asyncio.gather(*[_load(n) for n in missing])

    ordered = [results_by_num[n] for n in target_nums if n in results_by_num]
    if not ordered:
        return list_cached_draws(spec.id, count)
    return ordered


def compute_stats(spec: ModalitySpec, draws: list[dict[str, Any]]) -> dict[str, Any]:
    freq: dict[int, int] = {n: 0 for n in range(spec.min_num, spec.max_num + 1)}
    last_seen_idx: dict[int, int] = {}

    for idx, d in enumerate(draws):
        for n in d.get("dezenas", []):
            if n in freq:
                freq[n] += 1
                if n not in last_seen_idx:
                    last_seen_idx[n] = idx

    ranking = [
        {
            "number": n,
            "count": freq[n],
            "delay": last_seen_idx.get(n, len(draws)),
        }
        for n in range(spec.min_num, spec.max_num + 1)
    ]
    hottest = sorted(ranking, key=lambda r: (-r["count"], r["number"]))[:10]
    most_delayed = sorted(ranking, key=lambda r: (-r["delay"], r["number"]))[:10]

    return {
        "modality": spec.id,
        "sample_size": len(draws),
        "latest_contest": draws[0]["numero"] if draws else None,
        "hottest": hottest,
        "most_delayed": most_delayed,
        "frequencies": ranking,
    }
