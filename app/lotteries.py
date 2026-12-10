from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

_RNG = random.SystemRandom()


@dataclass(frozen=True)
class ModalitySpec:
    id: str
    name: str
    api_slug: str
    color: str
    min_num: int
    max_num: int
    draw_count: int
    min_pick: int
    max_pick: int
    base_price: float
    prize_hits: tuple[int, ...]
    zero_pad: int = 2
    has_second_draw: bool = False
    trevos_pick: int = 0
    trevos_max: int = 0
    extra_label: str | None = None
    tier_labels: dict[int, str] = field(default_factory=dict)


MODALITIES: dict[str, ModalitySpec] = {
    "megasena": ModalitySpec(
        id="megasena",
        name="Mega-Sena",
        api_slug="megasena",
        color="#209869",
        min_num=1,
        max_num=60,
        draw_count=6,
        min_pick=6,
        max_pick=20,
        base_price=6.00,
        prize_hits=(6, 5, 4),
        tier_labels={6: "Sena (6 acertos)", 5: "Quina (5 acertos)", 4: "Quadra (4 acertos)"},
    ),
    "lotofacil": ModalitySpec(
        id="lotofacil",
        name="Lotofácil",
        api_slug="lotofacil",
        color="#930089",
        min_num=1,
        max_num=25,
        draw_count=15,
        min_pick=15,
        max_pick=20,
        base_price=3.50,
        prize_hits=(15, 14, 13, 12, 11),
        tier_labels={
            15: "15 acertos",
            14: "14 acertos",
            13: "13 acertos",
            12: "12 acertos",
            11: "11 acertos",
        },
    ),
    "quina": ModalitySpec(
        id="quina",
        name="Quina",
        api_slug="quina",
        color="#260085",
        min_num=1,
        max_num=80,
        draw_count=5,
        min_pick=5,
        max_pick=15,
        base_price=3.00,
        prize_hits=(5, 4, 3, 2),
        tier_labels={
            5: "Quina (5 acertos)",
            4: "Quadra (4 acertos)",
            3: "Terno (3 acertos)",
            2: "Duque (2 acertos)",
        },
    ),
    "lotomania": ModalitySpec(
        id="lotomania",
        name="Lotomania",
        api_slug="lotomania",
        color="#F78100",
        min_num=0,
        max_num=99,
        draw_count=20,
        min_pick=50,
        max_pick=50,
        base_price=3.00,
        prize_hits=(20, 19, 18, 17, 16, 15, 0),
        tier_labels={
            20: "20 acertos",
            19: "19 acertos",
            18: "18 acertos",
            17: "17 acertos",
            16: "16 acertos",
            15: "15 acertos",
            0: "0 acertos",
        },
    ),
    "timemania": ModalitySpec(
        id="timemania",
        name="Timemania",
        api_slug="timemania",
        color="#00FF48",
        min_num=1,
        max_num=80,
        draw_count=7,
        min_pick=10,
        max_pick=10,
        base_price=3.50,
        prize_hits=(7, 6, 5, 4, 3),
        extra_label="Time do Coração",
        tier_labels={
            7: "7 acertos",
            6: "6 acertos",
            5: "5 acertos",
            4: "4 acertos",
            3: "3 acertos",
        },
    ),
    "duplasena": ModalitySpec(
        id="duplasena",
        name="Dupla Sena",
        api_slug="duplasena",
        color="#A61324",
        min_num=1,
        max_num=50,
        draw_count=6,
        min_pick=6,
        max_pick=15,
        base_price=3.00,
        prize_hits=(6, 5, 4, 3),
        has_second_draw=True,
        tier_labels={
            6: "Sena (6 acertos)",
            5: "Quina (5 acertos)",
            4: "Quadra (4 acertos)",
            3: "Terno (3 acertos)",
        },
    ),
    "diadesorte": ModalitySpec(
        id="diadesorte",
        name="Dia de Sorte",
        api_slug="diadesorte",
        color="#CB852B",
        min_num=1,
        max_num=31,
        draw_count=7,
        min_pick=7,
        max_pick=15,
        base_price=2.50,
        prize_hits=(7, 6, 5, 4),
        extra_label="Mês da Sorte",
        tier_labels={
            7: "7 acertos",
            6: "6 acertos",
            5: "5 acertos",
            4: "4 acertos",
        },
    ),
    "maismilionaria": ModalitySpec(
        id="maismilionaria",
        name="+Milionária",
        api_slug="maismilionaria",
        color="#2E3078",
        min_num=1,
        max_num=50,
        draw_count=6,
        min_pick=6,
        max_pick=12,
        base_price=6.00,
        prize_hits=(6, 5, 4, 3, 2),
        trevos_pick=2,
        trevos_max=6,
        extra_label="Trevos da Sorte",
        tier_labels={
            6: "6 acertos",
            5: "5 acertos",
            4: "4 acertos",
            3: "3 acertos",
            2: "2 acertos",
        },
    ),
}


