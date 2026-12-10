from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .analytics import (
    backtest_all_time,
    compute_full_analytics,
    get_cached_analytics,
    set_cached_analytics,
)
from .caixa_service import compute_stats, fetch_draw, fetch_recent_draws
from .db import (
    create_saved_game,
    delete_saved_game,
    get_all_draws_for_analytics,
    get_dashboard_latest_draws,
    get_draw_from_db,
    init_db,
    list_draws_from_db,
    list_saved_games,
    list_sync_status,
)
from .lotteries import (
    MODALITIES,
    bet_cost,
    check_single_game,
    generate_games,
    get_spec,
    normalize_numbers,
    normalize_trevos,
    probability_table,
    serialize_spec,
    simulate_draws,
)
from .optimizer import STRATEGIES, compute_opportunity_radar, generate_smart_strategy, score_game
from .seo import build_ads_txt, build_robots_txt, build_sitemap_xml, render_app_html, render_legal_page
from .sync_service import start_background_sync_loop, stop_background_sync_loop, sync_all_modalities, sync_modality

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.environ.get("DISABLE_BACKGROUND_SYNC") != "1":
        start_background_sync_loop()
    try:
        yield
    finally:
        await stop_background_sync_loop()


app = FastAPI(
    title="Loterias Caixa Pro — Estatísticas, Estratégias e Conferidor",
    version="2.0.0",
    lifespan=lifespan,
)


class GameInput(BaseModel):
    numbers: list[int]
    trevos: list[int] | None = None
    label: str | None = None


class CheckRequest(BaseModel):
    modality: str
    contest_number: int | None = None
    manual_drawn: list[int] | None = None
    manual_second_drawn: list[int] | None = None
    manual_trevos: list[int] | None = None
    games: list[GameInput] = Field(..., min_length=1, max_length=200)


class BacktestRequest(BaseModel):
    modality: str
    numbers: list[int]
    trevos: list[int] | None = None
    count: int = Field(default=15, ge=5, le=10000)
    window: str | None = None


class GenerateRequest(BaseModel):
    modality: str
    pick_count: int
    quantity: int = Field(default=5, ge=1, le=100)
    fixed_numbers: list[int] = Field(default_factory=list)
    excluded_numbers: list[int] = Field(default_factory=list)
    even_odd_balance: str = Field(default="any")
    low_high_balance: str = Field(default="any")
    use_hot_weights: bool = False
    wheeling: bool = False
    pool_numbers: list[int] = Field(default_factory=list)
    trevos_count: int = Field(default=2, ge=2, le=6)


class ScoreRequest(BaseModel):
    modality: str
    numbers: list[int]


class OptimizeRequest(BaseModel):
    modality: str
    strategy: str = Field(default="equilibrio_ouro")
    pick_count: int
    quantity: int = Field(default=5, ge=1, le=50)
    fixed_numbers: list[int] = Field(default_factory=list)
    excluded_numbers: list[int] = Field(default_factory=list)
    pool_numbers: list[int] = Field(default_factory=list)
    trevos_count: int = Field(default=2, ge=2, le=6)


class SimulateRequest(BaseModel):
    modality: str
    numbers: list[int]
    trevos: list[int] | None = None
    iterations: int = Field(default=2000, ge=10, le=50000)


class SaveGameRequest(BaseModel):
    modality: str
    label: str = ""
    numbers: list[int]
    trevos: list[int] = Field(default_factory=list)


def _parse_window(window: str) -> tuple[str, int | None]:
    w = (window or "all").strip().lower()
    if w in ("all", "toda", "full"):
        return "all", None
    if w.isdigit():
        val = max(5, min(10000, int(w)))
        return str(val), val
    raise ValueError("Parâmetro 'window' inválido. Use 'all' ou um número (ex: 25, 50, 100, 250).")


