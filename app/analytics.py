from __future__ import annotations

import math
import threading
from collections import Counter
from itertools import combinations
from typing import Any

from .lotteries import ModalitySpec, check_single_game, normalize_numbers

_CACHE_LOCK = threading.Lock()
_ANALYTICS_CACHE: dict[tuple[str, str], dict[str, Any]] = {}

_PRIMES = frozenset({2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97})
_FIBONACCI = frozenset({1, 2, 3, 5, 8, 13, 21, 34, 55, 89})


def invalidate_analytics_cache(modality: str | None = None) -> None:
    with _CACHE_LOCK:
        if modality is None:
            _ANALYTICS_CACHE.clear()
        else:
            for key in [k for k in _ANALYTICS_CACHE if k[0] == modality]:
                _ANALYTICS_CACHE.pop(key, None)


def get_cached_analytics(modality: str, window_label: str) -> dict[str, Any] | None:
    with _CACHE_LOCK:
        return _ANALYTICS_CACHE.get((modality, window_label))


def set_cached_analytics(modality: str, window_label: str, payload: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _ANALYTICS_CACHE[(modality, window_label)] = payload


def _frame_numbers(spec: ModalitySpec) -> set[int]:
    cols = max(1, spec.grid_cols)
    pool_size = spec.max_num - spec.min_num + 1
    last_row = (pool_size - 1) // cols
    frame: set[int] = set()
    for n in range(spec.min_num, spec.max_num + 1):
        idx = n - spec.min_num
        row, col = divmod(idx, cols)
        if row == 0 or row == last_row or col == 0 or col == cols - 1:
            frame.add(n)
    return frame


def _percentile(sorted_vals: list[int], pct: float) -> int:
    if not sorted_vals:
        return 0
    pos = (len(sorted_vals) - 1) * pct
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[lo]
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo))


def _dist_list(counter: Counter[Any], total: int, label_fn: Any) -> list[dict[str, Any]]:
    if total <= 0:
        return []
    out = []
    for key, cnt in counter.most_common():
        out.append(
            {
                "key": key,
                "label": label_fn(key),
                "count": cnt,
                "pct": round((cnt / total) * 100.0, 2),
            }
        )
    return out


def _jackpot_summary(draws: list[dict[str, Any]]) -> dict[str, Any]:
    if not draws:
        return {
            "accumulation_rate_pct": 0.0,
            "max_prize": None,
            "avg_main_prize": 0.0,
            "recent_timeline": [],
        }

    acc_count = sum(1 for d in draws if d.get("acumulado"))
    main_prizes: list[float] = []
    max_entry: dict[str, Any] | None = None
    for d in draws:
        p = float(d.get("prize_main") or 0.0)
        w = int(d.get("winners_main") or 0)
        if p > 0:
            main_prizes.append(p)
            if max_entry is None or p > max_entry["value"]:
                max_entry = {
                    "contest": d["numero"],
                    "date": d.get("dataApuracao") or "",
                    "value": round(p, 2),
                    "winners": w,
                }

    recent = list(reversed(draws[:30]))
    timeline = [
        {
            "contest": d["numero"],
            "date": d.get("dataApuracao") or "",
            "estimated_prize": float(d.get("valorEstimadoProximoConcurso") or 0.0),
            "accumulated": bool(d.get("acumulado")),
            "winners_main": int(d.get("winners_main") or 0),
            "prize_main": float(d.get("prize_main") or 0.0),
        }
        for d in recent
    ]

    return {
        "accumulation_rate_pct": round((acc_count / len(draws)) * 100.0, 1),
        "max_prize": max_entry,
        "avg_main_prize": round(sum(main_prizes) / len(main_prizes), 2) if main_prizes else 0.0,
        "recent_timeline": timeline,
    }


