from __future__ import annotations

import unittest

from app.lotteries import bet_cost, check_single_game, generate_games, get_spec, probability_table, simulate_draws


class LotteriesTests(unittest.TestCase):
    def test_bet_cost_megasena(self) -> None:
        spec = get_spec("megasena")
        self.assertEqual(bet_cost(spec, 6), 6.0)
        self.assertEqual(bet_cost(spec, 7), 42.0)

    def test_check_single_game_multi_bet(self) -> None:
        spec = get_spec("megasena")
        rateio = [
            {"descricaoFaixa": "6 acertos", "valorPremio": 1000000.0},
            {"descricaoFaixa": "5 acertos", "valorPremio": 50000.0},
            {"descricaoFaixa": "4 acertos", "valorPremio": 1000.0},
        ]
        res = check_single_game(
            spec,
            [1, 2, 3, 4, 5, 10, 20],
            [1, 2, 3, 4, 5, 6],
            rateio=rateio,
        )
        self.assertTrue(res["is_winner"])
        self.assertEqual(res["hits"], 5)
        # 7 numbers with 5 hits -> 2 quinas + 5 quadras
        self.assertEqual(res["estimated_prize"], 105000.0)

    def test_generate_games_constraints(self) -> None:
        spec = get_spec("lotofacil")
        games = generate_games(
            spec,
            pick_count=15,
            quantity=5,
            fixed_numbers=[1, 2, 3],
            excluded_numbers=[24, 25],
            even_odd_balance="balanced",
        )
        self.assertEqual(len(games), 5)
        for g in games:
            nums = g["numbers"]
            self.assertEqual(len(nums), 15)
            self.assertTrue({1, 2, 3}.issubset(nums))
            self.assertFalse({24, 25} & set(nums))

    def test_simulate_and_probabilities(self) -> None:
        spec = get_spec("quina")
        probs = probability_table(spec, 5)
        self.assertEqual(len(probs), 4)
        sim = simulate_draws(spec, bet_numbers=[1, 2, 3, 4, 5], iterations=50)
        self.assertEqual(sim["iterations"], 50)


if __name__ == "__main__":
    unittest.main()