async def _load_analytics_and_draws(modality: str, window: str = "all") -> tuple[Any, dict[str, Any], list[dict[str, Any]]]:
    spec = get_spec(modality)
    win_label, limit = _parse_window(window)

    draws = get_all_draws_for_analytics(spec.id, limit=limit)
    if not draws:
        draws = await fetch_recent_draws(spec.id, min(30, limit or 30))

    cached = get_cached_analytics(spec.id, win_label)
    if cached and cached.get("sample_size") == len(draws) and cached.get("latest_contest") == (draws[0]["numero"] if draws else None):
        return spec, cached, draws

    computed = compute_full_analytics(spec, draws, window_label=win_label)
    set_cached_analytics(spec.id, win_label, computed)
    return spec, computed, draws


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/modalities")
def list_modalities() -> dict[str, Any]:
    return {"modalities": [serialize_spec(spec) for spec in MODALITIES.values()]}


@app.get("/api/sync/status")
def get_sync_status() -> dict[str, Any]:
    statuses = list_sync_status()
    total_draws = sum(int(s.get("total_draws") or 0) for s in statuses)
    return {"total_draws": total_draws, "modalities": statuses}


@app.post("/api/sync/trigger")
async def trigger_sync(
    modality: str | None = Query(default=None),
    force_full: bool = Query(default=False),
) -> dict[str, Any]:
    try:
        if modality:
            spec = get_spec(modality)
            asyncio.create_task(sync_modality(spec.id, force_full=force_full))
            return {"started": True, "scope": spec.id}
        asyncio.create_task(sync_all_modalities(force_full=force_full))
        return {"started": True, "scope": "all"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/dashboard")
def get_dashboard() -> dict[str, Any]:
    latest = get_dashboard_latest_draws()
    statuses = list_sync_status()
    radar = compute_opportunity_radar(latest)
    return {
        "modalities": [serialize_spec(s) for s in MODALITIES.values()],
        "latest_draws": latest,
        "sync_status": statuses,
        "total_draws": sum(int(s.get("total_draws") or 0) for s in statuses),
        "radar": radar,
        "strategies": list(STRATEGIES.values()),
    }


@app.get("/api/radar")
def get_radar() -> dict[str, Any]:
    latest = get_dashboard_latest_draws()
    return {
        "radar": compute_opportunity_radar(latest),
        "strategies": list(STRATEGIES.values()),
    }


@app.get("/api/history/{modality}")
async def get_history(
    modality: str,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    search: str | None = Query(default=None),
) -> dict[str, Any]:
    try:
        spec = get_spec(modality)
        draws, total = list_draws_from_db(spec.id, limit=limit, offset=offset, search=search)
        if total == 0 and offset == 0 and not search:
            draws = await fetch_recent_draws(spec.id, min(15, limit))
            total = len(draws)
        return {
            "modality": spec.id,
            "total": total,
            "limit": limit,
            "offset": offset,
            "draws": draws,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/analytics/{modality}")
async def get_analytics(
    modality: str,
    window: str = Query(default="all"),
) -> dict[str, Any]:
    try:
        _spec, analytics, _draws = await _load_analytics_and_draws(modality, window)
        return analytics
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/results/{modality}")
async def get_result(modality: str, contest: int | None = Query(default=None, ge=1)) -> dict[str, Any]:
    try:
        get_spec(modality)
        return await fetch_draw(modality, contest)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/results/{modality}/recent")
async def get_recent_results(modality: str, count: int = Query(default=15, ge=1, le=100)) -> dict[str, Any]:
    try:
        spec = get_spec(modality)
        draws = await fetch_recent_draws(modality, count)
        stats = compute_stats(spec, draws)
        return {"draws": draws, "stats": stats}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/check")
async def check_games(req: CheckRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        draw_info: dict[str, Any] | None = None
        if req.manual_drawn:
            drawn = normalize_numbers(spec, req.manual_drawn)
            if spec.draw_type != "tickets" and len(drawn) != spec.draw_count:
                raise ValueError(
                    f"Para {spec.name}, informe exatamente {spec.draw_count} dezenas sorteadas."
                )
            second_drawn = (
                normalize_numbers(spec, req.manual_second_drawn) if req.manual_second_drawn else None
            )
            drawn_trevos = normalize_trevos(spec, req.manual_trevos) if req.manual_trevos else []
            rateio = None
            draw_info = {
                "source": "manual",
                "numero": None,
                "dataApuracao": "Simulação Manual",
                "dezenas": drawn,
                "dezenas_segundo_sorteio": second_drawn or [],
                "trevos": drawn_trevos,
                "extra_valor": None,
                "listaRateioPremio": [],
            }
        else:
            draw_info = await fetch_draw(spec.id, req.contest_number)
            drawn = draw_info["dezenas"]
            second_drawn = draw_info.get("dezenas_segundo_sorteio") or None
            drawn_trevos = draw_info.get("trevos") or []
            rateio = draw_info.get("listaRateioPremio") or []

        checked: list[dict[str, Any]] = []
        total_prize = 0.0
        winners_count = 0
        for idx, g in enumerate(req.games, start=1):
            res = check_single_game(
                spec,
                g.numbers,
                drawn,
                second_drawn_numbers=second_drawn,
                bet_trevos=g.trevos,
                drawn_trevos=drawn_trevos,
                rateio=rateio,
            )
            res["index"] = idx
            res["label"] = g.label or f"Jogo {idx}"
            if res["is_winner"]:
                winners_count += 1
            total_prize += res["estimated_prize"]
            checked.append(res)

        return {
            "draw": draw_info,
            "summary": {
                "total_games": len(checked),
                "winners_count": winners_count,
                "total_estimated_prize": round(total_prize, 2),
            },
            "results": checked,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/backtest")
async def backtest_game(req: BacktestRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        if req.window == "all":
            draws = get_all_draws_for_analytics(spec.id, limit=None)
            if not draws:
                draws = await fetch_recent_draws(spec.id, 30)
            return backtest_all_time(spec, req.numbers, draws, bet_trevos=req.trevos)

        limit = req.count
        if req.window and req.window.isdigit():
            limit = max(5, min(10000, int(req.window)))

        draws = get_all_draws_for_analytics(spec.id, limit=limit)
        if len(draws) < min(limit, 15):
            draws = await fetch_recent_draws(spec.id, min(100, limit))
        return backtest_all_time(spec, req.numbers, draws[:limit], bet_trevos=req.trevos)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/score")
async def score_combination(req: ScoreRequest) -> dict[str, Any]:
    try:
        spec, analytics, draws = await _load_analytics_and_draws(req.modality, "all")
        latest = draws[0] if draws else get_draw_from_db(spec.id, None)
        return score_game(spec, req.numbers, analytics, latest_draw=latest, all_draws=draws)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/optimize")
async def optimize_games(req: OptimizeRequest) -> dict[str, Any]:
    try:
        spec, analytics, draws = await _load_analytics_and_draws(req.modality, "all")
        latest = draws[0] if draws else get_draw_from_db(spec.id, None)
        return generate_smart_strategy(
            spec,
            strategy=req.strategy,
            pick_count=req.pick_count,
            quantity=req.quantity,
            analytics=analytics,
            latest_draw=latest,
            all_draws=draws,
            fixed_numbers=req.fixed_numbers,
            excluded_numbers=req.excluded_numbers,
            pool_numbers=req.pool_numbers,
            trevos_count=req.trevos_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/generate")
async def generate(req: GenerateRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        weights: dict[int, float] | None = None
        if req.use_hot_weights:
            draws = get_all_draws_for_analytics(spec.id, limit=100)
            if not draws:
                draws = await fetch_recent_draws(spec.id, 15)
            stats = compute_stats(spec, draws)
            weights = {item["number"]: 1.0 + item["count"] * 0.6 for item in stats["frequencies"]}

        games = generate_games(
            spec,
            pick_count=req.pick_count,
            quantity=req.quantity,
            fixed_numbers=req.fixed_numbers,
            excluded_numbers=req.excluded_numbers,
            even_odd_balance=req.even_odd_balance,
            low_high_balance=req.low_high_balance,
            weights=weights,
            wheeling=req.wheeling,
            pool_numbers=req.pool_numbers,
            trevos_count=req.trevos_count,
        )
        total_cost = round(sum(g["cost"] for g in games), 2)
        return {
            "modality": spec.id,
            "quantity": len(games),
            "total_cost": total_cost,
            "games": games,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulate")
def simulate(req: SimulateRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        sim = simulate_draws(
            spec,
            bet_numbers=req.numbers,
            iterations=req.iterations,
            bet_trevos=req.trevos,
        )
        probs = probability_table(
            spec,
            len(sim["bet_numbers"]),
            len(req.trevos) if req.trevos else 2,
        )
        sim["probabilities"] = probs
        return sim
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/probabilities/{modality}")
def get_probabilities(
    modality: str,
    pick: int | None = Query(default=None, ge=1),
    trevos: int = Query(default=2, ge=2, le=6),
) -> dict[str, Any]:
    try:
        spec = get_spec(modality)
        pick_n = pick if pick is not None else spec.min_pick
        cost = bet_cost(spec, pick_n, trevos)
        rows = probability_table(spec, pick_n, trevos)
        return {"modality": spec.id, "pick_count": pick_n, "cost": cost, "probabilities": rows}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/games")
def get_saved_games(modality: str | None = Query(default=None)) -> dict[str, Any]:
    try:
        if modality:
            get_spec(modality)
        return {"games": list_saved_games(modality)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/games")
def save_game(req: SaveGameRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        nums = normalize_numbers(spec, req.numbers)
        if spec.draw_type != "tickets" and (len(nums) < spec.min_pick or len(nums) > spec.max_pick):
            raise ValueError(
                f"Quantidade de dezenas ({len(nums)}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})."
            )
        trevos = normalize_trevos(spec, req.trevos)
        created = create_saved_game(spec.id, req.label, nums, trevos)
        return {"game": created}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/games/{game_id}")
def remove_game(game_id: int) -> dict[str, bool]:
    deleted = delete_saved_game(game_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Jogo não encontrado.")
    return {"deleted": True}


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/favicon.svg", include_in_schema=False)
@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "favicon.svg"), media_type="image/svg+xml")


@app.get("/robots.txt", include_in_schema=False)
def serve_robots() -> PlainTextResponse:
    return PlainTextResponse(build_robots_txt())


@app.get("/sitemap.xml", include_in_schema=False)
def serve_sitemap() -> Response:
    return Response(content=build_sitemap_xml(), media_type="application/xml")


@app.get("/ads.txt", include_in_schema=False)
def serve_ads_txt() -> PlainTextResponse:
    return PlainTextResponse(build_ads_txt())


@app.get("/sobre", include_in_schema=False)
def serve_sobre() -> HTMLResponse:
    return HTMLResponse(render_legal_page("sobre"))


@app.get("/privacidade", include_in_schema=False)
def serve_privacidade() -> HTMLResponse:
    return HTMLResponse(render_legal_page("privacidade"))


@app.get("/termos", include_in_schema=False)
def serve_termos() -> HTMLResponse:
    return HTMLResponse(render_legal_page("termos"))


@app.get("/jogo-responsavel", include_in_schema=False)
def serve_jogo_responsavel() -> HTMLResponse:
    return HTMLResponse(render_legal_page("jogo-responsavel"))


@app.get("/loteria/{modality}", include_in_schema=False)
def serve_modality_page(modality: str) -> HTMLResponse:
    try:
        spec = get_spec(modality)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Loteria não encontrada.") from exc
    return HTMLResponse(render_app_html(STATIC_DIR, spec.id))


@app.get("/", include_in_schema=False)
def serve_index() -> HTMLResponse:
    return HTMLResponse(render_app_html(STATIC_DIR, None))