def _compute_supersete_analytics(spec: ModalitySpec, draws: list[dict[str, Any]], window_label: str) -> dict[str, Any]:
    total = len(draws)
    col_counts: list[dict[int, int]] = [{d: 0 for d in range(10)} for _ in range(7)]
    col_last_seen: list[dict[int, int]] = [{} for _ in range(7)]
    overall_counts: dict[int, int] = {d: 0 for d in range(10)}
    sums: list[int] = []
    even_counter: Counter[int] = Counter()

    for idx, draw in enumerate(draws):
        nums = draw.get("dezenas") or []
        if len(nums) == 7:
            sums.append(sum(nums))
            even_counter[sum(1 for x in nums if x % 2 == 0)] += 1
        for c_idx, val in enumerate(nums[:7]):
            if 0 <= val <= 9:
                col_counts[c_idx][val] += 1
                overall_counts[val] += 1
                if val not in col_last_seen[c_idx]:
                    col_last_seen[c_idx][val] = idx

    columns = []
    for c_idx in range(7):
        digits = []
        for d in range(10):
            cnt = col_counts[c_idx][d]
            delay = col_last_seen[c_idx].get(d, total)
            digits.append(
                {
                    "digit": d,
                    "count": cnt,
                    "pct": round((cnt / total) * 100.0, 2) if total else 0.0,
                    "delay": delay,
                }
            )
        best = max(digits, key=lambda x: (x["count"], -x["digit"]))
        most_delayed = max(digits, key=lambda x: (x["delay"], -x["digit"]))
        columns.append(
            {
                "column": c_idx + 1,
                "best_digit": best["digit"],
                "most_delayed_digit": most_delayed["digit"],
                "digits": digits,
            }
        )

    frequencies = [
        {
            "number": d,
            "count": overall_counts[d],
            "pct": round((overall_counts[d] / (total * 7)) * 100.0, 2) if total else 0.0,
            "expected_count": round(total * 0.7, 1),
            "z_score": 0.0,
            "current_delay": min((col_last_seen[c].get(d, total) for c in range(7)), default=total),
            "avg_delay": 10.0,
            "max_delay": 0,
            "delay_pressure": 1.0,
            "heat": "neutral",
        }
        for d in range(10)
    ]

    sorted_sums = sorted(sums)
    return {
        "modality": spec.id,
        "draw_type": spec.draw_type,
        "window": window_label,
        "sample_size": total,
        "latest_contest": draws[0]["numero"] if draws else None,
        "oldest_contest": draws[-1]["numero"] if draws else None,
        "columns": columns,
        "frequencies": frequencies,
        "hottest": sorted(frequencies, key=lambda r: (-r["count"], r["number"]))[:5],
        "coldest": sorted(frequencies, key=lambda r: (r["count"], r["number"]))[:5],
        "most_delayed": sorted(frequencies, key=lambda r: (-r["current_delay"], r["number"]))[:5],
        "highest_pressure": frequencies[:5],
        "patterns": {
            "even_odd": _dist_list(even_counter, total, lambda k: f"{k}P / {7 - k}I"),
            "sum_stats": {
                "min": sorted_sums[0] if sorted_sums else 0,
                "max": sorted_sums[-1] if sorted_sums else 0,
                "mean": round(sum(sums) / len(sums), 1) if sums else 0.0,
                "median": _percentile(sorted_sums, 0.5),
                "p15": _percentile(sorted_sums, 0.15),
                "p85": _percentile(sorted_sums, 0.85),
                "histogram": [],
            },
        },
        "jackpots": _jackpot_summary(draws),
    }