def get_spec(modality: str) -> ModalitySpec:
    key = modality.strip().lower()
    if key not in MODALITIES:
        raise ValueError(f"Modalidade inválida: {modality}")
    return MODALITIES[key]


def serialize_spec(spec: ModalitySpec) -> dict[str, Any]:
    return {
        "id": spec.id,
        "name": spec.name,
        "color": spec.color,
        "min_num": spec.min_num,
        "max_num": spec.max_num,
        "draw_count": spec.draw_count,
        "min_pick": spec.min_pick,
        "max_pick": spec.max_pick,
        "base_price": spec.base_price,
        "prize_hits": list(spec.prize_hits),
        "has_second_draw": spec.has_second_draw,
        "trevos_pick": spec.trevos_pick,
        "trevos_max": spec.trevos_max,
        "extra_label": spec.extra_label,
        "tier_labels": {str(k): v for k, v in spec.tier_labels.items()},
    }


def format_num(n: int, pad: int = 2) -> str:
    return str(n).zfill(pad)


def normalize_numbers(spec: ModalitySpec, raw_numbers: list[int]) -> list[int]:
    unique = sorted(set(int(n) for n in raw_numbers))
    for n in unique:
        if n < spec.min_num or n > spec.max_num:
            raise ValueError(
                f"Número {n} fora do intervalo de {spec.name} ({spec.min_num}..{spec.max_num})"
            )
    return unique


def normalize_trevos(spec: ModalitySpec, raw_trevos: list[int] | None) -> list[int]:
    if spec.trevos_max == 0:
        return []
    if not raw_trevos:
        return []
    unique = sorted(set(int(t) for t in raw_trevos))
    for t in unique:
        if t < 1 or t > spec.trevos_max:
            raise ValueError(f"Trevo {t} fora do intervalo (1..{spec.trevos_max})")
    return unique


def bet_combinations(spec: ModalitySpec, pick_count: int, trevos_count: int = 2) -> int:
    if spec.id in ("lotomania", "timemania"):
        return 1
    if pick_count < spec.min_pick or pick_count > spec.max_pick:
        raise ValueError(
            f"Quantidade de dezenas ({pick_count}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})"
        )
    main_combos = math.comb(pick_count, spec.min_pick)
    if spec.trevos_max > 0:
        t_count = max(spec.trevos_pick, min(spec.trevos_max, trevos_count))
        return main_combos * math.comb(t_count, spec.trevos_pick)
    return main_combos


def bet_cost(spec: ModalitySpec, pick_count: int, trevos_count: int = 2) -> float:
    return round(bet_combinations(spec, pick_count, trevos_count) * spec.base_price, 2)


