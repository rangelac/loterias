from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.analytics import backtest_all_time, compute_full_analytics, invalidate_analytics_cache
from app.caixa_service import normalize_draw_payload
from app.lotteries import MODALITIES, any_prize_odds, check_single_game, get_spec, jackpot_odds, probability_table
from app.main import app
from app.optimizer import compute_opportunity_radar, generate_smart_strategy, score_game


def _sample_draws(modality: str, count: int = 35) -> list[dict]:
    spec = get_spec(modality)
    draws = []
    pool = list(range(spec.min_num, spec.max_num + 1))
    for i in range(count, 0, -1):
        # Deterministic rotating window across pool so cycle & patterns are rich
        start = (i * 3) % max(1, len(pool) - spec.draw_count)
        nums = sorted(pool[start : start + spec.draw_count])
        draws.append(
            {
                "modality": spec.id,
                "modality_name": spec.name,
                "numero": i,
                "dataApuracao": f"{(i % 28) + 1:02d}/11/2026",
                "data_iso": f"2026-11-{(i % 28) + 1:02d}",
                "dataProximoConcurso": "10/12/2026",
                "acumulado": i % 2 == 0,
                "dezenas": nums,
                "dezenas_segundo_sorteio": sorted(pool[(start + 2) % (len(pool) - spec.draw_count) : ((start + 2) % (len(pool) - spec.draw_count)) + spec.draw_count]) if spec.has_second_draw else [],
                "trevos": [1, 4] if spec.trevos_max > 0 else [],
                "extra_valor": "DEZEMBRO" if spec.extra_label else None,
                "localSorteio": "Espaço da Sorte",
                "nomeMunicipioUFSorteio": "SAO PAULO, SP",
                "valorEstimadoProximoConcurso": 15000000.0 if i == count else 5000000.0,
                "valorArrecadado": 25000000.0,
                "winners_main": 0 if i % 2 == 0 else 1,
                "prize_main": 0.0 if i % 2 == 0 else 12000000.0,
                "listaRateioPremio": [
                    {"faixa": 1, "descricaoFaixa": "6 acertos", "numeroDeGanhadores": 0 if i % 2 == 0 else 1, "valorPremio": 12000000.0},
                    {"faixa": 2, "descricaoFaixa": "5 acertos", "numeroDeGanhadores": 25, "valorPremio": 45000.0},
                    {"faixa": 3, "descricaoFaixa": "4 acertos", "numeroDeGanhadores": 1200, "valorPremio": 950.0},
                ],
            }
        )
    return draws


