import math
from greencart.models import Item, RestockCandidate, RestockPlan


def build_candidates(items: list[Item], interval_days: int) -> list[RestockCandidate]:
    """
    Step 1: Filter the store catalog down to items that will run short
    before the next supplier delivery, and calculate their restock cost & priority.
    """
    if interval_days <= 0:
        return []

    candidates: list[RestockCandidate] = []
    for item in items:
        # How many units we expect to sell before the next delivery truck arrives
        projected_demand = math.ceil(item.daily_sales_rate * interval_days)
        shortfall = max(0, projected_demand - item.current_stock)

        # Skip items that already have enough stock on the shelf
        if shortfall == 0:
            continue

        # Suppliers only sell in whole packs, so round up to the nearest pack
        packs_needed = math.ceil(shortfall / item.pack_size)
        order_cost = packs_needed * item.pack_cost

        # Priority score = lost revenue at risk * how essential the item is
        priority_score = round(shortfall * item.unit_price * item.essential_weight)

        candidates.append(
            RestockCandidate(
                item=item,
                projected_demand=projected_demand,
                shortfall=shortfall,
                packs_needed=packs_needed,
                order_cost=order_cost,
                value=priority_score,
            )
        )
    return candidates


def solve_dp(candidates: list[RestockCandidate], budget_cap: int) -> RestockPlan:
    """
    Primary Algorithm: Exact 0/1 Knapsack Dynamic Programming with GCD Scaling.
    Guarantees the highest possible priority score within the budget cap.
    """
    n = len(candidates)
    safe_cap = max(0, budget_cap)
    if n == 0 or safe_cap == 0:
        return RestockPlan("0/1 Knapsack DP", [], 0, 0, safe_cap, safe_cap)

    # Smart Optimization (GCD Scaling):
    # If every pack costs a multiple of ₹100, we don't need to check ₹1, ₹2, ₹3...
    # Shrinking the table by the GCD gives the exact same answer much faster.
    positive_costs = [c.order_cost for c in candidates if c.order_cost > 0]
    step = math.gcd(*positive_costs) if positive_costs else 1
    scaled_cap = safe_cap // step

    # best_table[i][b] = max priority score using the first `i` items and budget `b * step`
    best_table = [[0] * (scaled_cap + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        item_cost = candidates[i - 1].order_cost // step
        item_value = candidates[i - 1].value

        for b in range(scaled_cap + 1):
            # Option 1: Skip this item (keep the best score from previous items)
            skip_value = best_table[i - 1][b]

            # Option 2: Take this item (if it fits in the current budget `b`)
            if item_cost <= b:
                take_value = best_table[i - 1][b - item_cost] + item_value
                best_table[i][b] = max(skip_value, take_value)
            else:
                best_table[i][b] = skip_value

    # Backtrack from the bottom-right corner to see which items were actually chosen
    selected: list[RestockCandidate] = []
    remaining_b = scaled_cap
    for i in range(n, 0, -1):
        # If the score changed compared to the row above, we must have picked item `i`
        if best_table[i][remaining_b] != best_table[i - 1][remaining_b]:
            chosen = candidates[i - 1]
            selected.append(chosen)
            remaining_b -= chosen.order_cost // step

    selected.reverse()

    total_cost = sum(c.order_cost for c in selected)
    total_value = best_table[n][scaled_cap]
    return RestockPlan(
        algorithm="0/1 Knapsack DP",
        selected=selected,
        total_cost=total_cost,
        total_value=total_value,
        budget_cap=safe_cap,
        unused_budget=safe_cap - total_cost,
    )


def solve_greedy(candidates: list[RestockCandidate], budget_cap: int) -> RestockPlan:
    """
    Baseline Algorithm: Greedy by Value-to-Cost Ratio. Time: O(N log N).
    Fast and intuitive, but can leave awkward unused cash that buys nothing.
    """
    safe_cap = max(0, budget_cap)
    if not candidates or safe_cap == 0:
        return RestockPlan("Greedy (Value/Cost Ratio)", [], 0, 0, safe_cap, safe_cap)

    # Rank items by "bang for the buck" (priority points per rupee spent)
    def bang_for_buck(cand: RestockCandidate) -> tuple[float, int, int]:
        ratio = cand.value / cand.order_cost if cand.order_cost > 0 else float("inf")
        return (-ratio, -cand.value, cand.order_cost)

    ranked_items = sorted(candidates, key=bang_for_buck)

    # Walk down the ranked list and grab whatever still fits in the remaining budget
    selected: list[RestockCandidate] = []
    remaining = safe_cap
    for cand in ranked_items:
        if cand.order_cost <= remaining:
            selected.append(cand)
            remaining -= cand.order_cost

    total_cost = safe_cap - remaining
    total_value = sum(c.value for c in selected)
    return RestockPlan(
        algorithm="Greedy (Value/Cost Ratio)",
        selected=selected,
        total_cost=total_cost,
        total_value=total_value,
        budget_cap=safe_cap,
        unused_budget=remaining,
    )