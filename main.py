import argparse
import sys
from pathlib import Path
from greencart.loader import load_inventory
from greencart.algorithms import build_candidates, solve_dp, solve_greedy
from greencart.models import RestockPlan

BASE_DIR = Path(__file__).resolve().parent


def print_plan(plan: RestockPlan) -> None:
    print(f"\n--- {plan.algorithm} ---")
    if not plan.selected:
        print("No items selected for restocking.")
    else:
        print(f"{'SKU':<7} {'Item':<22} {'Shortfall':>9} {'Packs':>6} {'Cost(Rs)':>9} {'Value':>8}")
        print("-" * 66)
        for c in plan.selected:
            print(
                f"{c.item.item_id:<7} {c.item.name:<22} {c.shortfall:>9} "
                f"{c.packs_needed:>6} {c.order_cost:>9} {c.value:>8}"
            )
    print(
        f"Total Cost: Rs {plan.total_cost} / Rs {plan.budget_cap} "
        f"(Unused: Rs {plan.unused_budget}) | Total Priority Value: {plan.total_value}"
    )


def run_case(title: str, csv_path: Path, interval_days: int, budget_cap: int) -> None:
    print(f"\n{'=' * 66}")
    print(f"CASE: {title}")
    print(f"File: {csv_path} | Delivery Interval: {interval_days} days | Budget Cap: Rs {budget_cap}")
    print("=" * 66)

    try:
        items = load_inventory(csv_path)
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"Error loading inventory from '{csv_path}': {exc}", file=sys.stderr)
        sys.exit(1)

    candidates = build_candidates(items, interval_days)
    print(f"Loaded {len(items)} items -> {len(candidates)} need restocking.")

    if not candidates:
        print("All items already have enough stock for the next delivery cycle.")
        return

    dp_plan = solve_dp(candidates, budget_cap)
    greedy_plan = solve_greedy(candidates, budget_cap)

    print_plan(dp_plan)
    print_plan(greedy_plan)

    diff = dp_plan.total_value - greedy_plan.total_value
    if diff > 0:
        print(f"\nComparison: DP outperforms Greedy by +{diff} priority value.")
    elif diff == 0:
        print("\nComparison: DP and Greedy tied on priority value.")
    else:
        print(f"\nComparison: Greedy exceeded DP by +{-diff} (unexpected—check inputs).")


def main() -> None:
    parser = argparse.ArgumentParser(description="GreenCart Store Restocking Optimizer")
    parser.add_argument("--file", type=Path, help="Path to a single inventory CSV")
    parser.add_argument("--days", type=int, default=3, help="Days until next delivery (must be > 0)")
    parser.add_argument("--budget", type=int, default=2000, help="Restock budget cap in INR (must be >= 0)")
    args = parser.parse_args()

    if args.days <= 0:
        print("Error: --days must be greater than 0.", file=sys.stderr)
        sys.exit(2)
    if args.budget < 0:
        print("Error: --budget cannot be negative.", file=sys.stderr)
        sys.exit(2)

    if args.file:
        csv_path = args.file if args.file.is_absolute() else (Path.cwd() / args.file)
        run_case("Custom Run", csv_path, args.days, args.budget)
        return

    # Default: Run all 3 rubric demo cases (2 normal + 1 edge), resolved relative to main.py
    data_dir = BASE_DIR / "data"
    run_case("Normal Case 1 — Standard 3-Day Restock", data_dir / "normal_standard.csv", 3, 2000)
    run_case("Normal Case 2 — Weekend Peak (DP Beats Greedy)", data_dir / "normal_peak.csv", 3, 1000)
    run_case("Edge Case — Tight Budget (No Pack Fits)", data_dir / "edge_tight_cap.csv", 3, 200)


if __name__ == "__main__":
    main()