def _compute_federal_analytics(spec: ModalitySpec, draws: list[dict[str, Any]], window_label: str) -> dict[str, Any]:
    total = len(draws)
    end_digit_counter: Counter[int] = Counter()
    final_two_counter: Counter[str] = Counter()
    first_prize_end_counter: Counter[int] = Counter()

    for draw in draws:
        tickets = draw.get("dezenas") or []
        for idx, t in enumerate(tickets):
            t_str = str(t).zfill(6)
            last_d = int(t_str[-1])
            end_digit_counter[last_d] += 1
            final_two_counter[t_str[-2:]] += 1
            if idx == 0:
                first_prize_end_counter[last_d] += 1

    end_digits = [
        {
            "number": d,
            "count": end_digit_counter[d],
            "first_prize_count": first_prize_end_counter[d],
            "pct": round((end_digit_counter[d] / max(1, total * 5)) * 100.0, 2),
        }
        for d in range(10)
    ]
    top_dezenas = [{"dezena": k, "count": v} for k, v in final_two_counter.most_common(15)]

    return {
        "modality": spec.id,
        "draw_type": spec.draw_type,
        "window": window_label,
        "sample_size": total,
        "latest_contest": draws[0]["numero"] if draws else None,
        "oldest_contest": draws[-1]["numero"] if draws else None,
        "end_digits": end_digits,
        "top_final_dezenas": top_dezenas,
        "frequencies": [
            {
                "number": d["number"],
                "count": d["count"],
                "pct": d["pct"],
                "expected_count": round(total * 0.5, 1),
                "z_score": 0.0,
                "current_delay": 0,
                "avg_delay": 2.0,
                "max_delay": 0,
                "delay_pressure": 1.0,
                "heat": "neutral",
            }
            for d in end_digits
        ],
        "hottest": sorted(end_digits, key=lambda x: (-x["count"], x["number"]))[:5],
        "coldest": sorted(end_digits, key=lambda x: (x["count"], x["number"]))[:5],
        "most_delayed": [],
        "highest_pressure": [],
        "jackpots": _jackpot_summary(draws),
    }