def probability_table(spec: ModalitySpec, pick_count: int, trevos_count: int = 2) -> list[dict[str, Any]]:
    """Exact hypergeometric odds for hitting k drawn numbers when picking pick_count."""
    total_pool = spec.max_num - spec.min_num + 1
    total_outcomes = math.comb(total_pool, spec.draw_count)
    rows: list[dict[str, Any]] = []

    if spec.id == "maismilionaria":
        t_count = max(spec.trevos_pick, min(spec.trevos_max, trevos_count))
        total_t = math.comb(spec.trevos_max, spec.trevos_pick)
        mil_tiers = [
            (6, 2, "6 acertos + 2 trevos"),
            (6, 1, "6 acertos + 1 ou 0 trevo"),
            (5, 2, "5 acertos + 2 trevos"),
            (5, 1, "5 acertos + 1 ou 0 trevo"),
            (4, 2, "4 acertos + 2 trevos"),
            (4, 1, "4 acertos + 1 ou 0 trevo"),
            (3, 2, "3 acertos + 2 trevos"),
            (3, 1, "3 acertos + 1 trevo"),
            (2, 2, "2 acertos + 2 trevos"),
            (2, 1, "2 acertos + 1 trevo"),
        ]
        for k, t_req, label in mil_tiers:
            ways_num = math.comb(pick_count, k) * math.comb(total_pool - pick_count, spec.draw_count - k)
            if t_req == 2:
                ways_t = math.comb(t_count, 2)
            elif k >= 4 and t_req == 1:
                ways_t = math.comb(t_count, 1) * math.comb(spec.trevos_max - t_count, 1) + math.comb(
                    spec.trevos_max - t_count, 2
                )
            else:
                ways_t = math.comb(t_count, 1) * math.comb(spec.trevos_max - t_count, 1)
            ways = ways_num * ways_t
            denom = total_outcomes * total_t
            odds = round(denom / ways, 1) if ways > 0 else None
            rows.append({"hits": k, "trevos": t_req, "label": label, "odds": odds})
        return rows

    for k in spec.prize_hits:
        if k > pick_count or (spec.draw_count - k) > (total_pool - pick_count):
            ways = 0
        else:
            ways = math.comb(pick_count, k) * math.comb(total_pool - pick_count, spec.draw_count - k)
        odds = round(total_outcomes / ways, 1) if ways > 0 else None
        rows.append(
            {
                "hits": k,
                "label": spec.tier_labels.get(k, f"{k} acertos"),
                "odds": odds,
            }
        )
    return rows


def _prize_lookup(rateio: list[dict[str, Any]] | None) -> dict[int, float]:
    """Map hit count -> prize BRL using Caixa listaRateioPremio."""
    mapping: dict[int, float] = {}
    if not rateio:
        return mapping
    for item in rateio:
        desc = str(item.get("descricaoFaixa", "")).lower()
        val = float(item.get("valorPremio") or 0.0)
        for digits in ("20", "19", "18", "17", "16", "15", "14", "13", "12", "11", "7", "6", "5", "4", "3", "2", "0"):
            if desc.startswith(f"{digits} ") or f"{digits} acerto" in desc:
                mapping[int(digits)] = val
                break
    return mapping


def _maismilionaria_tier(hits: int, trevo_hits: int) -> tuple[int | None, str | None]:
    if hits == 6 and trevo_hits == 2:
        return 1, "6 acertos + 2 trevos"
    if hits == 6:
        return 2, "6 acertos + 1 ou 0 trevo"
    if hits == 5 and trevo_hits == 2:
        return 3, "5 acertos + 2 trevos"
    if hits == 5:
        return 4, "5 acertos + 1 ou 0 trevo"
    if hits == 4 and trevo_hits == 2:
        return 5, "4 acertos + 2 trevos"
    if hits == 4:
        return 6, "4 acertos + 1 ou 0 trevo"
    if hits == 3 and trevo_hits == 2:
        return 7, "3 acertos + 2 trevos"
    if hits == 3 and trevo_hits == 1:
        return 8, "3 acertos + 1 trevo"
    if hits == 2 and trevo_hits == 2:
        return 9, "2 acertos + 2 trevos"
    if hits == 2 and trevo_hits == 1:
        return 10, "2 acertos + 1 trevo"
    return None, None