class V2EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_db_path = db.DB_PATH
        self._orig_disable_sync = os.environ.get("DISABLE_BACKGROUND_SYNC")
        os.environ["DISABLE_BACKGROUND_SYNC"] = "1"
        db.DB_PATH = str(Path(self._tmpdir.name) / "test_loterias.db")
        db.init_db()
        invalidate_analytics_cache()

    def tearDown(self) -> None:
        db.DB_PATH = self._orig_db_path
        if self._orig_disable_sync is None:
            os.environ.pop("DISABLE_BACKGROUND_SYNC", None)
        else:
            os.environ["DISABLE_BACKGROUND_SYNC"] = self._orig_disable_sync
        invalidate_analytics_cache()
        self._tmpdir.cleanup()

    def test_all_10_modalities_and_special_rules(self) -> None:
        self.assertEqual(len(MODALITIES), 10)
        ss = get_spec("supersete")
        self.assertEqual(ss.draw_type, "columns")
        ss_res = check_single_game(
            ss,
            [6, 1, 9, 7, 0, 8, 2],
            [6, 1, 9, 7, 8, 8, 7],
            rateio=[{"faixa": 3, "descricaoFaixa": "5 acertos", "valorPremio": 1500.0}],
        )
        self.assertEqual(ss_res["hits"], 5)
        self.assertTrue(ss_res["is_winner"])
        self.assertEqual(len(probability_table(ss, 7)), 5)

        fed = get_spec("federal")
        self.assertEqual(fed.draw_type, "tickets")
        fed_res = check_single_game(
            fed,
            [42046],
            [42046, 6564, 53708, 18061, 530],
            rateio=[{"faixa": 1, "descricaoFaixa": "1º Prêmio", "valorPremio": 500000.0}],
        )
        self.assertTrue(fed_res["is_winner"])
        self.assertEqual(fed_res["estimated_prize"], 500000.0)
        self.assertIsNotNone(jackpot_odds(get_spec("megasena")))
        self.assertIsNotNone(any_prize_odds(get_spec("lotofacil")))

    def test_normalizer_handles_bulk_and_official_schemas(self) -> None:
        dupla = get_spec("duplasena")
        bulk_dupla = {
            "concurso": 3041,
            "data": "07/12/2026",
            "dezenas": ["02", "05", "24", "29", "36", "42", "08", "16", "28", "41", "43", "50"],
            "acumulou": True,
            "valorEstimadoProximoConcurso": 19500000.0,
            "premiacoes": [{"descricao": "6 acertos", "faixa": 1, "ganhadores": 0, "valorPremio": 0.0}],
        }
        norm_dupla = normalize_draw_payload(dupla, bulk_dupla)
        self.assertEqual(norm_dupla["numero"], 3041)
        self.assertEqual(norm_dupla["data_iso"], "2026-12-07")
        self.assertEqual(norm_dupla["dezenas"], [2, 5, 24, 29, 36, 42])
        self.assertEqual(norm_dupla["dezenas_segundo_sorteio"], [8, 16, 28, 41, 43, 50])
        self.assertTrue(norm_dupla["acumulado"])

        ss = get_spec("supersete")
        norm_ss = normalize_draw_payload(
            ss,
            {"concurso": 931, "data": "07/12/2026", "dezenas": ["6", "1", "9", "7", "8", "8", "7"]},
        )
        self.assertEqual(norm_ss["dezenas"], [6, 1, 9, 7, 8, 8, 7])

    def test_db_bulk_upsert_analytics_and_optimizer(self) -> None:
        spec = get_spec("megasena")
        draws = _sample_draws("megasena", 40)
        inserted = db.bulk_upsert_draws("megasena", draws)
        self.assertEqual(inserted, 40)

        rows, total = db.list_draws_from_db("megasena", limit=10, offset=0, search="40")
        self.assertEqual(total, 1)
        self.assertEqual(rows[0]["numero"], 40)

        all_draws = db.get_all_draws_for_analytics("megasena")
        self.assertEqual(len(all_draws), 40)

        analytics = compute_full_analytics(spec, all_draws, window_label="all")
        self.assertEqual(analytics["sample_size"], 40)
        self.assertIn("cycle", analytics)
        self.assertIn("sum_stats", analytics["patterns"])
        self.assertTrue(len(analytics["cooccurrence"]["top_pairs"]) > 0)

        # Backtest all-time
        bt = backtest_all_time(spec, all_draws[0]["dezenas"], all_draws)
        self.assertEqual(bt["contests_checked"], 40)
        self.assertIsNotNone(bt["ever_hit_jackpot"])

        # Score & Strategy Optimizer
        sc = score_game(spec, [4, 15, 27, 36, 44, 58], analytics, latest_draw=all_draws[0], all_draws=all_draws)
        self.assertIn(sc["grade"], ("S", "A", "B", "C", "D"))
        self.assertEqual(len(sc["criteria"]), 8)

        for strat in ("equilibrio_ouro", "ciclo_atraso", "quentes_afinidade", "anti_divisao", "fechamento_matematico"):
            res = generate_smart_strategy(
                spec,
                strategy=strat,
                pick_count=6,
                quantity=4,
                analytics=analytics,
                latest_draw=all_draws[0],
                all_draws=all_draws,
            )
            self.assertEqual(len(res["games"]), 4)
            if strat == "fechamento_matematico":
                self.assertIsNotNone(res["wheeling"])
                self.assertTrue(len(res["wheeling"]["coverage_report"]) > 0)

        radar = compute_opportunity_radar(db.get_dashboard_latest_draws())
        self.assertEqual(len(radar["items"]), 10)
        self.assertIn("best_ev_today", radar["highlights"])

    def test_fastapi_routes_and_seo(self) -> None:
        db.bulk_upsert_draws("megasena", _sample_draws("megasena", 25))
        with TestClient(app) as client:
            for path in ("/", "/loteria/megasena", "/sobre", "/privacidade", "/termos", "/jogo-responsavel", "/robots.txt", "/sitemap.xml", "/ads.txt", "/favicon.svg"):
                resp = client.get(path)
                self.assertEqual(resp.status_code, 200, f"Expected 200 on {path}")
                if path in ("/", "/loteria/megasena", "/privacidade"):
                    self.assertIn("ca-pub-8978289829739285", resp.text)

            self.assertIn(
                "google.com, pub-8978289829739285, DIRECT, f08c47fec0942fa0",
                client.get("/ads.txt").text,
            )

            self.assertEqual(client.get("/loteria/inexistente").status_code, 404)
            self.assertEqual(client.get("/api/health").json()["status"], "ok")
            self.assertEqual(len(client.get("/api/dashboard").json()["modalities"]), 10)
            self.assertEqual(client.get("/api/analytics/megasena?window=all").json()["sample_size"], 25)
            self.assertEqual(client.get("/api/history/megasena?limit=5").json()["total"], 25)

            sc_resp = client.post("/api/score", json={"modality": "megasena", "numbers": [5, 16, 24, 38, 47, 55]})
            self.assertEqual(sc_resp.status_code, 200)
            self.assertIn("total_score", sc_resp.json())

            opt_resp = client.post(
                "/api/optimize",
                json={"modality": "megasena", "strategy": "fechamento_matematico", "pick_count": 6, "quantity": 3},
            )
            self.assertEqual(opt_resp.status_code, 200)
            self.assertEqual(len(opt_resp.json()["games"]), 3)


if __name__ == "__main__":
    unittest.main()
