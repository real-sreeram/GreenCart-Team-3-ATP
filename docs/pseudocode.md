# GreenCart — Problem Decomposition & Pseudocode

This document describes **what the code does, in language-neutral pseudocode**, so a reader can follow the logic without reading Python. Every routine below mirrors a function in the repository (the file is named next to each heading). Assumptions referenced as **A#** are defined in [`assumptions.md`](assumptions.md); the formal comparison of the two algorithms is in [`algorithmanalysis.md`](algorithmanalysis.md).

**Contents**
1. [Problem formulation](#1-problem-formulation)
2. [Module decomposition & data flow](#2-module-decomposition--data-flow)
3. [Data structures](#3-data-structures)
4. [Pseudocode](#4-pseudocode)
   - 4.1 `load_inventory` · 4.2 `build_candidates` · 4.3 `solve_dp` · 4.4 `solve_greedy`
   - 4.5 Command-line driver · 4.6 Web API driver
5. [Worked trace (Weekend Peak)](#5-worked-trace-weekend-peak)
6. [Edge cases](#6-edge-cases)
7. [Complexity summary](#7-complexity-summary)
8. [Reference variants (not in the code)](#8-reference-variants-not-in-the-code)

---

## 1. Problem Formulation

| Symbol | Meaning |
| :-- | :-- |
| `T` | Days between deliveries. Fixed; no emergency restocks. |
| `B` | Budget cap for one cycle, **integer ₹** (stands in for cash / truck space / supplier limit). |
| Item `i` | Has `current_stock`, `daily_sales_rate`, `pack_size`, `pack_cost` (₹ per pack), `unit_price` (₹ per unit), `essential_weight` (1.5 essential · 1.0 standard · 0.8 discretionary). |

For each item:

```
projected_demand_i = ceil(daily_sales_rate_i × T)
shortfall_i        = max(0, projected_demand_i − current_stock_i)
packs_i            = ceil(shortfall_i / pack_size_i)          (whole packs only)
cost_i             = packs_i × pack_cost_i                    (integer ₹)
value_i            = round(shortfall_i × unit_price_i × essential_weight_i)
```

Items with `shortfall_i = 0` are not candidates. Let `C` be the set of candidates, `n = |C|`.

**Goal.** Choose a subset `S ⊆ C` that

```
maximise   Σ_{i∈S} value_i
subject to Σ_{i∈S} cost_i ≤ B
```

This is the **0/1 knapsack problem**: each candidate is bought whole (its full shortfall) or not at all (assumption **A12**).

## 2. Module Decomposition & Data Flow

```mermaid
flowchart TD
    A["CSV file<br/>data/*.csv"] --> B["load_inventory<br/>(loader.py)"]
    B -->|"list of Item"| C["build_candidates(items, T)<br/>(algorithms.py)"]
    C -->|"list of RestockCandidate"| D["solve_dp(candidates, B)<br/>exact optimum"]
    C -->|"list of RestockCandidate"| E["solve_greedy(candidates, B)<br/>baseline"]
    D --> F["RestockPlan (DP)"]
    E --> G["RestockPlan (Greedy)"]
    F --> H["Report / UI<br/>(main.py, app.py)"]
    G --> H
```

| # | Module | File | Responsibility |
| :-: | :-- | :-- | :-- |
| 1 | `load_inventory(path)` | `greencart/loader.py` | Read CSV rows, convert types, validate ranges, return `Item`s |
| 2 | `build_candidates(items, T)` | `greencart/algorithms.py` | Compute shortfall, packs, cost, value; drop items that need nothing |
| 3 | `solve_dp(candidates, B)` | `greencart/algorithms.py` | **Primary** — exact 0/1 knapsack by dynamic programming |
| 4 | `solve_greedy(candidates, B)` | `greencart/algorithms.py` | **Baseline** — greedy by value/cost ratio |
| 5 | CLI driver | `main.py` | Run bundled cases or a custom file; print both plans and the comparison |
| 6 | Web driver | `app.py` | Local HTTP server + single-page UI; same engine behind `POST /api/plan` |

## 3. Data Structures

```
RECORD Item                      (immutable)
    item_id, name, category      : text
    current_stock                : integer ≥ 0
    daily_sales_rate             : real    ≥ 0
    pack_size, pack_cost         : integer > 0
    unit_price                   : real    ≥ 0
    essential_weight             : real    > 0

RECORD RestockCandidate          (immutable)
    item, projected_demand, shortfall, packs_needed : as defined in §1
    order_cost : integer ₹        value : integer

RECORD RestockPlan               (immutable)
    algorithm : text
    selected  : list of RestockCandidate
    total_cost, total_value, budget_cap, unused_budget : integer
```

## 4. Pseudocode

### 4.1 `load_inventory(filepath)` — `loader.py`

```
FUNCTION load_inventory(filepath):
    IF file does not exist:  RAISE FileNotFoundError
    items ← empty list
    OPEN file (UTF-8) AS a CSV with a header row
    FOR EACH data row, numbered from 2 (row 1 is the header):
        current_stock    ← integer(row.current_stock)
        daily_sales_rate ← real(row.daily_sales_rate)
        pack_size        ← integer(row.pack_size)
        pack_cost        ← integer(row.pack_cost)
        unit_price       ← real(row.unit_price)
        essential_weight ← real(row.essential_weight)

        IF current_stock < 0 OR daily_sales_rate < 0 OR unit_price < 0:
            RAISE ValueError("Row r: stock, sales rate, and price must be >= 0.")
        IF pack_size <= 0 OR pack_cost <= 0 OR essential_weight <= 0:
            RAISE ValueError("Row r: pack_size, pack_cost, and essential_weight must be > 0.")

        APPEND Item(trim(item_id), trim(name), trim(category), ...numbers above...) TO items
    RETURN items
```

*Note:* a missing column raises `KeyError`; a non-numeric field raises `ValueError` from the conversion. The drivers catch these and print an error. See `assumptions.md` § Known limitations for the inputs this validation does **not** catch.

### 4.2 `build_candidates(items, T)` — `algorithms.py`

```
FUNCTION build_candidates(items, T):
    IF T <= 0:  RETURN empty list
    candidates ← empty list
    FOR EACH item IN items:
        projected_demand ← CEIL(item.daily_sales_rate × T)
        shortfall        ← MAX(0, projected_demand − item.current_stock)
        IF shortfall = 0:  CONTINUE                  // stock already lasts until next delivery
        packs_needed ← CEIL(shortfall / item.pack_size)
        order_cost   ← packs_needed × item.pack_cost
        value        ← ROUND(shortfall × item.unit_price × item.essential_weight)
        APPEND RestockCandidate(item, projected_demand, shortfall, packs_needed, order_cost, value)
    RETURN candidates                                // input order preserved
```

`ROUND` is Python's round-half-to-even (e.g. 1567.5 → 1568). Because `pack_cost > 0` and `packs_needed ≥ 1`, every `order_cost` is a positive integer, so `value / order_cost` is always defined.

### 4.3 `solve_dp(candidates, B)` — `algorithms.py` (primary algorithm)

Table meaning: `dp[i][b]` = the best total value using only the **first `i` candidates** with **at most ₹`b`**.

```
FUNCTION solve_dp(candidates, B):
    n   ← LENGTH(candidates)
    cap ← MAX(0, B)
    IF n = 0 OR cap = 0:
        RETURN RestockPlan("0/1 Knapsack DP", [], cost 0, value 0, cap, unused cap)

    CREATE table dp with (n+1) rows × (cap+1) columns, all 0

    FOR i FROM 1 TO n:
        cost ← candidates[i−1].order_cost
        val  ← candidates[i−1].value
        FOR b FROM 0 TO cap:
            best ← dp[i−1][b]                        // option 1: skip candidate i
            IF cost <= b:
                take ← dp[i−1][b − cost] + val       // option 2: buy candidate i
                IF take > best:  best ← take
            dp[i][b] ← best

    // Back-track: recover WHICH candidates produced dp[n][cap]
    selected ← empty list;   b ← cap
    FOR i FROM n DOWN TO 1:
        IF dp[i][b] ≠ dp[i−1][b]:                    // value changed ⇒ candidate i was bought
            APPEND candidates[i−1] TO selected
            b ← b − candidates[i−1].order_cost
    REVERSE selected                                  // back to input order

    total_cost  ← SUM of order_cost over selected
    total_value ← dp[n][cap]
    RETURN RestockPlan("0/1 Knapsack DP", selected, total_cost, total_value, cap, cap − total_cost)
```

*Tie behaviour:* when buying and skipping give equal value, the item is **skipped** (`take > best` is strict), so among equally valuable plans the one with fewer late-index items is returned. The *value* is always optimal.

### 4.4 `solve_greedy(candidates, B)` — `algorithms.py` (baseline)

```
FUNCTION solve_greedy(candidates, B):
    cap ← MAX(0, B)
    IF candidates is empty OR cap = 0:
        RETURN RestockPlan("Greedy (Value/Cost Ratio)", [], cost 0, value 0, cap, unused cap)

    ordered ← SORT candidates by (
                  value / order_cost   DESCENDING,      // best value per rupee first
                  value                DESCENDING,      // tie-break 1: larger value
                  order_cost           ASCENDING )      // tie-break 2: cheaper pack

    selected ← empty list;   remaining ← cap
    FOR EACH c IN ordered:
        IF c.order_cost <= remaining:                  // skip what does not fit, KEEP scanning
            APPEND c TO selected
            remaining ← remaining − c.order_cost

    total_cost  ← cap − remaining
    total_value ← SUM of value over selected
    RETURN RestockPlan("Greedy (Value/Cost Ratio)", selected, total_cost, total_value, cap, remaining)
```

Greedy never stops at the first item that does not fit; it continues down the list and buys any later item that still fits.

### 4.5 Command-line driver — `main.py`

```
PROCEDURE run_case(title, csv_path, T, B):
    items ← load_inventory(csv_path)          // on FileNotFoundError / KeyError / ValueError:
                                              //    print error to stderr, EXIT with status 1
    candidates ← build_candidates(items, T)
    PRINT "Loaded <len(items)> items -> <len(candidates)> need restocking."
    IF candidates is empty:
        PRINT "All items already have enough stock for the next delivery cycle."
        RETURN
    dp_plan     ← solve_dp(candidates, B)
    greedy_plan ← solve_greedy(candidates, B)
    print_plan(dp_plan);  print_plan(greedy_plan)
    diff ← dp_plan.total_value − greedy_plan.total_value
    IF diff > 0:    PRINT "DP outperforms Greedy by +diff priority value."
    IF diff = 0:    PRINT "DP and Greedy tied on priority value."
    IF diff < 0:    PRINT "Greedy exceeded DP ... (unexpected—check inputs)."   // cannot occur if DP is correct

PROCEDURE main():
    READ options --file, --days (default 3), --budget (default 2000)
    IF days <= 0:    PRINT error, EXIT 2
    IF budget < 0:   PRINT error, EXIT 2
    IF --file given: run_case("Custom Run", file, days, budget)
    ELSE:            run the three bundled cases:
                       normal_standard.csv  T=3  B=2000
                       normal_peak.csv      T=3  B=1000
                       edge_tight_cap.csv   T=3  B=200
```

### 4.6 Web API driver — `app.py`

```
PROCEDURE handle POST /api/plan(body):
    payload ← parse body as JSON (empty object if invalid JSON)
    case_key ← payload.case (default "peak")
    days     ← CLAMP(integer(payload.days),   1, 30)
    budget   ← CLAMP(integer(payload.budget), 0, 100000)
    csv_text ← payload.csv_text
    RETURN JSON( run_optimization(case_key, days, budget, csv_text) )

FUNCTION run_optimization(case_key, days, budget, csv_text):
    IF csv_text is non-blank:
        WRITE csv_text to a temporary file;  items ← load_inventory(temp);  DELETE temp file
    ELSE:
        preset ← PRESETS[case_key]  (unknown key falls back to "peak")
        items  ← load_inventory(preset.file)
    ON any loading error: RETURN { error: "Could not read CSV data: ..." }

    candidates ← build_candidates(items, days)
    IF candidates empty:  RETURN { candidate_count 0, insight "NO RESTOCK NEEDED", dp null, greedy null }

    dp_plan ← solve_dp(...)   (timed in ms)       greedy_plan ← solve_greedy(...)   (timed in ms)
    shelf ← FOR EACH candidate: tier(weight), days_left = stock / rate, packs, cost, value,
                                 in_dp?, in_greedy?   (membership tested by item_id)
    SORT shelf by value DESCENDING
    diff ← dp.value − greedy.value
    insight ← "OPTIMAL PLAN +diff" IF diff > 0
              ELSE "EDGE CASE — BUDGET TOO TIGHT" IF dp.value = 0
              ELSE "TIE"
    RETURN { item_count, candidate_count, days, budget, dp, greedy, shelf, insight }

FUNCTION priority_tier(weight):
    IF weight ≥ 1.4 → "Essential";  ELSE IF weight ≥ 0.95 → "Standard";  ELSE → "Discretionary"
    (weight absent → "Standard")
```

The browser page calls this endpoint on every slider change (debounced 35 ms) and renders the two plans, the budget-packing bars and the restock queue.

## 5. Worked Trace (Weekend Peak)

`data/normal_peak.csv`, `T = 3`, `B = 1000`.

**Candidates** (SKU15 is skipped: stock 10 ≥ demand 6)

| SKU | Item | Demand | Stock | Shortfall | Packs | `order_cost` | `value` | value / cost |
| :-- | :-- | --: | --: | --: | --: | --: | --: | --: |
| SKU11 | Instant Coffee 100g | 3 | 0 | 3 | 1 | 200 | 345 | 1.725 |
| SKU12 | Cooking Oil 1L | 6 | 0 | 6 | 1 | 900 | 1200 | 1.333 |
| SKU13 | Whole Wheat Atta 5kg | 3 | 0 | 3 | 1 | 500 | 780 | 1.560 |
| SKU14 | Greek Yogurt 400g | 3 | 0 | 3 | 1 | 500 | 780 | 1.560 |

**Greedy.** Sorted order: SKU11, SKU13, SKU14, SKU12.
buy SKU11 (800 left) → buy SKU13 (300 left) → SKU14 does not fit → SKU12 does not fit.
Result: value **1125**, cost 700, unused 300.

**DP.** Table `dp[i][b]` (columns every ₹100; all costs are multiples of 100):

| | ₹0 | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 | 1000 |
| :-- | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: | --: |
| no items | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| + SKU11 | 0 | 0 | 345 | 345 | 345 | 345 | 345 | 345 | 345 | 345 | 345 |
| + SKU12 | 0 | 0 | 345 | 345 | 345 | 345 | 345 | 345 | 345 | 1200 | 1200 |
| + SKU13 | 0 | 0 | 345 | 345 | 345 | 780 | 780 | 1125 | 1125 | 1200 | 1200 |
| + SKU14 | 0 | 0 | 345 | 345 | 345 | 780 | 780 | 1125 | 1125 | 1200 | **1560** |

Back-track from `dp[4][1000] = 1560`: row 4 differs from row 3 → **buy SKU14**, budget 500; `dp[3][500] = 780 ≠ dp[2][500] = 345` → **buy SKU13**, budget 0; rows 2 and 1 unchanged → skipped.
Result: value **1560**, cost 1000, unused 0 → DP beats Greedy by **+435**.

## 6. Edge Cases

| Situation | Behaviour | Where |
| :-- | :-- | :-- |
| `T ≤ 0` | `build_candidates` returns an empty list | `algorithms.py`; CLI rejects `--days ≤ 0` (exit 2) |
| `B < 0` | Treated as 0 (`MAX(0, B)`); empty plan, `unused = 0` | `algorithms.py`; CLI rejects `--budget < 0` |
| `B = 0` or no candidates | Both solvers return an empty plan immediately | `algorithms.py` |
| Every item already covers `T` days | "No restocking needed" | `main.py`, `app.py` insight `NO RESTOCK NEEDED` |
| Every pack costs more than `B` | Empty plan; both algorithms tie at 0 | `data/edge_tight_cap.csv`, budget 200 |
| Budget exactly equals a pack's cost | Item is affordable (`cost <= b`) | both solvers |
| Missing file / column / bad number | Error message; CLI exits 1, API returns `{error}` | `loader.py`, `main.py`, `app.py` |
| Header-only CSV | 0 items → "all items have enough stock" path | `loader.py` |

## 7. Complexity Summary

`n` = number of candidates, `B` = budget in ₹.

| Routine | Time | Extra space |
| :-- | :-- | :-- |
| `load_inventory` | O(rows) | O(rows) |
| `build_candidates` | O(items) | O(candidates) |
| `solve_dp` (table + back-track) | **O(n·B)** | **O(n·B)** (full table kept for back-tracking) |
| `solve_greedy` | **O(n log n)** | O(n) |

DP is *pseudo-polynomial*: polynomial in the numeric value of `B`, not in its bit-length. Measured scaling and memory are in `notebooks/benchmark.ipynb` and `algorithmanalysis.md`.

## 8. Reference Variants (not in the code)

Included for the analysis; none of these are implemented in `greencart/`.

**Brute-force oracle** (used in the benchmark notebook to verify the DP; exponential, for ≤ ~15 candidates):

```
FUNCTION brute_force_best(candidates, B):
    sums ← [(cost 0, value 0)]
    FOR EACH c IN candidates:
        sums ← sums + [(cost + c.order_cost, value + c.value) FOR (cost, value) IN sums]
    RETURN MAX( value FOR (cost, value) IN sums IF cost <= B )
```

**GCD scaling** (exact, shrinks the DP table when pack costs share a factor):

```
g ← GCD of all order_cost values
order_cost' ← order_cost / g       B' ← FLOOR(B / g)
solve_dp(candidates', B')          // same optimal value; table is g× smaller
```

**Space-saving value-only DP** (one row; gives the optimal *value* but not the item set unless extra bookkeeping is added):

```
best[0..B] ← 0
FOR EACH c IN candidates:
    FOR b FROM B DOWN TO c.order_cost:
        best[b] ← MAX(best[b], best[b − c.order_cost] + c.value)
RETURN best[B]
```