def compute_full_analytics(
    spec: ModalitySpec,
    draws: list[dict[str, Any]],
    window_label: str = "all",
) -> dict[str, Any]:
    if spec.draw_type == "columns":
        return _compute_supersete_analytics(spec, draws, window_label)
    if spec.draw_type == "tickets":
        return _compute_federal_analytics(spec, draws, window_label)

    total_draws = len(draws)
    pool_nums = list(range(spec.min_num, spec.max_num + 1))
    pool_size = len(pool_nums)
    midpoint = (spec.min_num + spec.max_num) / 2.0
    frame_set = _frame_numbers(spec)

    freq: dict[int, int] = {n: 0 for n in pool_nums}
    last_contest_seen: dict[int, int] = {}
    last_idx_seen: dict[int, int] = {}
    gaps: dict[int, list[int]] = {n: [] for n in pool_nums}
    prev_pos: dict[int, int] = {}

    # Chronological walk (oldest -> newest) for accurate gaps & cycle tracking
    cycle_seen: set[int] = set()
    cycle_lengths: list[int] = []
    cur_cycle_draws = 0

    even_counter: Counter[int] = Counter()
    low_counter: Counter[int] = Counter()
    frame_counter: Counter[int] = Counter()
    prime_counter: Counter[int] = Counter()
    fib_counter: Counter[int] = Counter()
    repeat_counter: Counter[int] = Counter()
    consec_counter: Counter[int] = Counter()
    ending_counter: Counter[int] = Counter()
    sums: list[int] = []

    pair_counter: Counter[tuple[int, int]] = Counter()
    triplet_counter: Counter[tuple[int, int, int]] = Counter()
    triplet_cutoff_idx = max(0, total_draws - 300) if spec.draw_count >= 12 else 0

    prev_drawn_set: set[int] | None = None
    chronological = list(reversed(draws))

    for c_idx, d in enumerate(chronological):
        nums = sorted(n for n in d.get("dezenas", []) if spec.min_num <= n <= spec.max_num)
        contest_num = int(d.get("numero") or 0)
        cur_cycle_draws += 1

        evens = 0
        lows = 0
        frames = 0
        primes = 0
        fibs = 0
        draw_sum = 0
        consec = 0

        for i, n in enumerate(nums):
            freq[n] += 1
            last_contest_seen[n] = contest_num
            last_idx_seen[n] = c_idx
            if n in prev_pos:
                gaps[n].append(c_idx - prev_pos[n])
            prev_pos[n] = c_idx

            cycle_seen.add(n)
            draw_sum += n
            if n % 2 == 0:
                evens += 1
            if n <= midpoint:
                lows += 1
            if n in frame_set:
                frames += 1
            if n in _PRIMES:
                primes += 1
            if n in _FIBONACCI:
                fibs += 1
            ending_counter[n % 10] += 1
            if i > 0 and n == nums[i - 1] + 1:
                consec += 1

        if len(cycle_seen) == pool_size:
            cycle_lengths.append(cur_cycle_draws)
            cycle_seen.clear()
            cur_cycle_draws = 0

        if nums:
            sums.append(draw_sum)
            even_counter[evens] += 1
            low_counter[lows] += 1
            frame_counter[frames] += 1
            prime_counter[primes] += 1
            fib_counter[fibs] += 1
            consec_counter[consec] += 1

            num_set = set(nums)
            if prev_drawn_set is not None:
                repeat_counter[len(num_set & prev_drawn_set)] += 1
            prev_drawn_set = num_set

            for a, b in combinations(nums, 2):
                pair_counter[(a, b)] += 1
            if c_idx >= triplet_cutoff_idx and len(nums) <= 20:
                for a, b, c in combinations(nums, 3):
                    triplet_counter[(a, b, c)] += 1

    # Per-number stats
    expected_count = (total_draws * spec.draw_count) / pool_size if total_draws else 0.0
    p_hit = spec.draw_count / pool_size
    std_dev = math.sqrt(total_draws * p_hit * (1.0 - p_hit)) if total_draws else 1.0

    frequencies: list[dict[str, Any]] = []
    chi_sq = 0.0
    for n in pool_nums:
        cnt = freq[n]
        if expected_count > 0:
            chi_sq += ((cnt - expected_count) ** 2) / expected_count
        z_score = round((cnt - expected_count) / std_dev, 2) if std_dev > 0 else 0.0
        cur_delay = (total_draws - 1 - last_idx_seen[n]) if n in last_idx_seen else total_draws
        g_list = gaps[n]
        avg_delay = round(sum(g_list) / len(g_list), 2) if g_list else round(pool_size / spec.draw_count, 2)
        max_delay = max(max(g_list, default=0), cur_delay)
        pressure = round(cur_delay / avg_delay, 2) if avg_delay > 0 else 1.0

        if pressure >= 2.0:
            heat = "overdue"
        elif z_score >= 1.2:
            heat = "hot"
        elif z_score >= 0.35:
            heat = "warm"
        elif z_score <= -1.2:
            heat = "cold"
        else:
            heat = "neutral"

        frequencies.append(
            {
                "number": n,
                "count": cnt,
                "pct": round((cnt / total_draws) * 100.0, 2) if total_draws else 0.0,
                "expected_count": round(expected_count, 1),
                "z_score": z_score,
                "current_delay": cur_delay,
                "avg_delay": avg_delay,
                "max_delay": max_delay,
                "delay_pressure": pressure,
                "last_contest": last_contest_seen.get(n),
                "heat": heat,
            }
        )

    df = max(1, pool_size - 1)
    uniformity = max(0.0, min(100.0, round(100.0 - max(0.0, ((chi_sq / df) - 0.65) * 18.0), 1))) if total_draws else 100.0

    missing_cycle = sorted(n for n in pool_nums if n not in cycle_seen)
    cycle_info = {
        "completed_cycles": len(cycle_lengths),
        "avg_length": round(sum(cycle_lengths) / len(cycle_lengths), 1) if cycle_lengths else None,
        "min_length": min(cycle_lengths) if cycle_lengths else None,
        "max_length": max(cycle_lengths) if cycle_lengths else None,
        "current_cycle_num": len(cycle_lengths) + 1,
        "current_cycle_draws": cur_cycle_draws,
        "drawn_in_cycle": len(cycle_seen),
        "pool_size": pool_size,
        "progress_pct": round((len(cycle_seen) / pool_size) * 100.0, 1),
        "missing_numbers": missing_cycle,
    }

    # Sum histogram (8 bins)
    sorted_sums = sorted(sums)
    sum_hist: list[dict[str, Any]] = []
    if sorted_sums:
        s_min, s_max = sorted_sums[0], sorted_sums[-1]
        span = max(1, s_max - s_min + 1)
        bins = 8
        step = max(1, math.ceil(span / bins))
        buckets: list[tuple[int, int, int]] = []
        cur_lo = s_min
        while cur_lo <= s_max:
            cur_hi = cur_lo + step - 1
            c_in = sum(1 for v in sorted_sums if cur_lo <= v <= cur_hi)
            buckets.append((cur_lo, cur_hi, c_in))
            cur_lo = cur_hi + 1
        sum_hist = [
            {
                "range": f"{lo}–{hi}",
                "lo": lo,
                "hi": hi,
                "count": cnt,
                "pct": round((cnt / len(sorted_sums)) * 100.0, 2),
            }
            for lo, hi, cnt in buckets
        ]

    # Top partners per number
    partners_map: dict[int, list[tuple[int, int]]] = {n: [] for n in pool_nums}
    for (a, b), cnt in pair_counter.items():
        partners_map[a].append((b, cnt))
        partners_map[b].append((a, cnt))
    partners = {
        str(n): [{"number": p, "count": c} for p, c in sorted(lst, key=lambda x: (-x[1], x[0]))[:5]]
        for n, lst in partners_map.items()
    }

    # Trevos analytics for +Milionária
    trevos_stats = None
    if spec.trevos_max > 0:
        t_freq = {t: 0 for t in range(1, spec.trevos_max + 1)}
        t_last: dict[int, int] = {}
        for idx, d in enumerate(draws):
            for t in d.get("trevos", []):
                if t in t_freq:
                    t_freq[t] += 1
                    if t not in t_last:
                        t_last[t] = idx
        trevos_stats = [
            {
                "trevo": t,
                "count": t_freq[t],
                "pct": round((t_freq[t] / total_draws) * 100.0, 1) if total_draws else 0.0,
                "delay": t_last.get(t, total_draws),
            }
            for t in range(1, spec.trevos_max + 1)
        ]

    # Grid row/col heatmap
    cols = max(1, spec.grid_cols)
    num_rows = math.ceil(pool_size / cols)
    row_totals = [0] * num_rows
    col_totals = [0] * cols
    for f_item in frequencies:
        idx = f_item["number"] - spec.min_num
        r, c = divmod(idx, cols)
        row_totals[r] += f_item["count"]
        col_totals[c] += f_item["count"]
    total_hits = sum(row_totals) or 1

    even_dist = _dist_list(even_counter, total_draws, lambda k: f"{k}P / {spec.draw_count - k}I")
    low_dist = _dist_list(low_counter, total_draws, lambda k: f"{k}B / {spec.draw_count - k}A")
    frame_dist = _dist_list(frame_counter, total_draws, lambda k: f"{k}M / {spec.draw_count - k}C")
    prime_dist = _dist_list(prime_counter, total_draws, lambda k: f"{k} primos")
    fib_dist = _dist_list(fib_counter, total_draws, lambda k: f"{k} Fibonacci")
    repeat_dist = _dist_list(repeat_counter, max(0, total_draws - 1), lambda k: f"{k} repetidas")
    consec_dist = _dist_list(consec_counter, total_draws, lambda k: f"{k} consecutivos")

    endings = [
        {
            "digit": d,
            "count": ending_counter[d],
            "pct": round((ending_counter[d] / max(1, total_draws * spec.draw_count)) * 100.0, 2),
        }
        for d in range(10)
    ]

    return {
        "modality": spec.id,
        "draw_type": spec.draw_type,
        "window": window_label,
        "sample_size": total_draws,
        "latest_contest": draws[0]["numero"] if draws else None,
        "oldest_contest": draws[-1]["numero"] if draws else None,
        "expected_frequency": round(expected_count, 2),
        "chi_square": {
            "statistic": round(chi_sq, 2),
            "df": df,
            "uniformity_score_pct": uniformity,
        },
        "cycle": cycle_info,
        "frequencies": frequencies,
        "hottest": sorted(frequencies, key=lambda r: (-r["count"], r["number"]))[:12],
        "coldest": sorted(frequencies, key=lambda r: (r["count"], r["number"]))[:12],
        "most_delayed": sorted(frequencies, key=lambda r: (-r["current_delay"], r["number"]))[:12],
        "highest_pressure": sorted(frequencies, key=lambda r: (-r["delay_pressure"], r["number"]))[:12],
        "patterns": {
            "even_odd": even_dist,
            "low_high": low_dist,
            "frame_core": frame_dist,
            "primes": prime_dist,
            "fibonacci": fib_dist,
            "repeated_prev": repeat_dist,
            "consecutives": consec_dist,
            "endings": endings,
            "golden": {
                "even_mode": even_dist[0]["key"] if even_dist else round(spec.draw_count / 2),
                "low_mode": low_dist[0]["key"] if low_dist else round(spec.draw_count / 2),
                "frame_mode": frame_dist[0]["key"] if frame_dist else round(spec.draw_count * len(frame_set) / pool_size),
                "repeat_mode": repeat_dist[0]["key"] if repeat_dist else round((spec.draw_count ** 2) / pool_size),
            },
            "sum_stats": {
                "min": sorted_sums[0] if sorted_sums else 0,
                "max": sorted_sums[-1] if sorted_sums else 0,
                "mean": round(sum(sums) / len(sums), 1) if sums else 0.0,
                "median": _percentile(sorted_sums, 0.5),
                "p15": _percentile(sorted_sums, 0.15),
                "p85": _percentile(sorted_sums, 0.85),
                "histogram": sum_hist,
            },
            "grid_heatmap": {
                "rows": [{"row": i + 1, "pct": round((v / total_hits) * 100.0, 2)} for i, v in enumerate(row_totals)],
                "cols": [{"col": i + 1, "pct": round((v / total_hits) * 100.0, 2)} for i, v in enumerate(col_totals)],
            },
        },
        "cooccurrence": {
            "top_pairs": [
                {
                    "numbers": [a, b],
                    "count": cnt,
                    "pct": round((cnt / total_draws) * 100.0, 2) if total_draws else 0.0,
                }
                for (a, b), cnt in pair_counter.most_common(20)
            ],
            "top_triplets": [
                {
                    "numbers": [a, b, c],
                    "count": cnt,
                }
                for (a, b, c), cnt in triplet_counter.most_common(12)
            ],
            "partners": partners,
        },
        "trevos": trevos_stats,
        "jackpots": _jackpot_summary(draws),
    }


