from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .db import (
    get_any_latest_cached_draw,
    get_cached_draw,
    get_draw_from_db,
    list_cached_draws,
    save_cached_draw,
)
from .lotteries import ModalitySpec, get_spec

CAIXA_BASE = "https://servicebus2.caixa.gov.br/portaldeloterias/api"
FALLBACK_BASE = "https://api.guidi.dev.br/loteria"
BULK_BASE = "https://loteriascaixa-api.herokuapp.com/api"

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LoteriasCartaoIn/2.0)",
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


def _br_date_to_iso(date_str: str | None) -> str:
    if not date_str:
        return ""
    parts = date_str.strip().split("/")
    if len(parts) == 3 and len(parts[2]) == 4:
        d, m, y = parts
        return f"{y}-{m.zfill(2)}-{d.zfill(2)}"
    return ""


def normalize_draw_payload(spec: ModalitySpec, raw: dict[str, Any]) -> dict[str, Any]:
    numero = int(raw.get("numero") or raw.get("concurso") or 0)
    data_apuracao = _clean_text(raw.get("dataApuracao") or raw.get("data")) or ""
    data_iso = _br_date_to_iso(data_apuracao)
    data_prox = _clean_text(raw.get("dataProximoConcurso")) or ""

    dezenas = _parse_int_list(raw.get("listaDezenas") or raw.get("dezenas"))
    dezenas2 = _parse_int_list(raw.get("listaDezenasSegundoSorteio") or raw.get("dezenasSegundoSorteio"))
    if spec.has_second_draw and not dezenas2 and len(dezenas) >= spec.draw_count * 2:
        dezenas2 = dezenas[spec.draw_count : spec.draw_count * 2]
        dezenas = dezenas[: spec.draw_count]

    trevos = _parse_int_list(raw.get("trevosSorteados") or raw.get("trevos"))

    raw_rateio = raw.get("listaRateioPremio") or raw.get("premiacoes") or []
    clean_rateio: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_rateio, start=1):
        if not isinstance(item, dict):
            continue
        faixa = item.get("faixa") or idx
        desc = _clean_text(item.get("descricaoFaixa") or item.get("descricao")) or ""
        ganhadores = int(item.get("numeroDeGanhadores") if item.get("numeroDeGanhadores") is not None else (item.get("ganhadores") or 0))
        valor = float(item.get("valorPremio") or 0.0)
        clean_rateio.append(
            {
                "faixa": faixa,
                "descricaoFaixa": desc,
                "numeroDeGanhadores": ganhadores,
                "valorPremio": valor,
            }
        )

    winners_main = 0
    prize_main = 0.0
    if clean_rateio:
        faixa1 = next((r for r in clean_rateio if r.get("faixa") == 1), clean_rateio[0])
        winners_main = int(faixa1.get("numeroDeGanhadores") or 0)
        prize_main = float(faixa1.get("valorPremio") or 0.0)

    extra_val = _clean_text(
        raw.get("nomeTimeCoracaoMesSorte") or raw.get("timeCoracao") or raw.get("mesSorte")
    )

    acumulado = bool(
        raw.get("acumulado") if "acumulado" in raw else raw.get("acumulou", False)
    )

    prox_num = raw.get("numeroConcursoProximo")
    if prox_num is None and isinstance(raw.get("proximoConcurso"), int):
        prox_num = raw.get("proximoConcurso")

    return {
        "modality": spec.id,
        "modality_name": spec.name,
        "numero": numero,
        "dataApuracao": data_apuracao,
        "data_iso": data_iso,
        "dataProximoConcurso": data_prox,
        "acumulado": acumulado,
        "dezenas": dezenas,
        "dezenas_segundo_sorteio": dezenas2,
        "trevos": trevos,
        "extra_valor": extra_val,
        "localSorteio": _clean_text(raw.get("localSorteio") or raw.get("local")) or "",
        "nomeMunicipioUFSorteio": _clean_text(raw.get("nomeMunicipioUFSorteio")) or "",
        "valorEstimadoProximoConcurso": float(raw.get("valorEstimadoProximoConcurso") or 0.0),
        "valorArrecadado": float(raw.get("valorArrecadado") or 0.0),
        "numeroConcursoAnterior": raw.get("numeroConcursoAnterior") or (numero - 1 if numero > 1 else None),
        "numeroConcursoProximo": prox_num or (numero + 1 if numero > 0 else None),
        "winners_main": winners_main,
        "prize_main": prize_main,
        "listaRateioPremio": clean_rateio,
    }


async def fetch_remote_json(url: str, *, timeout: float = 12.0) -> Any | None:
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=_HEADERS) as client:
        resp = await client.get(url)
        if resp.status_code != 200:
            return None
        return resp.json()


async def fetch_official_or_fallback(spec: ModalitySpec, contest_number: int | None = None) -> dict[str, Any] | None:
    suffix = f"/{contest_number}" if contest_number is not None else ""
    urls = [
        f"{CAIXA_BASE}/{spec.api_slug}{suffix}",
        f"{FALLBACK_BASE}/{spec.api_slug}{suffix if contest_number is not None else '/ultimo'}",
        f"{BULK_BASE}/{spec.api_slug}{suffix if contest_number is not None else '/latest'}",
    ]
    for url in urls:
        try:
            data = await fetch_remote_json(url, timeout=10.0)
            if isinstance(data, dict) and (data.get("numero") or data.get("concurso")):
                return data
        except Exception:
            continue
    return None


async def fetch_draw(modality: str, contest_number: int | None = None) -> dict[str, Any]:
    spec = get_spec(modality)
    if contest_number is not None:
        db_row = get_draw_from_db(spec.id, contest_number)
        if db_row:
            return db_row
    else:
        cached = get_cached_draw(spec.id, None, max_age_seconds=300)
        if cached:
            return cached

    raw = await fetch_official_or_fallback(spec, contest_number)
    if not raw:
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
    count = max(1, min(100, count))
    db_rows = list_cached_draws(spec.id, count)
    if len(db_rows) >= count:
        return db_rows[:count]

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
    freq: dict[int, int] = {n: 0 for n in range(spec.min_num, spec.max_num + 1)} if spec.draw_type != "tickets" else {}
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
        for n in sorted(freq.keys())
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