def check_single_game(
    spec: ModalitySpec,
    bet_numbers: list[int],
    drawn_numbers: list[int],
    *,
    second_drawn_numbers: list[int] | None = None,
    bet_trevos: list[int] | None = None,
    drawn_trevos: list[int] | None = None,
    rateio: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    bet_norm = normalize_numbers(spec, bet_numbers)
    drawn_set = set(normalize_numbers(spec, drawn_numbers))
    matched = sorted(n for n in bet_norm if n in drawn_set)
    hit_count = len(matched)

    prize_map = _prize_lookup(rateio)
    estimated_prize = 0.0
    awarded_tiers: list[dict[str, Any]] = []

    if spec.id == "maismilionaria":
        b_trevos = normalize_trevos(spec, bet_trevos)
        d_trevos = set(normalize_trevos(spec, drawn_trevos))
        matched_trevos = sorted(t for t in b_trevos if t in d_trevos)
        faixa, label = _maismilionaria_tier(hit_count, len(matched_trevos))
        if faixa is not None and label is not None:
            unit_val = 0.0
            if rateio:
                for item in rateio:
                    if item.get("faixa") == faixa:
                        unit_val = float(item.get("valorPremio") or 0.0)
                        break
            awarded_tiers.append({"tier": label, "multiplier": 1, "unit_prize": unit_val, "total_prize": unit_val})
            estimated_prize += unit_val
    else:
        matched_trevos = []
        # Combinatorial multi-bet prize multiplier when picking more than min_pick
        pick_n = len(bet_norm)
        base_k = spec.min_pick
        for tier_hits in spec.prize_hits:
            if spec.id == "lotomania" and tier_hits == 0:
                if hit_count == 0:
                    unit_val = prize_map.get(0, 0.0)
                    awarded_tiers.append(
                        {"tier": spec.tier_labels[0], "multiplier": 1, "unit_prize": unit_val, "total_prize": unit_val}
                    )
                    estimated_prize += unit_val
                continue
            if pick_n <= base_k:
                if hit_count == tier_hits:
                    unit_val = prize_map.get(tier_hits, 0.0)
                    awarded_tiers.append(
                        {
                            "tier": spec.tier_labels.get(tier_hits, f"{tier_hits} acertos"),
                            "multiplier": 1,
                            "unit_prize": unit_val,
                            "total_prize": unit_val,
                        }
                    )
                    estimated_prize += unit_val
            else:
                # Hypergeometric count of simple bets of size base_k inside bet_norm that contain exact tier_hits
                if hit_count >= tier_hits and (pick_n - hit_count) >= (base_k - tier_hits):
                    mult = math.comb(hit_count, tier_hits) * math.comb(pick_n - hit_count, base_k - tier_hits)
                    if mult > 0:
                        unit_val = prize_map.get(tier_hits, 0.0)
                        total_val = round(unit_val * mult, 2)
                        awarded_tiers.append(
                            {
                                "tier": spec.tier_labels.get(tier_hits, f"{tier_hits} acertos"),
                                "multiplier": mult,
                                "unit_prize": unit_val,
                                "total_prize": total_val,
                            }
                        )
                        estimated_prize += total_val

    second_result = None
    if spec.has_second_draw and second_drawn_numbers:
        d2_set = set(normalize_numbers(spec, second_drawn_numbers))
        matched2 = sorted(n for n in bet_norm if n in d2_set)
        h2 = len(matched2)
        is_winner2 = h2 in spec.prize_hits
        second_result = {
            "matched": matched2,
            "hits": h2,
            "is_winner": is_winner2,
            "label": spec.tier_labels.get(h2) if is_winner2 else None,
        }

    is_winner = len(awarded_tiers) > 0 or (second_result is not None and second_result["is_winner"])
    return {
        "numbers": bet_norm,
        "matched": matched,
        "hits": hit_count,
        "trevos": bet_trevos or [],
        "matched_trevos": matched_trevos,
        "is_winner": is_winner,
        "awarded_tiers": awarded_tiers,
        "estimated_prize": round(estimated_prize, 2),
        "second_draw": second_result,
    }


def generate_games(
    spec: ModalitySpec,
    *,
    pick_count: int,
    quantity: int,
    fixed_numbers: list[int] | None = None,
    excluded_numbers: list[int] | None = None,
    even_odd_balance: str = "any",
    low_high_balance: str = "any",
    weights: dict[int, float] | None = None,
    wheeling: bool = False,
    pool_numbers: list[int] | None = None,
    trevos_count: int = 2,
) -> list[dict[str, Any]]:
    if quantity < 1 or quantity > 100:
        raise ValueError("Quantidade de jogos deve ser entre 1 e 100.")
    if pick_count < spec.min_pick or pick_count > spec.max_pick:
        raise ValueError(f"Quantidade de dezenas inválida ({spec.min_pick}..{spec.max_pick}).")

    fixed = normalize_numbers(spec, fixed_numbers or [])
    excluded = set(normalize_numbers(spec, excluded_numbers or []))

    if set(fixed) & excluded:
        raise ValueError("Um número não pode ser fixo e excluído ao mesmo tempo.")
    if len(fixed) > pick_count:
        raise ValueError("Mais dezenas fixas do que o tamanho do jogo.")

    if wheeling and pool_numbers:
        pool = [n for n in normalize_numbers(spec, pool_numbers) if n not in excluded]
    else:
        pool = [n for n in range(spec.min_num, spec.max_num + 1) if n not in excluded]

    for f in fixed:
        if f not in pool:
            pool.append(f)
    pool = sorted(set(pool))

    if len(pool) < pick_count:
        raise ValueError("Dezenas disponíveis insuficientes após aplicar exclusões.")

    candidates = [n for n in pool if n not in fixed]
    needed = pick_count - len(fixed)
    midpoint = (spec.min_num + spec.max_num) / 2.0

    def passes_balance(nums: list[int]) -> bool:
        if even_odd_balance == "balanced":
            evens = sum(1 for n in nums if n % 2 == 0)
            target = len(nums) / 2.0
            if abs(evens - target) > 1.0:
                return False
        if low_high_balance == "balanced":
            lows = sum(1 for n in nums if n <= midpoint)
            target = len(nums) / 2.0
            if abs(lows - target) > 1.0:
                return False
        return True

    games: list[list[int]] = []
    seen: set[tuple[int, ...]] = set()

    if wheeling and len(pool) > pick_count:
        # Greedy pair-coverage wheeling across pool
        pair_counts: dict[tuple[int, int], int] = {}
        for _ in range(quantity):
            best_combo: list[int] | None = None
            best_score = float("inf")
            for _attempt in range(80):
                chosen = fixed + _RNG.sample(candidates, needed)
                chosen.sort()
                tup = tuple(chosen)
                if tup in seen or not passes_balance(chosen):
                    continue
                score = sum(
                    pair_counts.get((chosen[i], chosen[j]), 0)
                    for i in range(len(chosen))
                    for j in range(i + 1, len(chosen))
                )
                if score < best_score:
                    best_score = score
                    best_combo = chosen
            if best_combo is None:
                chosen = sorted(fixed + _RNG.sample(candidates, needed))
                best_combo = chosen
            tup = tuple(best_combo)
            if tup not in seen:
                seen.add(tup)
                games.append(best_combo)
                for i in range(len(best_combo)):
                    for j in range(i + 1, len(best_combo)):
                        p = (best_combo[i], best_combo[j])
                        pair_counts[p] = pair_counts.get(p, 0) + 1
    else:
        max_attempts = quantity * 120
        attempts = 0
        while len(games) < quantity and attempts < max_attempts:
            attempts += 1
            if weights and needed > 0:
                chosen_extra: list[int] = []
                avail = list(candidates)
                avail_w = [max(0.1, float(weights.get(n, 1.0))) for n in avail]
                for _ in range(needed):
                    picked = _RNG.choices(avail, weights=avail_w, k=1)[0]
                    idx = avail.index(picked)
                    avail.pop(idx)
                    avail_w.pop(idx)
                    chosen_extra.append(picked)
                combo = sorted(fixed + chosen_extra)
            else:
                combo = sorted(fixed + _RNG.sample(candidates, needed))

            tup = tuple(combo)
            if tup in seen:
                continue
            # Relax balance if running low on attempts
            if attempts < max_attempts * 0.85 and not passes_balance(combo):
                continue
            seen.add(tup)
            games.append(combo)

    results: list[dict[str, Any]] = []
    t_pool = list(range(1, spec.trevos_max + 1))
    t_count = max(spec.trevos_pick, min(spec.trevos_max, trevos_count)) if spec.trevos_max > 0 else 0
    for g in games:
        trevos = sorted(_RNG.sample(t_pool, t_count)) if t_count > 0 else []
        evens = sum(1 for n in g if n % 2 == 0)
        results.append(
            {
                "numbers": g,
                "trevos": trevos,
                "evens": evens,
                "odds": len(g) - evens,
                "sum": sum(g),
                "cost": bet_cost(spec, len(g), t_count or 2),
            }
        )
    return results


def simulate_draws(
    spec: ModalitySpec,
    *,
    bet_numbers: list[int],
    iterations: int = 1000,
    bet_trevos: list[int] | None = None,
) -> dict[str, Any]:
    if iterations < 10 or iterations > 50000:
        raise ValueError("Simulação deve ter entre 10 e 50.000 sorteios.")

    bet_norm = normalize_numbers(spec, bet_numbers)
    if len(bet_norm) < spec.min_pick or len(bet_norm) > spec.max_pick:
        raise ValueError(
            f"Quantidade de dezenas ({len(bet_norm)}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})."
        )

    bet_set = set(bet_norm)
    pool = list(range(spec.min_num, spec.max_num + 1))
    draw_k = spec.draw_count
    prize_set = set(spec.prize_hits)

    hit_distribution: dict[int, int] = {}
    winning_draws = 0
    best_hits = 0
    best_draw: list[int] = []
    sample_winners: list[dict[str, Any]] = []

    b_trevos = set(normalize_trevos(spec, bet_trevos)) if spec.trevos_max > 0 else set()
    t_pool = list(range(1, spec.trevos_max + 1)) if spec.trevos_max > 0 else []

    for i in range(1, iterations + 1):
        drawn = _RNG.sample(pool, draw_k)
        hits = sum(1 for n in drawn if n in bet_set)
        hit_distribution[hits] = hit_distribution.get(hits, 0) + 1

        if hits > best_hits:
            best_hits = hits
            best_draw = sorted(drawn)

        won = False
        if spec.id == "maismilionaria":
            d_trevos = set(_RNG.sample(t_pool, spec.trevos_pick))
            t_hits = sum(1 for t in d_trevos if t in b_trevos)
            faixa, label = _maismilionaria_tier(hits, t_hits)
            won = faixa is not None
        else:
            won = hits in prize_set

        if won:
            winning_draws += 1
            if len(sample_winners) < 10:
                sample_winners.append(
                    {
                        "draw_index": i,
                        "hits": hits,
                        "drawn": sorted(drawn),
                        "matched": sorted(n for n in drawn if n in bet_set),
                    }
                )

    t_count = len(b_trevos) if b_trevos else 2
    unit_cost = bet_cost(spec, len(bet_norm), t_count)
    total_spent = round(unit_cost * iterations, 2)

    return {
        "modality": spec.id,
        "iterations": iterations,
        "bet_numbers": bet_norm,
        "unit_cost": unit_cost,
        "total_spent": total_spent,
        "winning_draws": winning_draws,
        "win_rate_pct": round((winning_draws / iterations) * 100.0, 4),
        "best_hits": best_hits,
        "best_draw": best_draw,
        "hit_distribution": {str(k): v for k, v in sorted(hit_distribution.items(), reverse=True)},
        "sample_winners": sample_winners,
    }