def backtest_all_time(
    spec: ModalitySpec,
    bet_numbers: list[int],
    draws: list[dict[str, Any]],
    *,
    bet_trevos: list[int] | None = None,
) -> dict[str, Any]:
    """Scan all historical contests in DB against a single bet in milliseconds."""
    bet = normalize_numbers(spec, bet_numbers)
    if spec.draw_type == "set":
        if len(bet) < spec.min_pick or len(bet) > spec.max_pick:
            raise ValueError(
                f"Quantidade de dezenas ({len(bet)}) inválida para {spec.name} ({spec.min_pick}..{spec.max_pick})."
            )
    elif spec.draw_type == "columns":
        if len(bet) != 7:
            raise ValueError("Super Sete exige 7 dígitos (1 por coluna).")

    bet_set = set(bet)
    wins = 0
    total_prize = 0.0
    best_hits = 0
    ever_hit_jackpot: dict[str, Any] | None = None
    hits_breakdown: Counter[int] = Counter()
    top_matches: list[dict[str, Any]] = []

    prize_set = set(spec.prize_hits)

    for d in draws:
        drawn = d.get("dezenas") or []
        if spec.draw_type == "set":
            matched = [n for n in bet if n in set(drawn)]
            hits = len(matched)
            hits_breakdown[hits] += 1
            if hits > best_hits:
                best_hits = hits

            # Only invoke full rateio/multi-bet checker when needed (wins or 2nd draw)
            needs_check = (hits in prize_set) or (len(bet) > spec.min_pick and hits >= min(spec.prize_hits))
            if spec.has_second_draw and d.get("dezenas_segundo_sorteio"):
                h2 = len(bet_set & set(d["dezenas_segundo_sorteio"]))
                if h2 in prize_set:
                    needs_check = True

            if needs_check:
                res = check_single_game(
                    spec,
                    bet,
                    drawn,
                    second_drawn_numbers=d.get("dezenas_segundo_sorteio") or None,
                    bet_trevos=bet_trevos,
                    drawn_trevos=d.get("trevos") or [],
                    rateio=d.get("listaRateioPremio") or [],
                )
                if res["is_winner"]:
                    wins += 1
                    total_prize += res["estimated_prize"]
                    if hits >= spec.draw_count and ever_hit_jackpot is None:
                        ever_hit_jackpot = {"contest": d["numero"], "date": d.get("dataApuracao") or ""}
                    top_matches.append(
                        {
                            "contest": d["numero"],
                            "date": d.get("dataApuracao") or "",
                            "drawn": drawn,
                            "hits": res["hits"],
                            "matched": res["matched"],
                            "is_winner": True,
                            "awarded_tiers": res["awarded_tiers"],
                            "estimated_prize": res["estimated_prize"],
                        }
                    )
        else:
            res = check_single_game(
                spec,
                bet,
                drawn,
                rateio=d.get("listaRateioPremio") or [],
            )
            hits = res["hits"]
            hits_breakdown[hits] += 1
            if hits > best_hits:
                best_hits = hits
            if res["is_winner"]:
                wins += 1
                total_prize += res["estimated_prize"]
                if (spec.draw_type == "columns" and hits == 7) or (spec.draw_type == "tickets" and hits >= 1):
                    if ever_hit_jackpot is None:
                        ever_hit_jackpot = {"contest": d["numero"], "date": d.get("dataApuracao") or ""}
                top_matches.append(
                    {
                        "contest": d["numero"],
                        "date": d.get("dataApuracao") or "",
                        "drawn": drawn,
                        "hits": hits,
                        "matched": res["matched"],
                        "is_winner": True,
                        "awarded_tiers": res["awarded_tiers"],
                        "estimated_prize": res["estimated_prize"],
                    }
                )

    top_matches.sort(key=lambda m: (-m["hits"], -m["contest"]))
    from .lotteries import bet_cost

    unit_cost = bet_cost(spec, len(bet) if spec.draw_type != "tickets" else 1, len(bet_trevos) if bet_trevos else 2)
    total_cost = round(unit_cost * len(draws), 2)
    roi_pct = round(((total_prize - total_cost) / total_cost) * 100.0, 2) if total_cost > 0 else 0.0

    return {
        "modality": spec.id,
        "contests_checked": len(draws),
        "wins": wins,
        "best_hits": best_hits,
        "ever_hit_jackpot": ever_hit_jackpot,
        "hits_breakdown": {str(k): v for k, v in sorted(hits_breakdown.items(), reverse=True)},
        "total_estimated_prize": round(total_prize, 2),
        "total_cost_if_played_all": total_cost,
        "roi_pct": roi_pct,
        "history": top_matches[:25],
    }
