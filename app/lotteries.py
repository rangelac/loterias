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
    draw_type: str = "set"  # "set" | "columns" | "tickets"
    grid_cols: int = 10
    draw_days: str = ""
    seo_description: str = ""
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
        grid_cols=10,
        draw_days="Ter, Qui, Sáb",
        seo_description="Resultados completos da Mega-Sena, estatísticas de todos os concursos, ciclo das dezenas, fechamentos e conferidor oficial.",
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
        grid_cols=5,
        draw_days="Seg a Sáb",
        seo_description="Análise estatística completa da Lotofácil: dezenas quentes, atrasadas, moldura x miolo, ciclo, fechamento e simulador.",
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
        grid_cols=10,
        draw_days="Seg a Sáb",
        seo_description="Todos os concursos da Quina com mapa de calor de 01 a 80, atrasos, duplas frequentes, gerador inteligente e conferidor.",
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
        grid_cols=10,
        draw_days="Seg, Qua, Sex",
        seo_description="Estatísticas completas da Lotomania de 00 a 99, frequência histórica, ciclo das dezenas e conferidor de 20 a 0 acertos.",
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
        color="#00B843",
        min_num=1,
        max_num=80,
        draw_count=7,
        min_pick=10,
        max_pick=10,
        base_price=3.50,
        prize_hits=(7, 6, 5, 4, 3),
        grid_cols=10,
        draw_days="Ter, Qui, Sáb",
        extra_label="Time do Coração",
        seo_description="Resultados, Time do Coração e estatísticas históricas da Timemania com gerador equilibrado e conferidor.",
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
        grid_cols=10,
        draw_days="Seg, Qua, Sex",
        has_second_draw=True,
        seo_description="Conferidor para os dois sorteios da Dupla Sena, histórico completo de 1 a 50 e gerador estratégico.",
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
        grid_cols=7,
        draw_days="Ter, Qui, Sáb",
        extra_label="Mês da Sorte",
        seo_description="Resultados e estatísticas do Dia de Sorte (01 a 31 + Mês da Sorte), ciclo completo e estratégia anti-divisão.",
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
        grid_cols=10,
        draw_days="Qua, Sáb",
        trevos_pick=2,
        trevos_max=6,
        extra_label="Trevos da Sorte",
        seo_description="Todos os concursos da +Milionária com análise das 50 dezenas e dos 6 trevos da sorte, probabilidades e simulador.",
        tier_labels={
            6: "6 acertos",
            5: "5 acertos",
            4: "4 acertos",
            3: "3 acertos",
            2: "2 acertos",
        },
    ),
    "supersete": ModalitySpec(
        id="supersete",
        name="Super Sete",
        api_slug="supersete",
        color="#8DB600",
        min_num=0,
        max_num=9,
        draw_count=7,
        min_pick=7,
        max_pick=21,
        base_price=3.00,
        prize_hits=(7, 6, 5, 4, 3),
        zero_pad=1,
        draw_type="columns",
        grid_cols=7,
        draw_days="Seg, Qua, Sex",
        seo_description="Análise por coluna (1 a 7) do Super Sete, frequência de dígitos 0 a 9, atrasos e conferidor oficial.",
        tier_labels={
            7: "7 colunas",
            6: "6 colunas",
            5: "5 colunas",
            4: "4 colunas",
            3: "3 colunas",
        },
    ),
    "federal": ModalitySpec(
        id="federal",
        name="Loteria Federal",
        api_slug="federal",
        color="#103099",
        min_num=0,
        max_num=999999,
        draw_count=5,
        min_pick=1,
        max_pick=1,
        base_price=4.00,
        prize_hits=(1, 2, 3, 4, 5),
        zero_pad=6,
        draw_type="tickets",
        grid_cols=5,
        draw_days="Qua, Sáb",
        seo_description="Resultados oficiais da Loteria Federal (1º ao 5º prêmio), conferidor de bilhetes, milhar, centena e estatísticas de finais.",
        tier_labels={
            1: "1º Prêmio",
            2: "2º Prêmio",
            3: "3º Prêmio",
            4: "4º Prêmio",
            5: "5º Prêmio",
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
        "zero_pad": spec.zero_pad,
        "draw_type": spec.draw_type,
        "grid_cols": spec.grid_cols,
        "draw_days": spec.draw_days,
        "seo_description": spec.seo_description,
        "has_second_draw": spec.has_second_draw,
        "trevos_pick": spec.trevos_pick,
        "trevos_max": spec.trevos_max,
        "extra_label": spec.extra_label,
        "tier_labels": {str(k): v for k, v in spec.tier_labels.items()},
    }


def format_num(n: int, pad: int = 2) -> str:
    return str(n).zfill(pad)


def normalize_numbers(spec: ModalitySpec, raw_numbers: list[int | str]) -> list[int]:
    if spec.draw_type == "columns":
        # Super Sete: 7 columns in order, digits 0..9, duplicates allowed
        cols = [int(n) for n in raw_numbers]
        for d in cols:
            if d < spec.min_num or d > spec.max_num:
                raise ValueError(f"Dígito {d} fora do intervalo de {spec.name} ({spec.min_num}..{spec.max_num})")
        return cols

    if spec.draw_type == "tickets":
        tickets: list[int] = []
        for item in raw_numbers:
            val = int(str(item).strip())
            if val < spec.min_num or val > spec.max_num:
                raise ValueError(f"Bilhete {val} fora do intervalo da {spec.name} (0..999999)")
            tickets.append(val)
        return tickets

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
    if spec.id in ("lotomania", "timemania") or spec.draw_type == "tickets":
        return 1
    if pick_count < spec.min_pick or pick_count > spec.max_pick:
        raise ValueError(
            f"Quantidade de dezenas ({pick_count}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})"
        )
    if spec.draw_type == "columns":
        # Balanced distribution of pick_count across 7 columns
        q, r = divmod(pick_count, spec.draw_count)
        return ((q + 1) ** r) * (q ** (spec.draw_count - r))

    main_combos = math.comb(pick_count, spec.min_pick)
    if spec.trevos_max > 0:
        t_count = max(spec.trevos_pick, min(spec.trevos_max, trevos_count))
        return main_combos * math.comb(t_count, spec.trevos_pick)
    return main_combos


def bet_cost(spec: ModalitySpec, pick_count: int, trevos_count: int = 2) -> float:
    return round(bet_combinations(spec, pick_count, trevos_count) * spec.base_price, 2)


def probability_table(spec: ModalitySpec, pick_count: int, trevos_count: int = 2) -> list[dict[str, Any]]:
    """Exact combinatorial odds for hitting k drawn numbers/columns/tickets."""
    if spec.draw_type == "tickets":
        # Loteria Federal: 100.000 bilhetes por extração padrão; 5 prêmios principais
        return [
            {"hits": 1, "label": "1º Prêmio (exato)", "odds": 100000.0},
            {"hits": 2, "label": "Qualquer um dos 5 prêmios principais", "odds": 20000.0},
            {"hits": 3, "label": "Milhar do 1º ao 5º prêmio", "odds": 2000.0},
            {"hits": 4, "label": "Centena / Dezena premiada (qualquer faixa)", "odds": 4.78},
        ]

    if spec.draw_type == "columns":
        # Super Sete: 7 independent columns, digits 0..9
        # Approximate balanced digit picks across 7 columns
        q, r = divmod(max(7, min(21, pick_count)), 7)
        col_sizes = [q + 1] * r + [q] * (7 - r)
        # DP over 7 columns to get exact distribution of matching columns
        dist = [1.0] + [0.0] * 7
        for c_size in col_sizes:
            p = c_size / 10.0
            nxt = [0.0] * 8
            for k in range(8):
                if dist[k] == 0.0:
                    continue
                nxt[k] += dist[k] * (1.0 - p)
                if k + 1 <= 7:
                    nxt[k + 1] += dist[k] * p
            dist = nxt
        rows = []
        for k in spec.prize_hits:
            prob = dist[k]
            odds = round(1.0 / prob, 1) if prob > 0 else None
            rows.append({"hits": k, "label": spec.tier_labels.get(k, f"{k} colunas"), "odds": odds})
        return rows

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


def jackpot_odds(spec: ModalitySpec, pick_count: int | None = None, trevos_count: int = 2) -> float | None:
    p = pick_count or spec.min_pick
    rows = probability_table(spec, p, trevos_count)
    return rows[0]["odds"] if rows else None


def any_prize_odds(spec: ModalitySpec, pick_count: int | None = None, trevos_count: int = 2) -> float | None:
    p = pick_count or spec.min_pick
    if spec.draw_type == "tickets":
        return 4.78
    rows = probability_table(spec, p, trevos_count)
    total_prob = sum((1.0 / r["odds"]) for r in rows if r.get("odds") and r["odds"] > 0)
    if spec.has_second_draw and total_prob > 0:
        # Independent second draw roughly doubles the chance of winning at least once
        total_prob = 1.0 - (1.0 - min(1.0, total_prob)) ** 2
    return round(1.0 / total_prob, 2) if total_prob > 0 else None


def _prize_lookup(rateio: list[dict[str, Any]] | None) -> dict[int, float]:
    """Map hit count / tier -> prize BRL using Caixa listaRateioPremio."""
    mapping: dict[int, float] = {}
    if not rateio:
        return mapping
    for item in rateio:
        desc = str(item.get("descricaoFaixa", "")).lower()
        val = float(item.get("valorPremio") or 0.0)
        faixa = item.get("faixa")
        matched = False
        for digits in ("20", "19", "18", "17", "16", "15", "14", "13", "12", "11", "7", "6", "5", "4", "3", "2", "1", "0"):
            if desc.startswith(f"{digits} ") or f"{digits} acerto" in desc or f"{digits}º" in desc:
                mapping[int(digits)] = val
                matched = True
                break
        if not matched and isinstance(faixa, int):
            mapping[faixa] = val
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


def _check_supersete(
    spec: ModalitySpec,
    bet_numbers: list[int],
    drawn_numbers: list[int],
    rateio: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    bet_cols = normalize_numbers(spec, bet_numbers)
    drawn_cols = normalize_numbers(spec, drawn_numbers)
    if len(bet_cols) != 7 or len(drawn_cols) != 7:
        raise ValueError("Super Sete exige exatamente 7 colunas (1 dígito por coluna).")

    matched_indices = [idx for idx in range(7) if bet_cols[idx] == drawn_cols[idx]]
    hit_count = len(matched_indices)
    prize_map = _prize_lookup(rateio)
    awarded_tiers: list[dict[str, Any]] = []
    estimated_prize = 0.0

    if hit_count in spec.prize_hits:
        unit_val = prize_map.get(hit_count, 0.0)
        awarded_tiers.append(
            {
                "tier": spec.tier_labels.get(hit_count, f"{hit_count} colunas"),
                "multiplier": 1,
                "unit_prize": unit_val,
                "total_prize": unit_val,
            }
        )
        estimated_prize += unit_val

    return {
        "numbers": bet_cols,
        "matched": [bet_cols[i] for i in matched_indices],
        "matched_columns": [i + 1 for i in matched_indices],
        "hits": hit_count,
        "trevos": [],
        "matched_trevos": [],
        "is_winner": len(awarded_tiers) > 0,
        "awarded_tiers": awarded_tiers,
        "estimated_prize": round(estimated_prize, 2),
        "second_draw": None,
    }


def _check_federal(
    spec: ModalitySpec,
    bet_numbers: list[int],
    drawn_numbers: list[int],
    rateio: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    bet_tickets = normalize_numbers(spec, bet_numbers)
    drawn_tickets = normalize_numbers(spec, drawn_numbers)
    if not bet_tickets:
        raise ValueError("Informe ao menos 1 número de bilhete para conferir na Loteria Federal.")

    prize_map = _prize_lookup(rateio)
    awarded_tiers: list[dict[str, Any]] = []
    matched: list[int] = []
    estimated_prize = 0.0
    derived_notes: list[str] = []

    for ticket in bet_tickets:
        t_str = str(ticket).zfill(6)
        for idx, d_ticket in enumerate(drawn_tickets, start=1):
            d_str = str(d_ticket).zfill(6)
            if ticket == d_ticket:
                matched.append(ticket)
                unit_val = prize_map.get(idx, 0.0)
                awarded_tiers.append(
                    {
                        "tier": spec.tier_labels.get(idx, f"{idx}º Prêmio"),
                        "multiplier": 1,
                        "unit_prize": unit_val,
                        "total_prize": unit_val,
                    }
                )
                estimated_prize += unit_val
            elif t_str[-4:] == d_str[-4:]:
                derived_notes.append(f"Milhar do {idx}º prêmio ({d_str[-4:]})")
            elif t_str[-3:] == d_str[-3:]:
                derived_notes.append(f"Centena do {idx}º prêmio ({d_str[-3:]})")
            elif t_str[-2:] == d_str[-2:]:
                derived_notes.append(f"Dezena do {idx}º prêmio ({d_str[-2:]})")

    return {
        "numbers": bet_tickets,
        "matched": matched,
        "hits": len(matched),
        "trevos": [],
        "matched_trevos": [],
        "is_winner": len(awarded_tiers) > 0,
        "awarded_tiers": awarded_tiers,
        "derived_matches": derived_notes[:6],
        "estimated_prize": round(estimated_prize, 2),
        "second_draw": None,
    }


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
    if spec.draw_type == "columns":
        return _check_supersete(spec, bet_numbers, drawn_numbers, rateio)
    if spec.draw_type == "tickets":
        return _check_federal(spec, bet_numbers, drawn_numbers, rateio)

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

    if spec.draw_type == "tickets":
        results: list[dict[str, Any]] = []
        seen_t: set[int] = set()
        while len(results) < quantity:
            t = _RNG.randint(0, 99999)
            if t in seen_t:
                continue
            seen_t.add(t)
            results.append(
                {
                    "numbers": [t],
                    "trevos": [],
                    "evens": 0,
                    "odds": 0,
                    "sum": t,
                    "cost": spec.base_price,
                }
            )
        return results

    if spec.draw_type == "columns":
        digits = list(range(10))
        excluded_digits = set(int(d) for d in (excluded_numbers or []) if 0 <= int(d) <= 9)
        avail_digits = [d for d in digits if d not in excluded_digits] or digits
        games_col: list[list[int]] = []
        seen_col: set[tuple[int, ...]] = set()
        attempts = 0
        while len(games_col) < quantity and attempts < quantity * 50:
            attempts += 1
            if weights:
                w = [max(0.1, float(weights.get(d, 1.0))) for d in avail_digits]
                combo = [_RNG.choices(avail_digits, weights=w, k=1)[0] for _ in range(7)]
            else:
                combo = [_RNG.choice(avail_digits) for _ in range(7)]
            tup = tuple(combo)
            if tup not in seen_col:
                seen_col.add(tup)
                games_col.append(combo)
        return [
            {
                "numbers": g,
                "trevos": [],
                "evens": sum(1 for d in g if d % 2 == 0),
                "odds": sum(1 for d in g if d % 2 != 0),
                "sum": sum(g),
                "cost": spec.base_price,
            }
            for g in games_col
        ]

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
            if attempts < max_attempts * 0.85 and not passes_balance(combo):
                continue
            seen.add(tup)
            games.append(combo)

    results = []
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

    if spec.draw_type == "tickets":
        bet_tickets = normalize_numbers(spec, bet_numbers)
        if not bet_tickets:
            raise ValueError("Informe um número de bilhete para simular.")
        target = bet_tickets[0]
        winning_draws = 0
        hit_distribution: dict[int, int] = {0: 0}
        sample_winners: list[dict[str, Any]] = []
        for i in range(1, iterations + 1):
            drawn = _RNG.sample(range(100000), 5)
            if target in drawn:
                tier = drawn.index(target) + 1
                hit_distribution[tier] = hit_distribution.get(tier, 0) + 1
                winning_draws += 1
                if len(sample_winners) < 10:
                    sample_winners.append({"draw_index": i, "hits": 1, "drawn": drawn, "matched": [target]})
            else:
                hit_distribution[0] += 1
        unit_cost = spec.base_price
        return {
            "modality": spec.id,
            "iterations": iterations,
            "bet_numbers": [target],
            "unit_cost": unit_cost,
            "total_spent": round(unit_cost * iterations, 2),
            "winning_draws": winning_draws,
            "win_rate_pct": round((winning_draws / iterations) * 100.0, 4),
            "best_hits": 1 if winning_draws else 0,
            "best_draw": sample_winners[0]["drawn"] if sample_winners else [],
            "hit_distribution": {str(k): v for k, v in sorted(hit_distribution.items())},
            "sample_winners": sample_winners,
        }

    if spec.draw_type == "columns":
        bet_cols = normalize_numbers(spec, bet_numbers)
        if len(bet_cols) != 7:
            raise ValueError("Super Sete exige 7 dígitos (1 por coluna) para simular.")
        hit_distribution = {}
        winning_draws = 0
        best_hits = 0
        best_draw: list[int] = []
        sample_winners = []
        prize_set = set(spec.prize_hits)
        for i in range(1, iterations + 1):
            drawn = [_RNG.randint(0, 9) for _ in range(7)]
            hits = sum(1 for a, b in zip(bet_cols, drawn) if a == b)
            hit_distribution[hits] = hit_distribution.get(hits, 0) + 1
            if hits > best_hits:
                best_hits = hits
                best_draw = drawn
            if hits in prize_set:
                winning_draws += 1
                if len(sample_winners) < 10:
                    sample_winners.append(
                        {
                            "draw_index": i,
                            "hits": hits,
                            "drawn": drawn,
                            "matched": [bet_cols[idx] for idx in range(7) if bet_cols[idx] == drawn[idx]],
                        }
                    )
        return {
            "modality": spec.id,
            "iterations": iterations,
            "bet_numbers": bet_cols,
            "unit_cost": spec.base_price,
            "total_spent": round(spec.base_price * iterations, 2),
            "winning_draws": winning_draws,
            "win_rate_pct": round((winning_draws / iterations) * 100.0, 4),
            "best_hits": best_hits,
            "best_draw": best_draw,
            "hit_distribution": {str(k): v for k, v in sorted(hit_distribution.items(), reverse=True)},
            "sample_winners": sample_winners,
        }

    bet_norm = normalize_numbers(spec, bet_numbers)
    if len(bet_norm) < spec.min_pick or len(bet_norm) > spec.max_pick:
        raise ValueError(
            f"Quantidade de dezenas ({len(bet_norm)}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})."
        )

    bet_set = set(bet_norm)
    pool = list(range(spec.min_num, spec.max_num + 1))
    draw_k = spec.draw_count
    prize_set = set(spec.prize_hits)

    hit_distribution = {}
    winning_draws = 0
    best_hits = 0
    best_draw = []
    sample_winners = []

    b_trevos = set(normalize_trevos(spec, bet_trevos)) if spec.trevos_max > 0 else set()
    t_pool = list(range(1, spec.trevos_max + 1)) if spec.trevos_max > 0 else []

    for i in range(1, iterations + 1):
        drawn = _RNG.sample(pool, draw_k)
        hits = sum(1 for n in drawn if n in bet_set)
        hit_distribution[hits] = hit_distribution.get(hits, 0) + 1

        if hits > best_hits:
            best_hits = hits
            best_draw = sorted(drawn)

        if spec.id == "maismilionaria":
            d_trevos = set(_RNG.sample(t_pool, spec.trevos_pick))
            t_hits = sum(1 for t in d_trevos if t in b_trevos)
            faixa, _label = _maismilionaria_tier(hits, t_hits)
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
