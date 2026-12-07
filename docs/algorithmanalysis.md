# Algorithm Analysis — Greedy vs. 0/1 Knapsack Dynamic Programming

How should GreenCart choose which low-stock items to restock when the cycle budget cannot cover them all? This document compares the two algorithms implemented in `greencart/algorithms.py` — **Greedy by value/cost ratio** (`solve_greedy`) and **0/1 Knapsack DP** (`solve_dp`) — on theory, on the project's data and on benchmarks.

> **Evidence base.** Every number below is copied from a notebook run that can be repeated: [`notebooks/benchmark.ipynb`](../notebooks/benchmark.ipynb) (quality, speed, memory), [`walkthrough.ipynb`](../notebooks/walkthrough.ipynb) (bundled scenarios), [`catalog_simulation.ipynb`](../notebooks/catalog_simulation.ipynb) (100-item store). Quality numbers are seeded and exactly reproducible; **timings come from one machine (Python 3.12.3, Linux x86_64) and will differ on yours** — trust the exponents and ratios, not the milliseconds. Assumptions **A#** and limitations **L#** are defined in [`assumptions.md`](assumptions.md).

**Contents:** [1 Summary](#1-summary) · [2 Problem](#2-the-problem-in-one-paragraph) · [3 The algorithms](#3-the-two-algorithms) · [4 Side by side](#4-side-by-side) · [5 Complexity](#5-complexity-analysis) · [6 Correctness](#6-correctness) · [7 Bundled scenarios](#7-results-on-the-bundled-scenarios) · [8 Benchmark](#8-benchmark-results) · [9 Interpretation](#9-interpretation-why-the-gap-looks-like-this) · [10 Decision guide](#10-decision-guide) · [11 Improvements](#11-possible-improvements) · [12 Threats to validity](#12-threats-to-validity) · [13 Reproduce](#13-how-to-reproduce)

---

## 1. Summary

| Question | Answer |
| :-- | :-- |
| Which algorithm gives the best plan? | **DP — always.** It matched a brute-force oracle on 391 random instances (0 violations) and was never below Greedy in any test. |
| How much better is it? | **Usually a little, sometimes a lot.** For a 50-item store at 30 % budget: mean +0.52 %, median +0.22 %, 90th percentile +1.34 %, worst +7.4 %. For tiny stores (10 items) the mean is +8.3 % with worst cases above +400 %. On the bundled Weekday and Weekend Peak scenarios DP wins by **+69 %** and **+39 %**. |
| Can Greedy be badly wrong? | **Yes, in principle without limit** — a constructed instance has DP 7.5× better at B = ₹1,000 and 746× better at B = ₹100,000 (§6.2). |
| Is DP too slow? | **No.** ≈ 52 ms for 100 candidates and a ₹10,000 budget (Greedy ≈ 0.016 ms). DP is 3,000+× slower than Greedy but still imperceptible. |
| What is DP's real limit? | **Memory**, `O(N·B)`: ≈ 253 MB at N = 100, B = ₹100,000 (§8.5). A GCD-scaling trick cut time 10.6× and memory 10× with identical results. |
| Recommendation | **Use DP as the production algorithm; keep Greedy as a fast baseline and sanity check.** |

## 2. The Problem in One Paragraph

After computing, for every item that will run short before the next delivery, its **order cost** (whole packs) and **priority value** (shortfall × price × weight), we must pick the set of items to restock whose total cost stays within the budget `B` and whose total value is largest. That is the **0/1 knapsack problem** (formulas in [`pseudocode.md`](pseudocode.md) §1; the 0/1 restriction is assumption **A12**). Knapsack is NP-hard in general, but it has an exact **pseudo-polynomial** dynamic program, which is practical here because costs are integer rupees (**A15**).

## 3. The Two Algorithms

### 3.1 Greedy (baseline) — `solve_greedy`

*Rank candidates by value per rupee (ties: larger value, then cheaper pack), then walk down the list and buy everything that still fits.*

* Intuition: "best bang for the buck first" — what a store manager would do by hand.
* It does **not** stop at the first item that fails to fit; it keeps scanning and may buy a cheaper item further down.
* It never reconsiders a purchase, so a cheap high-ratio item can use up money that a *combination* of other items needed.

### 3.2 Dynamic programming — `solve_dp`

*Fill a table `dp[i][b]` = best value using the first `i` candidates with at most ₹`b`; each cell chooses "skip item i" or "buy item i", then back-track to recover the chosen set.*

* It evaluates every combination **implicitly** (it never enumerates the 2ⁿ subsets).
* It keeps the **whole** table so that back-tracking can recover *which* items were bought.
* Ties are resolved toward **skipping** (`take > best` is strict), so among equal-value plans it returns one that avoids late-index items (**L8**).

## 4. Side by Side

| Property | Greedy (ratio) | 0/1 Knapsack DP |
| :-- | :-- | :-- |
| **Optimal?** | No | **Yes** (exact) |
| **Time** | `O(N log N)` | `O(N·B)` pseudo-polynomial |
| **Space** | `O(N)` | `O(N·B)` (full table for back-tracking) |
| **Depends on budget size?** | No | **Yes** — a ₹100,000 cap costs 100× a ₹1,000 cap, even if little stock is needed |
| **Needs integer costs?** | No | **Yes** (table indexed by ₹) |
| **Worst-case quality** | Unbounded ratio to optimal | Optimal |
| **Typical quality (realistic stores)** | Within ~0.1–4 % on average, heavy tail | Optimal |
| **Explainability to a manager** | Very easy ("best ratio first") | Moderate ("best *combination*") |
| **Implementation size** | ~10 lines | ~25 lines |
| **Measured time, N = 100, B = ₹10k** | ≈ 0.016 ms | ≈ 52 ms |
| **Failure mode** | Strands budget (a lumpy pack no longer fits) | Memory blow-up for very large `N·B` |

## 5. Complexity Analysis

Let `n` = number of candidates, `B` = budget in whole rupees.

**Greedy.** Sorting dominates: `O(n log n)`. The scan is `O(n)`. Extra space: the sorted copy and the result, `O(n)`.
*Measured:* fitted exponent ≈ 1.16 against N (consistent with `n log n`).

**DP.** The table has `(n+1)(B+1)` cells; each is filled in `O(1)` (two comparisons and one addition), giving `O(n·B)` time. Back-tracking walks `n` rows: `O(n)`. The table is retained, so space is `O(n·B)`.
*Measured:* exponent ≈ 1.01 against N and ≈ 1.15 against B (slightly above 1 at the largest budgets), ≈ 19.6 million cells per second in pure CPython.

**Pseudo-polynomial.** `O(n·B)` is polynomial in the *value* of `B` but exponential in its number of digits. Here `B` is thousands to lakhs of rupees, so it is fine; the same algorithm on a budget of 10¹² would be impossible. Scaling by the GCD (§11) reduces `B` when costs share a factor.

## 6. Correctness

### 6.1 DP is optimal (proof sketch)

Define `OPT(i, b)` = the maximum value obtainable from the first `i` candidates with total cost ≤ `b`.

* **Base.** `OPT(0, b) = 0`.
* **Recurrence.** An optimal solution for `(i, b)` either excludes candidate `i` — value `OPT(i−1, b)` — or includes it, which uses `cost_i` of the budget and leaves an optimal sub-problem on the first `i−1` candidates with capacity `b − cost_i` — value `OPT(i−1, b−cost_i) + value_i`, possible only if `cost_i ≤ b`. No other case exists, and each case is itself optimal for its sub-problem (**optimal substructure**), so `OPT(i, b)` is the larger of the two. This is exactly the update in `solve_dp`.
* **Conclusion.** `dp[n][B] = OPT(n, B)` by induction on `i`. Back-tracking reads the *decision* at each row: if `dp[i][b] ≠ dp[i−1][b]` the value could only have come from buying item `i`.

**Empirical confirmation.** The benchmark compares `solve_dp` with an exhaustive search over all 2ⁿ subsets on **391 random instances** (3–12 candidates, random budgets). Result: **0 mismatches**, and 0 violations of: plan within budget, reported value equals the sum of selected values, reported unused budget equals `B − cost`. Neither algorithm's value ever decreased when the budget was increased (4,100 sampled points). Rounding each value to an integer (**A15**) never lost real value against an exact unrounded DP in 120 test instances.

### 6.2 Greedy is not optimal — and has no guarantee

**A concrete counter-example from the project data** (Weekend Peak, `B = 1000`):

| | Items bought | Cost | Value |
| :-- | :-- | --: | --: |
| Greedy | Instant Coffee (ratio 1.725), Whole Wheat Atta (1.560) | ₹700 | 1125 |
| DP | Whole Wheat Atta + Greek Yogurt (₹500 each) | ₹1000 | **1560** |

Greedy buys the best-ratio item first, then cannot afford the second ₹500 pack (₹300 left), and never considers the pair that would have used the whole budget.

**An unbounded family** (built with the real `Item` class in the benchmark): a *cheap staple* costing ₹100 with value 201 (ratio 2.01) and a *bulk essential* costing exactly `B` with value 1.5·B (ratio 1.5). Greedy takes the staple first; `B − 100 < B`, so the bulk pack never fits. Greedy always scores 201; the optimum scores 1.5·B:

| Budget B | Greedy | DP | DP ÷ Greedy |
| --: | --: | --: | --: |
| ₹1,000 | 201 | 1,500 | 7.5× |
| ₹10,000 | 201 | 15,000 | 74.6× |
| ₹100,000 | 201 | 150,000 | 746.3× |

The ratio grows without bound with `B`, so **no constant-factor guarantee** holds for ratio-greedy on 0/1 knapsack. (Standard textbook fact, not tested here: taking the better of "ratio-greedy" and "the single most valuable item that fits" guarantees at least ½ of the optimum — a cheap safety net if DP were ever unavailable.)

![Constructed worst case](img/adversarial_case.png)

## 7. Results on the Bundled Scenarios

`python main.py` / `notebooks/walkthrough.ipynb` (T = 3 days):

| Scenario | Budget | Candidates | DP value (cost) | Greedy value (cost) | DP advantage |
| :-- | --: | --: | :-- | :-- | :-- |
| Weekday — `normal_standard.csv` | ₹2,000 | 4 | **2652** (₹1,800: Whole Milk ×3 packs) | 1568 (₹900: Brown Bread) | **+1,084 pts (+69 %)** |
| Weekend Peak — `normal_peak.csv` | ₹1,000 | 4 | **1560** (₹1,000: Atta + Greek Yogurt) | 1125 (₹700: Coffee + Atta) | **+435 pts (+39 %)** |
| Tight Budget — `edge_tight_cap.csv` | ₹200 | 2 | 0 (nothing fits) | 0 (nothing fits) | tie |

*Weekday:* Greedy grabs Brown Bread (best ratio 1.74, ₹900) and is left with ₹1,100 — less than every remaining pack (₹1,200–₹1,800) — so it strands 55 % of the budget. DP spends ₹1,800 on the essential, high-volume Whole Milk.

![Budget packing in the Weekend Peak scenario](img/packing_peak_case.png)

## 8. Benchmark Results

All from `notebooks/benchmark.ipynb`. Stores are generated with a **realistic generator** (supplier cost tracks price) and a **legacy generator** (v1 notebook); budgets are expressed as **tightness τ = B ÷ total cost of all candidates** so that stores of different sizes are comparable.

### 8.1 Quality vs. store size and budget tightness

Cells show **mean DP gain over Greedy (%)**, then **share of stores where Greedy is not optimal (%)**, then **worst case (%)**. Seeds per size: 100 (10 items), 100 (25), 40 (50), 20 (100). "≈ cand." is the mean number of items that actually need restocking.

| Store size (≈ cand.) | τ = 0.1 | τ = 0.3 | τ = 0.5 | τ = 0.8 |
| :-- | :-- | :-- | :-- | :-- |
| 10 items (≈ 8) | 7.36 · 28 % · 115.9 | 4.67 · 35 % · 102.3 | 3.17 · 29 % · 87.0 | 17.23 · 68 % · 455.9 |
| 25 items (≈ 19) | 2.12 · 49 % · 18.6 | 3.47 · 69 % · 54.3 | 1.64 · 64 % · 24.5 | 1.49 · 70 % · 19.1 |
| 50 items (≈ 38) | 1.89 · 65 % · 12.5 | 0.40 · 60 % · 2.6 | 0.43 · 85 % · 3.5 | 0.31 · 78 % · 2.4 |
| 100 items (≈ 78) | 0.67 · 65 % · 2.7 | 0.24 · 75 % · 1.2 | 0.10 · 85 % · 0.3 | 0.11 · 95 % · 0.5 |

At τ = 1.0 (everything fits) every cell is 0 — a built-in sanity check. Averaged over τ < 1, the mean gain is **8.29 % for 10-item stores but 0.32 % for 100-item stores.**

![Gap vs tightness](img/gap_vs_tightness.png)

*Caution:* the 10-item row is **noisy** — it rests on 100 stores per cell and is dominated by a few outliers (the 17.2 % mean at τ = 0.8 comes with a 455.9 % worst case). Read it as "large and erratic", not as a precise curve.

### 8.2 The distribution at one operating point

50 items, τ = 0.3, 200 stores each:

| Generator | Mean | Median | p90 | p99 | Worst | Greedy sub-optimal |
| :-- | --: | --: | --: | --: | --: | --: |
| Realistic | 0.52 % | 0.22 % | 1.34 % | 5.06 % | 7.4 % | 72 % |
| Legacy (v1) | 0.33 % | 0.23 % | 0.89 % | 1.40 % | 1.5 % | 66 % |

Greedy is **not optimal in about two stores out of three**, but usually by well under 1 %. The mean is pulled up by a tail.

### 8.3 When does Greedy lose? — pack size relative to budget

300 random stores bucketed into five equal-count groups by *granularity* = average pack cost ÷ budget:

| Bucket | Avg pack ÷ budget | Mean gap | Median | p90 | Worst |
| :-: | --: | --: | --: | --: | --: |
| 1 (fine) | 0.041 | 0.49 % | 0.14 % | 1.66 % | 5.0 % |
| 2 | 0.070 | 0.80 % | 0.39 % | 1.89 % | 5.8 % |
| 3 | 0.125 | 3.15 % | 0.76 % | 12.76 % | 34.8 % |
| 4 | 0.212 | 3.33 % | 0.68 % | 12.12 % | 37.4 % |
| 5 (coarse) | 0.628 | 6.70 % | 0.58 % | 19.52 % | 70.3 % |

The mean, p90 and worst case rise as packs become a larger share of the budget; the **median stays below 1 %**. Greedy's risk is a **tail risk**: harmless most of the time, occasionally expensive.

![Granularity](img/granularity.png)

### 8.4 Speed

| N (candidates), B = ₹10,000 | 25 | 50 | 100 | 200 | 400 |
| :-- | --: | --: | --: | --: | --: |
| DP | 12.7 ms | 24.7 ms | 52.4 ms | 101.0 ms | 205.9 ms |

| B (₹), N = 100 | 2k | 5k | 10k | 20k | 50k | 100k |
| :-- | --: | --: | --: | --: | --: | --: |
| DP | 7.2 ms | 21.9 ms | 49.5 ms | 113.3 ms | 312.3 ms | 640.4 ms |

| N (Greedy) | 25 | 100 | 400 | 1,600 | 6,400 |
| :-- | --: | --: | --: | --: | --: |
| Greedy | 0.005 ms | 0.016 ms | 0.072 ms | 0.378 ms | 3.009 ms |

Fitted log-log exponents: DP **1.01** (in N), **1.15** (in B); Greedy **1.16**. Best-of-3 `timeit`, pure CPython.

![Runtime scaling](img/runtime_scaling.png)

### 8.5 Memory — the real limit

| N | B (₹) | Table cells | Peak memory | Bytes / cell |
| --: | --: | --: | --: | --: |
| 25 | 10,000 | 250,000 | 5.3 MB | 21.2 |
| 50 | 10,000 | 500,000 | 8.0 MB | 16.1 |
| 100 | 10,000 | 1,000,000 | 12.9 MB | 12.9 |
| 100 | 50,000 | 5,000,000 | 95.8 MB | 19.2 |
| 100 | 100,000 | 10,000,000 | 252.6 MB | 25.3 |

*Extrapolation (not measured):* at ≈ 19 B/cell, N = 1,000 and B = ₹100,000 would need ≈ 1.9 GB and ≈ 5 s. The web app clamps the budget to ₹100,000 but does not limit the number of uploaded rows (**L6**).

### 8.6 A 100-item store at scale (`catalog_simulation.ipynb`)

Prices from `data/grocery_items.csv` (real); stock, sales, packs, supplier costs and weights **simulated** (all seeded; see the notebook table of assumptions). One simulated store: 100 items → 68 candidates, ₹76,610 to restock everything, budget ₹19,152 (25 %): **DP 24,313 vs Greedy 24,293 (+0.08 %)**. Across 60 simulated stores: mean +0.68 %, median +0.12 %, p90 +1.30 %, worst +8.62 %; Greedy was already optimal in 17 of 60; median runtime DP ≈ 99 ms vs Greedy ≈ 0.07 ms. Essentials were funded at 71 % versus 0 % for discretionary items, so the weights steer money as intended.

### 8.7 GCD scaling (headroom experiment)

Dividing all costs and the budget by their GCD left the optimal value **identical in 60/60 instances** and made a 100-candidate, ₹133,575 problem **10.6× faster (870 ms → 82 ms) with 10× less memory**. The project's own CSVs have GCDs of 60 (Weekday), 100 (Weekend Peak) and 300 (Tight Budget), shrinking their tables from 2,001 / 1,001 / 201 columns to 34 / 11 / 1. It does nothing when costs share no factor (GCD = 1).

## 9. Interpretation — Why the Gap Looks Like This

1. **Greedy is frequently, but mildly, suboptimal.** With many small packs it can fill the budget almost perfectly, so the loss is a fraction of a percent. With few, lumpy packs a single misplaced purchase costs a large share of the value.
2. **Why larger stores show "more often suboptimal, less often by much."** More items create more chances for a slightly different combination to beat Greedy, but each difference is tiny because swapping one small pack for another barely moves the total.
3. **The gap peaks where budget is tight relative to pack size** — exactly GreenCart's situation (the brief stresses a cap on each cycle and per-pack buying).
4. **Greedy's guarantee is the issue, not its average.** A manager cares about the bad week, not the mean. DP removes the tail at negligible cost.
5. **The cost of exactness is memory, not time,** at any plausible store scale.

## 10. Decision Guide

| Situation | Recommended | Why |
| :-- | :-- | :-- |
| Normal GreenCart use (tens to hundreds of items, budget ≤ ₹1,00,000) | **DP** | Exact, 10²-ms scale, no guarantee issues |
| Quick explanation / teaching / sanity check | **Greedy** | One-line idea; shows the value of optimising |
| Huge input (N·B ≳ 10⁸) with no memory headroom | DP with GCD scaling, or Greedy (+ best-single-item rule) | Memory is the constraint |
| Costs in paise / non-integer | DP after scaling to integers | DP indexes by integer cost |
| Need an audit that the plan is optimal | **DP** | Provably optimal; benchmark cross-checked it |
| A pack may be bought partially (relaxing **A12**) | Neither as written — use a multiple-choice knapsack | The 0/1 model no longer applies |

**Recommendation.** Ship **DP** as the planner. Keep **Greedy** in the code base as (a) the baseline the UI compares against, (b) a regression oracle — "DP must never be below Greedy" is a free invariant already tested — and (c) a fallback for inputs too large for the table.

## 11. Possible Improvements

| Idea | Effect | Cost |
| :-- | :-- | :-- |
| **GCD scaling** of costs and budget (§8.7) | Exact; table smaller by factor g (10.6× faster here) | ~6 lines |
| **Cap uploaded rows** in the web app (**L6**) | Prevents memory exhaustion | trivial |
| **Value-only 1-D DP** + a compact "taken" bit-matrix | Cuts memory (≈ 1 bit per cell instead of ≈ 19 bytes) while still recovering the item set | medium |
| **Multiple-choice knapsack** ("0…k packs" per item) | Relaxes **A12**; can protect part of an expensive item's demand | medium |
| **Fix L1–L5** (float `ceil`, NaN, duplicate IDs, BOM, bad JSON) | Robustness | low each |
| **Greedy + best single item** as fallback | ½-optimality guarantee | tiny |
| **FPTAS / branch-and-bound** | Only if N and B grow to where exact DP is infeasible | high; not needed at this scale |

## 12. Threats to Validity

* **Synthetic data.** The generators are plausible, not measured. Qualitative conclusions (DP ≥ Greedy; gap largest for coarse packs and small stores; DP cheap at this scale) held for both generators; percentages depend on the price/cost/weight distributions (**A23**).
* **Few seeds at N = 100** (20 per τ): means are stable, worst-case entries are not.
* **Timings** are single-machine and pure-Python; they scale, but the constants will differ.
* **Model scope.** Results are about the 0/1, single-cycle model (**A12**, **A14**), not about real shop outcomes.
* **Tiny bundled scenarios.** Four candidates give dramatic percentages that should not be extrapolated to large stores — hence the larger experiments above.

## 13. How to Reproduce

```bash
uv add --dev matplotlib ipykernel      # one-off: notebook dependencies
# then open notebooks/*.ipynb in VS Code and pick the .venv interpreter
# (or: uv add --dev jupyterlab && uv run jupyter lab)
# run: notebooks/benchmark.ipynb  → §§1–8 of this document
#      notebooks/walkthrough.ipynb → §7
#      notebooks/catalog_simulation.ipynb → §8.6
```

`QUICK_MODE = True` in the first code cell of `benchmark.ipynb` gives a fast smoke run. Quality numbers use fixed seeds; the saved outputs in the notebooks match the figures in this document.
