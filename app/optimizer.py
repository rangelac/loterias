from __future__ import annotations

import math
import random
from typing import Any

from .analytics import _frame_numbers
from .lotteries import (
    MODALITIES,
    ModalitySpec,
    any_prize_odds,
    bet_cost,
    jackpot_odds,
    normalize_numbers,
)

_RNG = random.SystemRandom()

STRATEGIES: dict[str, dict[str, str]] = {
    "equilibrio_ouro": {
        "id": "equilibrio_ouro",
        "name": "Equilíbrio de Ouro (Estatística Histórica)",
        "short": "Equilíbrio",
        "description": "Seleciona jogos dentro da faixa de soma p15–p85, equilíbrio Par/Ímpar, Baixo/Alto e Moldura/Miolo observados em toda a história da Caixa.",
    },
    "ciclo_atraso": {
        "id": "ciclo_atraso",
        "name": "Fechamento de Ciclo + Pressão de Atraso",
        "short": "Ciclo & Atraso",
        "description": "Prioriza as dezenas que ainda faltam para fechar o ciclo atual e as dezenas com maior razão atraso atual / atraso médio.",
    },
    "quentes_afinidade": {
        "id": "quentes_afinidade",
        "name": "Dezenas Quentes + Afinidade em Pares",
        "short": "Quentes & Pares",
        "description": "Combina as dezenas de maior frequência histórica com pares que mais saíram juntos ao longo dos concursos.",
    },
    "anti_divisao": {
        "id": "anti_divisao",
        "name": "Anti-Divisão de Prêmio (Maximizar Rateio)",
        "short": "Anti-Divisão",
        "description": "Evita vieses humanos comuns (datas 01–31, sequências óbvias, linhas cheias e padrões) para reduzir a chance de dividir o prêmio.",
    },
    "fechamento_matematico": {
        "id": "fechamento_matematico",
        "name": "Fechamento Matemático com Garantia",
        "short": "Fechamento",
        "description": "Desdobra um grupo ampliado de dezenas em jogos simples com cobertura combinatória máxima e menor custo que a aposta múltipla.",
    },
}


def compute_opportunity_radar(latest_draws: dict[str, dict[str, Any]]) -> dict[str, Any]:
    items: list[dict[str, Any]] = []

    for mod_id, spec in MODALITIES.items():
        draw = latest_draws.get(mod_id) or {}
        est_prize = float(draw.get("valorEstimadoProximoConcurso") or 0.0)
        if spec.id == "federal" and est_prize == 0.0:
            est_prize = float(draw.get("prize_main") or 500000.0)
        accumulated = bool(draw.get("acumulado", False))
        j_odds = jackpot_odds(spec, spec.min_pick)
        a_odds = any_prize_odds(spec, spec.min_pick)

        jackpot_ev_pct = 0.0
        if j_odds and j_odds > 0 and est_prize > 0 and spec.base_price > 0:
            jackpot_ev_pct = round((est_prize / (j_odds * spec.base_price)) * 100.0, 2)

        # Opportunity score combines prize-to-odds EV ratio + accessibility + accumulation bonus
        ev_component = min(60.0, jackpot_ev_pct * 1.1)
        ease_component = min(25.0, (25.0 / max(1.0, math.log10(max(10.0, a_odds or 1000.0)))))
        acc_bonus = 15.0 if accumulated else 0.0
        opp_score = round(min(100.0, ev_component + ease_component + acc_bonus), 1)

        if accumulated and jackpot_ev_pct >= 25.0:
            tag = "Acumulada · EV Alto"
        elif a_odds and a_odds <= 10:
            tag = "Maior Chance de Premiar"
        elif accumulated:
            tag = "Acumulada"
        else:
            tag = "Normal"

        items.append(
            {
                "modality": mod_id,
                "name": spec.name,
                "color": spec.color,
                "draw_days": spec.draw_days,
                "base_price": spec.base_price,
                "latest_contest": draw.get("numero"),
                "latest_date": draw.get("dataApuracao") or "",
                "next_draw_date": draw.get("dataProximoConcurso") or "",
                "accumulated": accumulated,
                "estimated_next_prize": est_prize,
                "jackpot_odds": j_odds,
                "any_prize_odds": a_odds,
                "jackpot_ev_pct": jackpot_ev_pct,
                "opportunity_score": opp_score,
                "tag": tag,
            }
        )

    ranked = sorted(items, key=lambda x: (-x["opportunity_score"], -x["estimated_next_prize"]))
    best_ev = max(items, key=lambda x: (x["jackpot_ev_pct"], x["estimated_next_prize"]))
    easiest = min(
        [x for x in items if x["any_prize_odds"] is not None],
        key=lambda x: x["any_prize_odds"],
    )
    biggest = max(items, key=lambda x: x["estimated_next_prize"])
    bolao_candidates = [x for x in items if MODALITIES[x["modality"]].max_pick > MODALITIES[x["modality"]].min_pick]
    best_bolao = max(bolao_candidates, key=lambda x: (x["opportunity_score"], x["estimated_next_prize"])) if bolao_candidates else best_ev

    return {
        "items": ranked,
        "highlights": {
            "best_ev_today": best_ev,
            "easiest_to_win": easiest,
            "biggest_jackpot": biggest,
            "best_for_bolao": best_bolao,
        },
    }


