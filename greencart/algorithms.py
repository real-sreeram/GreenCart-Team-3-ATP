import math
from greencart.models import Item, RestockCandidate, RestockPlan


def build_candidates(items: list[Item], interval_days: int) -> list[RestockCandidate]:
    """Compute shortfall, supplier order cost, and stockout-risk value for each item."""
    if interval_days <= 0:
        return []

    candidates: list[RestockCandidate] = []
    for item in items:
        projected_demand = math.ceil(item.daily_sales_rate * interval_days)
        shortfall = max(0, projected_demand - item.current_stock)
        if shortfall == 0:
            continue

        packs_needed = math.ceil(shortfall / item.pack_size)
        order_cost = packs_needed * item.pack_cost
        value = round(shortfall * item.unit_price * item.essential_weight)

        candidates.append(
            RestockCandidate(
                item=item,
                projected_demand=projected_demand,
                shortfall=shortfall,
                packs_needed=packs_needed,
                order_cost=order_cost,
                value=value,
            )
        )
    return candidates


def solve_dp(candidates: list[RestockCandidate], budget_cap: int) -> RestockPlan:
    """Primary algorithm: Exact 0/1 Knapsack Dynamic Programming. Time: O(N * B)."""
    n = len(candidates)
    safe_cap = max(0, budget_cap)
    if n == 0 or safe_cap == 0:
        return RestockPlan("0/1 Knapsack DP", [], 0, 0, safe_cap, safe_cap)

    dp = [[0] * (safe_cap + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        cost = candidates[i - 1].order_cost
        val = candidates[i - 1].value
        prev_row = dp[i - 1]
        curr_row = dp[i]
        for b in range(safe_cap + 1):
            best = prev_row[b]
            if cost <= b:
                take = prev_row[b - cost] + val
                if take > best:
                    best = take
            curr_row[b] = best

    # Backtrack to recover selected items
    selected: list[RestockCandidate] = []
    b = safe_cap
    for i in range(n, 0, -1):
        if dp[i][b] != dp[i - 1][b]:
            cand = candidates[i - 1]
            selected.append(cand)
            b -= cand.order_cost
    selected.reverse()

    total_cost = sum(c.order_cost for c in selected)
    total_value = dp[n][safe_cap]
    return RestockPlan(
        algorithm="0/1 Knapsack DP",
        selected=selected,
        total_cost=total_cost,
        total_value=total_value,
        budget_cap=safe_cap,
        unused_budget=safe_cap - total_cost,
    )


def solve_greedy(candidates: list[RestockCandidate], budget_cap: int) -> RestockPlan:
    """Baseline algorithm: Greedy by value-to-cost ratio. Time: O(N log N)."""
    safe_cap = max(0, budget_cap)
    if not candidates or safe_cap == 0:
        return RestockPlan("Greedy (Value/Cost Ratio)", [], 0, 0, safe_cap, safe_cap)

    ordered = sorted(
        candidates,
        key=lambda c: (-(c.value / c.order_cost), -c.value, c.order_cost),
    )

    selected: list[RestockCandidate] = []
    remaining = safe_cap
    for cand in ordered:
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