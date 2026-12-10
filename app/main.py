from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .caixa_service import compute_stats, fetch_draw, fetch_recent_draws
from .db import create_saved_game, delete_saved_game, init_db, list_saved_games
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

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Loterias Caixa — Conferidor, Gerador e Simulador",
    version="1.0.0",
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
    count: int = Field(default=15, ge=5, le=30)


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


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/modalities")
def list_modalities() -> dict[str, Any]:
    return {"modalities": [serialize_spec(spec) for spec in MODALITIES.values()]}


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
async def get_recent_results(modality: str, count: int = Query(default=15, ge=1, le=30)) -> dict[str, Any]:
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
            if len(drawn) != spec.draw_count:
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
        bet = normalize_numbers(spec, req.numbers)
        if len(bet) < spec.min_pick or len(bet) > spec.max_pick:
            raise ValueError(
                f"Quantidade de dezenas ({len(bet)}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})."
            )
        draws = await fetch_recent_draws(spec.id, req.count)
        history: list[dict[str, Any]] = []
        wins = 0
        total_prize = 0.0
        best_hits = 0
        for d in draws:
            res = check_single_game(
                spec,
                bet,
                d["dezenas"],
                second_drawn_numbers=d.get("dezenas_segundo_sorteio") or None,
                bet_trevos=req.trevos,
                drawn_trevos=d.get("trevos") or [],
                rateio=d.get("listaRateioPremio") or [],
            )
            if res["hits"] > best_hits:
                best_hits = res["hits"]
            if res["is_winner"]:
                wins += 1
                total_prize += res["estimated_prize"]
            history.append(
                {
                    "contest": d["numero"],
                    "date": d["dataApuracao"],
                    "drawn": d["dezenas"],
                    "hits": res["hits"],
                    "matched": res["matched"],
                    "is_winner": res["is_winner"],
                    "awarded_tiers": res["awarded_tiers"],
                    "estimated_prize": res["estimated_prize"],
                }
            )
        return {
            "modality": spec.id,
            "contests_checked": len(history),
            "wins": wins,
            "best_hits": best_hits,
            "total_estimated_prize": round(total_prize, 2),
            "history": history,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/generate")
async def generate(req: GenerateRequest) -> dict[str, Any]:
    try:
        spec = get_spec(req.modality)
        weights: dict[int, float] | None = None
        if req.use_hot_weights:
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
        if len(nums) < spec.min_pick or len(nums) > spec.max_pick:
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


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))