def _anti_split_score(spec: ModalitySpec, numbers: list[int]) -> tuple[int, list[str]]:
    """Measure how well a set avoids common human betting patterns that cause split jackpots."""
    if spec.draw_type != "set":
        return 85, []

    penalties = 0
    notes: list[str] = []
    n_len = len(numbers)

    # 1. Calendar bias (1..31) when pool goes >= 50
    if spec.max_num >= 50:
        bday_count = sum(1 for x in numbers if 1 <= x <= 31)
        ratio = bday_count / n_len
        expected_ratio = 31.0 / (spec.max_num - spec.min_num + 1)
        if ratio > max(0.75, expected_ratio + 0.22):
            penalties += 30
            notes.append("Muitas dezenas entre 01–31 (viés de datas de aniversário aumenta risco de dividir prêmio).")

    # 2. Long consecutive runs (>= 3 in a row for small draws, >= 5 for Lotofácil/Lotomania)
    max_run = 1
    cur_run = 1
    for i in range(1, n_len):
        if numbers[i] == numbers[i - 1] + 1:
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
        else:
            cur_run = 1
    run_limit = 5 if spec.draw_count >= 15 else 2
    if max_run > run_limit:
        penalties += 25
        notes.append(f"Sequência longa de {max_run} números seguidos costuma ser muito apostada.")

    # 3. Arithmetic progression / multiples of 5 or 10
    mult5 = sum(1 for x in numbers if x % 5 == 0)
    if spec.draw_count <= 7 and mult5 >= max(4, n_len // 2 + 1):
        penalties += 20
        notes.append("Muitos múltiplos de 5/10 (padrão visual comum no volante).")

    # 4. Row or column concentration
    cols = max(1, spec.grid_cols)
    row_counts: dict[int, int] = {}
    col_counts: dict[int, int] = {}
    for x in numbers:
        r, c = divmod(x - spec.min_num, cols)
        row_counts[r] = row_counts.get(r, 0) + 1
        col_counts[c] = col_counts.get(c, 0) + 1
    if spec.draw_count <= 7:
        if max(row_counts.values(), default=0) >= 4 or max(col_counts.values(), default=0) >= 4:
            penalties += 20
            notes.append("Concentração alta em uma única linha ou coluna do volante.")

    return max(10, 100 - penalties), notes


def score_game(
    spec: ModalitySpec,
    raw_numbers: list[int],
    analytics: dict[str, Any],
    *,
    latest_draw: dict[str, Any] | None = None,
    all_draws: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    nums = normalize_numbers(spec, raw_numbers)

    if spec.draw_type != "set":
        anti_s = 88 if len(set(nums)) >= max(3, len(nums) - 2) else 65
        return {
            "modality": spec.id,
            "numbers": nums,
            "total_score": anti_s,
            "grade": "A" if anti_s >= 78 else "B",
            "anti_split_score": anti_s,
            "already_drawn_before": None,
            "criteria": [
                {
                    "key": "diversidade",
                    "label": "Diversidade de dígitos / bilhetes",
                    "passed": anti_s >= 75,
                    "score": anti_s,
                    "max_score": 100,
                    "detail": "Distribuição equilibrada sem repetições excessivas.",
                }
            ],
            "recommendations": [],
        }

    patterns = analytics.get("patterns") or {}
    sum_stats = patterns.get("sum_stats") or {}
    golden = patterns.get("golden") or {}
    cycle_missing = set((analytics.get("cycle") or {}).get("missing_numbers") or [])
    freqs = {f["number"]: f for f in (analytics.get("frequencies") or [])}

    n_len = len(nums)
    scale = n_len / max(1, spec.draw_count)
    midpoint = (spec.min_num + spec.max_num) / 2.0
    frame_set = _frame_numbers(spec)

    criteria: list[dict[str, Any]] = []
    recs: list[str] = []

    # 1. Golden Sum (15 pts)
    p15 = float(sum_stats.get("p15") or 0) * scale
    p85 = float(sum_stats.get("p85") or 9999) * scale
    s_val = sum(nums)
    if p15 > 0 and p15 <= s_val <= p85:
        sum_pts, sum_ok = 15, True
    elif p15 > 0 and (p15 * 0.88) <= s_val <= (p85 * 1.12):
        sum_pts, sum_ok = 9, True
    else:
        sum_pts, sum_ok = 3, False
        recs.append(f"Ajuste a soma das dezenas para perto da faixa histórica ({round(p15)}–{round(p85)}).")
    criteria.append(
        {
            "key": "soma",
            "label": "Soma na Faixa de Ouro",
            "passed": sum_ok,
            "score": sum_pts,
            "max_score": 15,
            "detail": f"Soma {s_val} (faixa p15–p85: {round(p15)}–{round(p85)})",
        }
    )

    # 2. Even/Odd balance (15 pts)
    evens = sum(1 for x in nums if x % 2 == 0)
    target_even = n_len / 2.0
    tol_eo = max(1.0, n_len * 0.16)
    eo_diff = abs(evens - target_even)
    if eo_diff <= tol_eo:
        eo_pts, eo_ok = 15, True
    elif eo_diff <= tol_eo + 1.5:
        eo_pts, eo_ok = 8, False
        recs.append("Equilibre mais a quantidade de dezenas pares e ímpares.")
    else:
        eo_pts, eo_ok = 2, False
        recs.append("Jogo muito desbalanceado entre pares e ímpares.")
    criteria.append(
        {
            "key": "par_impar",
            "label": "Equilíbrio Par / Ímpar",
            "passed": eo_ok,
            "score": eo_pts,
            "max_score": 15,
            "detail": f"{evens} pares / {n_len - evens} ímpares",
        }
    )

    # 3. Low/High balance (12 pts)
    lows = sum(1 for x in nums if x <= midpoint)
    lh_diff = abs(lows - target_even)
    if lh_diff <= tol_eo:
        lh_pts, lh_ok = 12, True
    elif lh_diff <= tol_eo + 1.5:
        lh_pts, lh_ok = 7, False
    else:
        lh_pts, lh_ok = 2, False
        recs.append("Distribua melhor entre a metade baixa e a metade alta do volante.")
    criteria.append(
        {
            "key": "baixo_alto",
            "label": "Equilíbrio Baixos / Altos",
            "passed": lh_ok,
            "score": lh_pts,
            "max_score": 12,
            "detail": f"{lows} baixos / {n_len - lows} altos",
        }
    )

    # 4. Frame / Core balance (12 pts)
    frames = sum(1 for x in nums if x in frame_set)
    exp_frames = float(golden.get("frame_mode") or (spec.draw_count * len(frame_set) / (spec.max_num - spec.min_num + 1))) * scale
    if abs(frames - exp_frames) <= max(1.2, n_len * 0.14):
        fr_pts, fr_ok = 12, True
    else:
        fr_pts, fr_ok = 6, False
    criteria.append(
        {
            "key": "moldura",
            "label": "Moldura vs Miolo",
            "passed": fr_ok,
            "score": fr_pts,
            "max_score": 12,
            "detail": f"{frames} na moldura / {n_len - frames} no miolo (ideal ~{round(exp_frames)})",
        }
    )

    # 5. Repeated from previous contest (10 pts)
    prev_nums = set((latest_draw or {}).get("dezenas") or [])
    rep_count = len(set(nums) & prev_nums) if prev_nums else 0
    rep_mode = float(golden.get("repeat_mode") or 1) * scale
    if not prev_nums or abs(rep_count - rep_mode) <= max(1.2, n_len * 0.12):
        rep_pts, rep_ok = 10, True
    else:
        rep_pts, rep_ok = 5, False
    criteria.append(
        {
            "key": "repetidas",
            "label": "Repetidas do Concurso Anterior",
            "passed": rep_ok,
            "score": rep_pts,
            "max_score": 10,
            "detail": f"{rep_count} repetidas (média histórica ~{round(rep_mode, 1)})" if prev_nums else "Sem concurso anterior",
        }
    )

    # 6. Cycle & Delay Pressure (12 pts)
    in_cycle = sum(1 for x in nums if x in cycle_missing)
    avg_press = sum(freqs.get(x, {}).get("delay_pressure", 1.0) for x in nums) / n_len
    if in_cycle > 0 or avg_press >= 0.95:
        cyc_pts, cyc_ok = 12, True
    else:
        cyc_pts, cyc_ok = 7, False
    criteria.append(
        {
            "key": "ciclo",
            "label": "Ciclo & Pressão de Atraso",
            "passed": cyc_ok,
            "score": cyc_pts,
            "max_score": 12,
            "detail": f"{in_cycle} do ciclo atual · pressão média {avg_press:.2f}x",
        }
    )

    # 7. Anti-Split Score (16 pts)
    anti_split, anti_notes = _anti_split_score(spec, nums)
    recs.extend(anti_notes)
    as_pts = round((anti_split / 100.0) * 16)
    criteria.append(
        {
            "key": "anti_divisao",
            "label": "Proteção Anti-Divisão de Prêmio",
            "passed": anti_split >= 75,
            "score": as_pts,
            "max_score": 16,
            "detail": f"Índice {anti_split}/100 contra apostas populares (datas/sequências)",
        }
    )

    # 8. Historical uniqueness (8 pts)
    already_drawn: dict[str, Any] | None = None
    if all_draws:
        bet_set = set(nums)
        for d in all_draws:
            d_nums = d.get("dezenas") or []
            if d_nums and set(d_nums).issubset(bet_set):
                already_drawn = {"contest": d["numero"], "date": d.get("dataApuracao") or ""}
                break
    uniq_pts = 8 if already_drawn is None else 2
    if already_drawn is not None:
        recs.append(f"Essa combinação já saiu no concurso #{already_drawn['contest']} ({already_drawn['date']}).")
    criteria.append(
        {
            "key": "ineditismo",
            "label": "Combinação Inédita na História",
            "passed": already_drawn is None,
            "score": uniq_pts,
            "max_score": 8,
            "detail": "Nunca sorteada antes" if already_drawn is None else f"Já premiou no #{already_drawn['contest']}",
        }
    )

    total_score = sum(c["score"] for c in criteria)
    if total_score >= 90:
        grade = "S"
    elif total_score >= 78:
        grade = "A"
    elif total_score >= 64:
        grade = "B"
    elif total_score >= 48:
        grade = "C"
    else:
        grade = "D"

    return {
        "modality": spec.id,
        "numbers": nums,
        "total_score": total_score,
        "grade": grade,
        "anti_split_score": anti_split,
        "already_drawn_before": already_drawn,
        "criteria": criteria,
        "recommendations": recs[:4],
    }


def _weighted_sample_without_replacement(candidates: list[int], weights: dict[int, float], k: int) -> list[int]:
    if k <= 0:
        return []
    avail = list(candidates)
    avail_w = [max(0.05, float(weights.get(n, 1.0))) for n in avail]
    chosen: list[int] = []
    for _ in range(min(k, len(avail))):
        picked = _RNG.choices(avail, weights=avail_w, k=1)[0]
        idx = avail.index(picked)
        avail.pop(idx)
        avail_w.pop(idx)
        chosen.append(picked)
    return chosen


def _verify_wheeling_coverage(
    spec: ModalitySpec,
    games: list[list[int]],
    pool: list[int],
    trials: int = 1200,
) -> list[dict[str, Any]]:
    """Empirical conditional guarantee: if all drawn numbers fall inside `pool`, how often do `games` win?"""
    if len(pool) < spec.draw_count or not games:
        return []
    game_sets = [set(g) for g in games]
    tier_hits = sorted([h for h in spec.prize_hits if h > 0], reverse=True)
    if not tier_hits:
        return []

    at_least_counts: dict[int, int] = {t: 0 for t in tier_hits}
    for _ in range(trials):
        drawn = set(_RNG.sample(pool, spec.draw_count))
        best = max(len(gs & drawn) for gs in game_sets)
        for t in tier_hits:
            if best >= t:
                at_least_counts[t] += 1

    return [
        {
            "hits": t,
            "label": spec.tier_labels.get(t, f"{t} acertos"),
            "guarantee_pct": round((at_least_counts[t] / trials) * 100.0, 1),
        }
        for t in tier_hits
    ]


def generate_smart_strategy(
    spec: ModalitySpec,
    *,
    strategy: str,
    pick_count: int,
    quantity: int,
    analytics: dict[str, Any],
    latest_draw: dict[str, Any] | None = None,
    all_draws: list[dict[str, Any]] | None = None,
    fixed_numbers: list[int] | None = None,
    excluded_numbers: list[int] | None = None,
    pool_numbers: list[int] | None = None,
    trevos_count: int = 2,
) -> dict[str, Any]:
    if strategy not in STRATEGIES:
        raise ValueError(f"Estratégia inválida: {strategy}")
    if quantity < 1 or quantity > 50:
        raise ValueError("Quantidade de jogos deve ser entre 1 e 50.")

    if spec.draw_type == "tickets":
        games_out = []
        seen_t: set[int] = set()
        while len(games_out) < quantity:
            t = _RNG.randint(0, 99999)
            if t in seen_t:
                continue
            seen_t.add(t)
            games_out.append(
                {
                    "numbers": [t],
                    "trevos": [],
                    "evens": 0,
                    "odds": 0,
                    "sum": t,
                    "cost": spec.base_price,
                    "score": 88,
                    "grade": "A",
                    "anti_split_score": 88,
                }
            )
        return {
            "modality": spec.id,
            "strategy": STRATEGIES[strategy],
            "quantity": len(games_out),
            "total_cost": round(len(games_out) * spec.base_price, 2),
            "games": games_out,
        }

    if spec.draw_type == "columns":
        col_stats = analytics.get("columns") or []
        games_col: list[list[int]] = []
        seen_c: set[tuple[int, ...]] = set()
        attempts = 0
        while len(games_col) < quantity and attempts < quantity * 60:
            attempts += 1
            combo: list[int] = []
            for c_idx in range(7):
                digits = list(range(10))
                if c_idx < len(col_stats):
                    d_info = {x["digit"]: x for x in col_stats[c_idx]["digits"]}
                    if strategy == "ciclo_atraso":
                        w = [1.0 + d_info[d]["delay"] * 0.35 for d in digits]
                    else:
                        w = [1.0 + d_info[d]["count"] * 0.15 for d in digits]
                else:
                    w = [1.0] * 10
                combo.append(_RNG.choices(digits, weights=w, k=1)[0])
            tup = tuple(combo)
            if tup not in seen_c:
                seen_c.add(tup)
                games_col.append(combo)
        games_out = [
            {
                "numbers": g,
                "trevos": [],
                "evens": sum(1 for d in g if d % 2 == 0),
                "odds": sum(1 for d in g if d % 2 != 0),
                "sum": sum(g),
                "cost": spec.base_price,
                "score": 86,
                "grade": "A",
                "anti_split_score": 88,
            }
            for g in games_col
        ]
        return {
            "modality": spec.id,
            "strategy": STRATEGIES[strategy],
            "quantity": len(games_out),
            "total_cost": round(len(games_out) * spec.base_price, 2),
            "games": games_out,
        }

    if pick_count < spec.min_pick or pick_count > spec.max_pick:
        raise ValueError(f"Quantidade de dezenas inválida ({spec.min_pick}..{spec.max_pick}).")

    fixed = normalize_numbers(spec, fixed_numbers or [])
    excluded = set(normalize_numbers(spec, excluded_numbers or []))
    if set(fixed) & excluded:
        raise ValueError("Um número não pode ser fixo e excluído ao mesmo tempo.")
    if len(fixed) > pick_count:
        raise ValueError("Mais dezenas fixas do que o tamanho do jogo.")

    freqs = {f["number"]: f for f in (analytics.get("frequencies") or [])}
    cycle_missing = set((analytics.get("cycle") or {}).get("missing_numbers") or [])
    partners = (analytics.get("cooccurrence") or {}).get("partners") or {}

    all_pool = [n for n in range(spec.min_num, spec.max_num + 1) if n not in excluded]
    for f in fixed:
        if f not in all_pool:
            all_pool.append(f)
    all_pool.sort()

    if len(all_pool) < pick_count:
        raise ValueError("Dezenas disponíveis insuficientes após aplicar exclusões.")

    # Build strategy-specific weights
    weights: dict[int, float] = {}
    for n in all_pool:
        info = freqs.get(n, {})
        cnt = float(info.get("count") or 1.0)
        pressure = float(info.get("delay_pressure") or 1.0)
        z = float(info.get("z_score") or 0.0)

        if strategy == "ciclo_atraso":
            w = 1.0 + pressure * 2.0 + (4.5 if n in cycle_missing else 0.0)
        elif strategy == "quentes_afinidade":
            w = 1.0 + max(0.0, z + 1.5) * 1.8 + cnt * 0.01
        elif strategy == "anti_divisao":
            w = 1.0 + (0.65 if (spec.max_num >= 50 and n > 31) else 0.0) + (0.4 if n % 5 != 0 else -0.2)
        else:
            # equilibrio_ouro or fechamento
            w = 1.0 + pressure * 0.6 + (1.2 if n in cycle_missing else 0.0) + max(0.0, z + 1.0) * 0.4
        weights[n] = max(0.2, w)

    wheeling_meta: dict[str, Any] | None = None
    selected_combos: list[list[int]] = []
    seen_tuples: set[tuple[int, ...]] = set()

    if strategy == "fechamento_matematico":
        if pool_numbers:
            pool = [n for n in normalize_numbers(spec, pool_numbers) if n not in excluded]
            for f in fixed:
                if f not in pool:
                    pool.append(f)
            pool = sorted(set(pool))
        else:
            # Auto-select top-ranked pool of pick_count + 4 (or + 3 for large cards)
            extra_sz = 4 if spec.max_num >= 40 else 3
            target_pool_sz = min(len(all_pool), max(pick_count + 2, min(spec.max_pick, pick_count + extra_sz)))
            ranked = sorted(
                [n for n in all_pool if n not in fixed],
                key=lambda n: (-weights.get(n, 1.0), n),
            )
            pool = sorted(fixed + ranked[: max(0, target_pool_sz - len(fixed))])

        if len(pool) < pick_count:
            raise ValueError("Pool de fechamento precisa ter ao menos a quantidade de dezenas do jogo.")

        candidates = [n for n in pool if n not in fixed]
        needed = pick_count - len(fixed)
        pair_counts: dict[tuple[int, int], int] = {}

        for _ in range(quantity):
            best_combo: list[int] | None = None
            best_obj = -1e9
            for _attempt in range(90):
                chosen = sorted(fixed + _RNG.sample(candidates, needed))
                tup = tuple(chosen)
                if tup in seen_tuples:
                    continue
                pair_overlap = sum(
                    pair_counts.get((chosen[i], chosen[j]), 0)
                    for i in range(len(chosen))
                    for j in range(i + 1, len(chosen))
                )
                sc = score_game(spec, chosen, analytics, latest_draw=latest_draw)
                obj = sc["total_score"] - pair_overlap * 14.0
                if obj > best_obj:
                    best_obj = obj
                    best_combo = chosen
            if best_combo is None:
                best_combo = sorted(fixed + _RNG.sample(candidates, needed))
            tup = tuple(best_combo)
            if tup not in seen_tuples:
                seen_tuples.add(tup)
                selected_combos.append(best_combo)
                for i in range(len(best_combo)):
                    for j in range(i + 1, len(best_combo)):
                        p = (best_combo[i], best_combo[j])
                        pair_counts[p] = pair_counts.get(p, 0) + 1

        wheel_cost = round(sum(bet_cost(spec, len(g), trevos_count) for g in selected_combos), 2)
        equiv_cost = bet_cost(spec, min(spec.max_pick, len(pool)), trevos_count) if len(pool) <= spec.max_pick else None
        savings_brl = round(max(0.0, equiv_cost - wheel_cost), 2) if equiv_cost else None
        savings_pct = round((savings_brl / equiv_cost) * 100.0, 1) if (equiv_cost and savings_brl is not None and equiv_cost > 0) else None

        wheeling_meta = {
            "pool_used": pool,
            "pool_size": len(pool),
            "wheeling_cost": wheel_cost,
            "multi_bet_equivalent_cost": equiv_cost,
            "savings_brl": savings_brl,
            "savings_pct": savings_pct,
            "coverage_report": _verify_wheeling_coverage(spec, selected_combos, pool),
        }
    else:
        candidates = [n for n in all_pool if n not in fixed]
        needed = pick_count - len(fixed)
        # Generate a candidate batch (3x quantity) and keep the top-scoring distinct combinations
        candidate_pool: list[tuple[float, list[int], dict[str, Any]]] = []
        target_batch = min(150, max(quantity * 4, 24))
        attempts = 0
        while len(candidate_pool) < target_batch and attempts < target_batch * 6:
            attempts += 1
            if strategy == "quentes_afinidade" and needed > 2 and candidates:
                seed_pick = _weighted_sample_without_replacement(candidates, weights, 1)[0]
                boost = dict(weights)
                for p in partners.get(str(seed_pick), []):
                    p_num = p["number"]
                    if p_num in boost:
                        boost[p_num] *= 1.65
                rest = [n for n in candidates if n != seed_pick]
                extra = [seed_pick] + _weighted_sample_without_replacement(rest, boost, needed - 1)
                combo = sorted(fixed + extra)
            else:
                combo = sorted(fixed + _weighted_sample_without_replacement(candidates, weights, needed))

            tup = tuple(combo)
            if tup in seen_tuples:
                continue
            seen_tuples.add(tup)
            sc = score_game(spec, combo, analytics, latest_draw=latest_draw)
            rank_val = float(sc["total_score"])
            if strategy == "anti_divisao":
                rank_val = sc["anti_split_score"] * 1.4 + sc["total_score"] * 0.6
            candidate_pool.append((rank_val, combo, sc))

        candidate_pool.sort(key=lambda item: -item[0])
        chosen_items = candidate_pool[:quantity]
    # Build final enriched list
    t_pool = list(range(1, spec.trevos_max + 1))
    t_count = max(spec.trevos_pick, min(spec.trevos_max, trevos_count)) if spec.trevos_max > 0 else 0
    trevos_ranking = sorted(
        (analytics.get("trevos") or [{"trevo": t, "count": 1} for t in t_pool]),
        key=lambda x: (-x.get("count", 0), x["trevo"]),
    )
    top_trevos = [x["trevo"] for x in trevos_ranking]

    games_out: list[dict[str, Any]] = []
    if strategy == "fechamento_matematico":
        for idx, combo in enumerate(selected_combos):
            sc = score_game(spec, combo, analytics, latest_draw=latest_draw, all_draws=all_draws)
            evens = sum(1 for n in combo if n % 2 == 0)
            trevos = sorted(top_trevos[:t_count] if idx == 0 and t_count > 0 else (_RNG.sample(t_pool, t_count) if t_count > 0 else []))
            games_out.append(
                {
                    "numbers": combo,
                    "trevos": trevos,
                    "evens": evens,
                    "odds": len(combo) - evens,
                    "sum": sum(combo),
                    "cost": bet_cost(spec, len(combo), t_count or 2),
                    "score": sc["total_score"],
                    "grade": sc["grade"],
                    "anti_split_score": sc["anti_split_score"],
                    "already_drawn_before": sc["already_drawn_before"],
                }
            )
    else:
        for idx, (_rv, combo, sc) in enumerate(chosen_items):
            # Enrich with historical uniqueness check on final winners only
            if all_draws:
                sc = score_game(spec, combo, analytics, latest_draw=latest_draw, all_draws=all_draws)
            evens = sum(1 for n in combo if n % 2 == 0)
            trevos = sorted(top_trevos[:t_count] if idx == 0 and t_count > 0 else (_RNG.sample(t_pool, t_count) if t_count > 0 else []))
            games_out.append(
                {
                    "numbers": combo,
                    "trevos": trevos,
                    "evens": evens,
                    "odds": len(combo) - evens,
                    "sum": sum(combo),
                    "cost": bet_cost(spec, len(combo), t_count or 2),
                    "score": sc["total_score"],
                    "grade": sc["grade"],
                    "anti_split_score": sc["anti_split_score"],
                    "already_drawn_before": sc["already_drawn_before"],
                }
            )

    total_cost = round(sum(g["cost"] for g in games_out), 2)
    return {
        "modality": spec.id,
        "strategy": STRATEGIES[strategy],
        "quantity": len(games_out),
        "total_cost": total_cost,
        "wheeling": wheeling_meta,
        "games": games_out,
    }
