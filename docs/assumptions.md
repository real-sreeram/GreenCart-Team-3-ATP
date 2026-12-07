# GreenCart — Assumptions, Scope & Known Limitations

Every model simplifies reality. This document lists **what we assume, why, what breaks if the assumption is wrong, and where it shows up in the code**, so that a reader can judge the results correctly. Assumptions carry IDs (**A1…A23**) that other documents cite.

**How to read the "Status" column**

* **Enforced** — the code checks or guarantees it.
* **Built-in** — a consequence of the formulas; not checked, cannot be violated by inputs.
* **Documented** — a modelling choice that exists only in this document; the code cannot detect a violation.

**Contents:** [1 Business](#1-business--domain-assumptions) · [2 Model](#2-model-assumptions) · [3 Data](#3-data-assumptions) · [4 Interface](#4-interface--runtime-assumptions) · [5 Evaluation](#5-evaluation-assumptions) · [6 Out of scope](#6-explicitly-out-of-scope) · [7 Known limitations](#7-known-limitations-verified-behaviours) · [8 How to relax](#8-how-to-relax-an-assumption)

---

## 1. Business & Domain Assumptions

| ID | Assumption | Rationale | If violated | Status |
| :-: | :-- | :-- | :-- | :-- |
| **A1** | Restocking happens only at fixed intervals of **T** days. No emergency or on-demand deliveries. | Stated in the problem brief. | If emergency orders exist, a stock-out is cheaper than modelled and the plan over-protects. | Built-in (`T` is an input; `T ≤ 0` → no candidates) |
| **A2** | The delivery arrives exactly at the end of the interval; stock on hand must last the whole interval. No partial arrivals, no delays. | Simplest consistent reading of "fixed times". | Late deliveries mean real shortfalls exceed `ceil(rate × T)`. | Documented |
| **A3** | Each item sells at a **constant, known average rate** (`daily_sales_rate`, units/day). No weekday/seasonal pattern, no randomness, no promotions. | The brief says only that "every item sells at its own rate". | Spiky demand (weekends, festivals) makes the shortfall estimate too low or high. Scenario *Weekend Peak* is modelled by **editing the rates in the CSV**, not by the engine. | Documented |
| **A4** | Sales lost to a stock-out are **lost for good** (no back-orders) and the cost of a stock-out is the **revenue** that would have been earned. | Standard newsvendor-style simplification; keeps the objective linear. | If customers wait or substitute, true loss is smaller; if a stock-out loses the customer, it is larger. | Documented |
| **A5** | The cycle cap is a **single hard budget `B` in ₹** that stands in for cash, truck space and supplier limits together. | The brief lists three possible causes of the cap but gives one cap. | A truck-space limit is not proportional to ₹; the model would need a second (multi-dimensional) constraint. | Enforced (`total_cost ≤ B`, checked by tests and benchmark) |
| **A6** | Items are bought in **whole packs** of `pack_size` units at a fixed `pack_cost`, from one supplier. No volume discounts, minimum order quantities, or price changes within the cycle. | Matches how the supplier is described. | Tiered pricing would change which combination is cheapest per unit. | Built-in (`packs = ceil(shortfall / pack_size)`) |
| **A7** | Items are **independent**: no substitution (milk vs. almond milk) and no complementarity (bread + butter). | Needed for an additive objective. | Plans may protect two near-substitutes and ignore a complementary pair. | Built-in (additive value) |
| **A8** | No **shelf life or storage limit**: perishables (milk, bread, produce) are treated like pantry goods; shelf space is unlimited. | Not in the brief; adding it requires data we do not have. | Over-ordering of perishables could cause waste; a shelf cap is a second constraint. | Documented |
| **A9** | `current_stock` is accurate and fully sellable (no damaged, expired or reserved units). | Inputs are trusted. | Overstated stock hides a real shortfall. | Documented |
| **A10** | The **priority weights** (1.5 essential, 1.0 standard, 0.8 discretionary) are **team judgement**, not measured. | A simple, explainable way to say "milk matters more than honey". | A different business view changes the plan. `notebooks/sensitivity.ipynb` shows the weight ranges within which the plan is stable. | Documented (weights are data in the CSV; the code accepts any weight > 0) |
| **A11** | **Value = shortfall × unit_price × weight**, i.e. *retail revenue at risk*, not profit margin and not the order cost. | Simple and uses data we have. | An item with high price but thin margin is over-prioritised. | Built-in |

## 2. Model Assumptions

| ID | Assumption | Rationale | If violated | Status |
| :-: | :-- | :-- | :-- | :-- |
| **A12** | **0/1 decisions.** An item is restocked for its **entire shortfall** or not at all. Buying fewer packs to cover part of the shortfall is not an option. | Keeps the problem a classic 0/1 knapsack with an exact DP. | A model with "0…k packs per item" (a multiple-choice knapsack) could protect part of an expensive item's demand and would sometimes beat the 0/1 optimum. | Built-in |
| **A13** | The restock **target is exactly the projected demand** — no safety stock. Units left over from rounding up to whole packs are **not valued**. | Keeps value tied to the shortfall that is actually at risk. | Real stores keep a buffer; the leftover units would carry value on the next cycle. | Built-in |
| **A14** | **One cycle at a time (myopic).** The plan ignores what it leaves un-restocked for the *next* cycle and any carry-over of stock. | Brief asks for the decision "in the current cycle". | A multi-period plan could prefer a different mix (e.g. defer a pack that is cheaper next cycle). | Built-in |
| **A15** | Costs and the budget are **integer ₹**; the **value is rounded to an integer** with Python's round-half-to-even (e.g. 1567.5 → 1568). | The DP table is indexed by integer rupees. | Fractional costs (paise) would need scaling by 100. Rounding each value by ≤ 0.5 could in principle change a near-tie; in the benchmark's 120 test cases it never changed the best plan. | Enforced (loader requires integer `pack_cost`) |
| **A16** | Projected demand is **rounded up** (`ceil`) to a whole unit. | Conservative — better to cover a fraction of a unit than to be short. | Slightly over-states demand (see limitation L1 for a floating-point corner). | Built-in |

## 3. Data Assumptions

| ID | Assumption | Details |
| :-: | :-- | :-- |
| **A17** | **CSV schema** for inventory files: a header row with exactly the columns `item_id, name, category, current_stock, daily_sales_rate, pack_size, pack_cost, unit_price, essential_weight`, UTF-8 encoded (no byte-order mark). | Integers: `current_stock`, `pack_size`, `pack_cost`. Reals: `daily_sales_rate`, `unit_price`, `essential_weight`. Rules enforced by the loader: stock, rate, price ≥ 0; pack size, pack cost, weight > 0. Surrounding spaces in text fields are trimmed. |
| **A18** | The three bundled scenarios (`normal_standard.csv`, `normal_peak.csv`, `edge_tight_cap.csv`) are **hand-made illustrations**, not real GreenCart data. | They are designed to demonstrate: a normal weekday, a case where DP beats Greedy, and a budget too small for any pack. |
| **A19** | `data/grocery_items.csv` is a **price reference list** (`ID, Item, Category, Unit, Price (INR)`) with a *different schema*. The engine does **not** read it; passing it to `--file` fails with a missing-column error. | It is used only by `notebooks/catalog_simulation.ipynb` as a price backbone; stock, sales, pack data there are simulated. |
| **A20** | **Currency is Indian rupees (₹)** and quantities are in the item's own selling unit (kg, L, dozen, pack…). No unit conversion is performed. | `unit_price` is "₹ per selling unit"; `pack_size` counts those units. |

## 4. Interface & Runtime Assumptions

| ID | Assumption | Details |
| :-: | :-- | :-- |
| **A21** | The web app is a **local, single-user demo**. | Binds to `0.0.0.0:8000` with **no authentication**; the interval is clamped to **1–30 days** and the budget to **₹0–₹100,000** by the server; uploaded CSV text is written to a temporary file, read, and deleted — nothing is stored. Anyone on the same network can reach the port while it runs. |
| **A22** | Python **≥ 3.12**, standard library only for the engine, CLI, web app and tests. | `pyproject.toml` declares no dependencies. Notebooks additionally need `matplotlib` (+ `ipykernel`). |

## 5. Evaluation Assumptions

| ID | Assumption | Details |
| :-: | :-- | :-- |
| **A23** | Benchmarks use **synthetic, seeded** inventories (a realistic generator where cost tracks price, and the original v1 generator). Quality results (gains, counts) are reproducible; **timings are machine-specific**. | See `notebooks/benchmark.ipynb` § Method and § Limitations. Conclusions are stated qualitatively where the data are synthetic. |

## 6. Explicitly Out of Scope

Not modelled, by design: demand forecasting (rates are inputs) · multiple suppliers or price breaks · multi-period / rolling-horizon planning · shelf-life and waste · shelf-space limits · substitution effects · promotions and price changes · partial-pack purchasing · uncertainty in lead time · user accounts, persistence and a database.

## 7. Known Limitations (verified behaviours)

These were **reproduced by running the code**, not guessed. None affects the three bundled scenarios or the default interval (T = 3). They are listed so nobody is surprised, and so they can be fixed deliberately.

| # | Limitation | Reproduction | Impact | Suggested fix |
| :-: | :-- | :-- | :-- | :-- |
| **L1** | **Floating-point `ceil`.** `ceil(rate × T)` can overshoot by 1 unit when the product is mathematically an integer but the float is slightly above it. | `rate = 2.2, T = 25` → float product `55.00000000000001` → demand **56** (exact: 55). Across all 2-decimal rates 0.01–30.00 and T = 1…30, 38 of 90,000 combinations are affected, **only at T = 15, 25 and 30**. | Demand over-stated by one unit in rare cases. | Compute with `Decimal`/`Fraction`, or `ceil(round(rate * T, 9))`. |
| **L2** | **NaN / infinity are not rejected** by the loader (`nan < 0` is false). | A row with `daily_sales_rate = nan` or `inf` loads, then `build_candidates` raises `ValueError` / `OverflowError`. | CLI: uncaught traceback (the call sits outside the `try`). Web app: unhandled exception → the browser shows "CONNECTION ERROR". | Reject non-finite values in `load_inventory` (`math.isfinite`). |
| **L3** | **Malformed JSON values in the API.** `days` or `budget` that are not integers raise inside `do_POST`. | `POST /api/plan` with `"days": "abc"` → server closes the connection without a response. | Only reachable by hand-crafted requests; the UI always sends numbers. | Wrap parsing in `try/except` and return HTTP 400. |
| **L4** | **Duplicate `item_id`s are accepted.** The web UI marks items as restocked by *ID*, so two rows with the same ID are both flagged if either is chosen. | CSV with two rows `S1` where only the first is selected → the restock queue shows **both** as RESTOCK. | Mislabelled UI row (the plan totals are still correct). | Reject duplicate IDs in the loader. |
| **L5** | **UTF-8 BOM breaks the CLI loader.** Excel's "CSV UTF-8" export prepends a BOM, so the first header becomes `\ufeffitem_id`. | `python main.py --file bom.csv` → `KeyError: 'item_id'` ("Error loading inventory…: 'item_id'"). | Confusing error for a valid file. | Open with `encoding="utf-8-sig"`. |
| **L6** | **Memory grows with N × B, and uploads are not size-limited.** The DP keeps the whole table. | Measured in `benchmark.ipynb`: ≈ 100 items × ₹100,000 → ≈ 0.2 GB peak. The budget is clamped to ₹100,000 but the number of items is not. | A very large uploaded CSV can exhaust memory. | Cap rows in the API; scale costs by their GCD; or use a bit-set/keep-matrix DP. |
| **L7** | **Unknown preset keys silently fall back** to the *Weekend Peak* preset. | `run_optimization("nope", …)` returns the 5-item peak data. | Harmless in the UI (buttons are fixed); hides typos for API users. | Return an error for unknown keys. |
| **L8** | **Tie-breaking is deterministic but arbitrary.** When several plans have equal value, DP returns the one that skips late-index items; Greedy's tie-break is higher value, then cheaper pack. | By construction. | Two optimal plans may differ in *which* items they pick (never in total value). | Document (done) or add a secondary objective such as "minimise spend". |

## 8. How to Relax an Assumption

| To relax… | Change | Effort |
| :-- | :-- | :-- |
| A12 (whole shortfall only) | Replace 0/1 knapsack by a multiple-choice knapsack: for each item offer options "0, 1, …, k packs" with proportional value. | Medium — new DP, new tests |
| A3 (constant demand) | Replace `rate × T` by a forecast (e.g. per-weekday rates or a safety-stock quantile). | Medium — data + `build_candidates` |
| A8 (shelf life) | Cap `packs_needed` so the order does not exceed what sells before expiry. | Low–medium |
| A11 (revenue vs. margin) | Use `unit_price − unit_cost` in the value formula. | Low |
| A14 (single cycle) | Multi-period DP / rolling horizon. | High |
| A5 (one budget) | Add a second capacity (truck volume) → 2-D knapsack. | High |
| L1–L7 | See the "Suggested fix" column. | Low each |
