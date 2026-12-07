import unittest
from pathlib import Path
from greencart.loader import load_inventory
from greencart.algorithms import build_candidates, solve_dp, solve_greedy
from greencart.models import Item


class TestGreenCart(unittest.TestCase):
    def test_normal_standard_within_budget(self) -> None:
        items = load_inventory(Path("data/normal_standard.csv"))
        candidates = build_candidates(items, interval_days=3)
        dp_plan = solve_dp(candidates, budget_cap=2000)
        greedy_plan = solve_greedy(candidates, budget_cap=2000)

        self.assertLessEqual(dp_plan.total_cost, 2000)
        self.assertLessEqual(greedy_plan.total_cost, 2000)
        self.assertGreaterEqual(dp_plan.total_value, greedy_plan.total_value)

    def test_dp_beats_greedy_on_peak_case(self) -> None:
        items = load_inventory(Path("data/normal_peak.csv"))
        candidates = build_candidates(items, interval_days=3)
        dp_plan = solve_dp(candidates, budget_cap=1000)
        greedy_plan = solve_greedy(candidates, budget_cap=1000)

        self.assertEqual(dp_plan.total_cost, 1000)
        self.assertGreater(dp_plan.total_value, greedy_plan.total_value)

    def test_edge_tight_budget_returns_empty(self) -> None:
        items = load_inventory(Path("data/edge_tight_cap.csv"))
        candidates = build_candidates(items, interval_days=3)
        dp_plan = solve_dp(candidates, budget_cap=200)

        self.assertEqual(dp_plan.selected, [])
        self.assertEqual(dp_plan.total_cost, 0)
        self.assertEqual(dp_plan.total_value, 0)

    def test_edge_overstocked_items_skipped(self) -> None:
        items = [
            Item("SKU99", "Salt 1kg", "Pantry", current_stock=50, daily_sales_rate=2,
                 pack_size=10, pack_cost=200, unit_price=25, essential_weight=1.0)
        ]
        candidates = build_candidates(items, interval_days=3)
        self.assertEqual(candidates, [])


if __name__ == "__main__":
    unittest.main()