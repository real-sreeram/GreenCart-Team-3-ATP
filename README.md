# GreenCart — Store Restocking System and optimiser

**Team 3** · decide *what to restock* when the delivery truck comes only on schedule and every cycle has a spending cap.

GreenCart is a neighbourhood grocery chain. Every item sells at its own pace, the supplier delivers only at **fixed times** (no emergency orders), and each restock cycle has a **cap** (budget, truck space or supplier limit). This project turns stock levels and sales rates into a **restock plan**: the set of items that protects the most important sales without exceeding the cap.

It solves the selection as a **0/1 knapsack** and compares two algorithms side by side:

| | **Knapsack DP** (primary) | **Greedy by value/cost** (baseline) |
| :-- | :-- | :-- |
| Result | Provably optimal | Fast, but can miss the best combination |
| Time | `O(N·B)` | `O(N log N)` |
| Role | The planner | Baseline, sanity check, teaching aid |

## Contents

[Constraints](#problem-constraints) · [How it works](#how-it-works) · [Results](#results-at-a-glance) · [Quick start](#quick-start) · [Usage](#usage) · [Input format](#input-data-format) · [Notebooks](#notebooks) · [Tests](#tests) · [Project structure](#project-structure) · [Documentation](#documentation) · [Limitations](#limitations) · [Team](#team) · [How we work](#how-we-work) · [AI usage](#ai-usage)

## Problem constraints

* Restocking happens only at **fixed intervals** — GreenCart cannot request an emergency delivery.
* **Every item sells at its own rate.**
* Each cycle has a **cap** — GreenCart cannot restock unlimited quantity (budget, truck space or supplier limits).

## How it works

```mermaid
flowchart LR
    A["Inventory CSV"] --> B["Load & validate"]
    B --> C["Build candidates<br/>shortfall, packs, cost, value"]
    C --> D["Knapsack DP<br/>(optimal)"]
    C --> E["Greedy<br/>(baseline)"]
    D --> F["Restock plan<br/>+ comparison"]
    E --> F
```

For each item and a delivery interval of **T** days:

1. **Projected demand** = `ceil(daily_sales_rate × T)`; **shortfall** = `max(0, demand − current_stock)`. Items with no shortfall are skipped.
2. **Order cost** = `ceil(shortfall / pack_size) × pack_cost` — whole packs only.
3. **Priority value** = `round(shortfall × unit_price × essential_weight)` — revenue at risk, boosted for essentials (×1.5), damped for discretionary items (×0.8).
4. Choose the items to restock so that **total cost ≤ budget B** and **total value is maximal**.

Full Pseudocode: [`docs/pseudocode.md`](docs/pseudocode.md) · every assumption: [`docs/assumptions.md`](docs/assumptions.md).

## Results at a glance

On the bundled scenarios (`python main.py`, 3-day interval):

| Scenario | Budget | DP value | Greedy value | DP advantage |
| :-- | --: | --: | --: | --: |
| Weekday (`normal_standard.csv`) | ₹2,000 | **2652** | 1568 | **+69 %** |
| Weekend Peak (`normal_peak.csv`) | ₹1,000 | **1560** | 1125 | **+39 %** |
| Tight Budget (`edge_tight_cap.csv`) | ₹200 | 0 | 0 | tie — no pack fits |

![Budget packing, Weekend Peak](docs/img/packing_peak_case.png)

From the full benchmark (`notebooks/benchmark.ipynb`; details in [`docs/algorithmanalysis.md`](docs/algorithmanalysis.md)):

* **DP is exact** — it matched brute force on 391 random instances and was never below Greedy.
* **Greedy is usually close, occasionally far off.** 50-item store at 30 % budget: mean loss 0.52 %, median 0.22 %, worst 7.4 %. For 10-item stores the mean is 8.3 % and worst cases exceed 400 %; a constructed case reaches 746×.
* **Both are fast.** ≈ 52 ms (DP) vs ≈ 0.016 ms (Greedy) for 100 candidates and a ₹10,000 budget. DP's real limit is memory (`O(N·B)`: ≈ 253 MB at N = 100, B = ₹100,000).
* **Recommendation:** use DP as the planner; keep Greedy as a baseline.

*(Timings are from one machine; see the notebook for method and caveats.)*

## Quick start

Requires **Python ≥ 3.12** and [`uv`](https://docs.astral.sh/uv/). The engine, CLI, web app and tests use the **standard library only**.

**On your laptop (VS Code)**

1. Clone the repo: `Ctrl/Cmd + Shift + P` → **Git: Clone** → **Clone from GitHub**.
2. Install the project's packages: `uv sync`
3. `Ctrl/Cmd + Shift + P` → **Python: Select Interpreter** → pick the `.venv` one.
4. Check it runs: `uv run main.py`

**In a Codespace:** on the repo page, **Code → Codespaces → Create codespace on main**. Everything installs automatically; run `uv run main.py` to check.

## Usage

### Command line — `main.py`

```bash
uv run main.py                                   # runs the 3 bundled cases (2 normal + 1 edge)
uv run main.py --file data/normal_peak.csv --days 3 --budget 1000
```

| Option | Default | Meaning |
| :-- | :-- | :-- |
| `--file PATH` | *(bundled cases)* | One inventory CSV (see [Input format](#input-data-format)) |
| `--days N` | `3` | Days until the next delivery; must be > 0 |
| `--budget ₹` | `2000` | Restock cap in whole rupees; must be ≥ 0 |

Example output (Weekend Peak):

```
--- 0/1 Knapsack DP ---
SKU     Item                   Shortfall  Packs  Cost(Rs)    Value
------------------------------------------------------------------
SKU13   Whole Wheat Atta 5kg           3      1       500      780
SKU14   Greek Yogurt 400g              3      1       500      780
Total Cost: Rs 1000 / Rs 1000 (Unused: Rs 0) | Total Priority Value: 1560

--- Greedy (Value/Cost Ratio) ---
SKU11   Instant Coffee 100g            3      1       200      345
SKU13   Whole Wheat Atta 5kg           3      1       500      780
Total Cost: Rs 700 / Rs 1000 (Unused: Rs 300) | Total Priority Value: 1125

Comparison: DP outperforms Greedy by +435 priority value.
```

### Web planner — `app.py`

```bash
uv run app.py        # then open http://localhost:8000
```

A single-page UI with: three **preset scenarios** (Weekday, Weekend Peak, Tight Budget), sliders for **delivery cycle** (1–30 days) and **budget** (₹0–₹100,000), **+ Upload CSV** for your own inventory, side-by-side **DP vs Greedy** cards with a budget-packing bar and runtime, and a **restock queue** showing days of stock left and each algorithm's decision. It also exposes `POST /api/plan` (JSON: `case`, `days`, `budget`, optional `csv_text`).

> ⚠️ A local demo: no authentication, listens on all interfaces (`0.0.0.0:8000`). Stop it with `Ctrl+C` and don't expose it to untrusted networks.

## Input data format

CSV with a header row, UTF-8 (no byte-order mark), exactly these columns:

| Column | Type | Rule | Meaning |
| :-- | :-- | :-- | :-- |
| `item_id` | text | — | SKU (keep unique) |
| `name` | text | — | Item name |
| `category` | text | — | Category |
| `current_stock` | integer | ≥ 0 | Units on hand |
| `daily_sales_rate` | number | ≥ 0 | Average units sold per day |
| `pack_size` | integer | > 0 | Units per supplier pack |
| `pack_cost` | integer | > 0 | ₹ per pack |
| `unit_price` | number | ≥ 0 | Retail ₹ per unit |
| `essential_weight` | number | > 0 | **1.5** essential · **1.0** standard · **0.8** discretionary |

Bundled files: `normal_standard.csv`, `normal_peak.csv`, `edge_tight_cap.csv`. `data/grocery_items.csv` is a **price list in a different schema** (used only by the catalogue notebook) — it is not a valid input for `--file`.

## Notebooks

Install the notebook tools once (the engine itself needs nothing extra):

```bash
uv add --dev matplotlib ipykernel
```

Then open a notebook in VS Code and select the `.venv` kernel. Every notebook finds the repo root by itself, so it runs from any folder inside the repo, and all of them ship with saved outputs.

| Notebook | What it answers | Run time |
| :-- | :-- | :-- |
| [`walkthrough.ipynb`](notebooks/walkthrough.ipynb) | *How does it work?* CSV → candidates → Greedy trace → the DP table and back-tracking → plan pictures; includes a playground cell | seconds |
| [`benchmark.ipynb`](notebooks/benchmark.ipynb) | *Is DP correct, how much better is it, how does it scale?* Brute-force validation, gap vs. budget tightness and store size, worst case, runtime/memory, GCD speed-up | ≈ 5 min (`QUICK_MODE` for a fast run) |
| [`sensitivity.ipynb`](notebooks/sensitivity.ipynb) | *What if…?* Budget thresholds, delivery interval, priority weights, ±20 % forecast error | seconds |
| [`catalog_simulation.ipynb`](notebooks/catalog_simulation.ipynb) | *Does it scale to a real store?* 100-item simulation on the price list; tier/category mix; what remains at risk | ≈ 10 s |

Notebook rules (see `notebooks/README.md` and `team.md`): one owner per notebook, never edit someone else's, run **Restart & Run All** before committing, and move useful logic into `greencart/`.

## Tests

```bash
uv run python -m unittest discover -s tests -v     # run from the repo root
```

Four tests: both algorithms stay within budget and DP ≥ Greedy on the standard case; DP strictly beats Greedy on the peak case; the tight-budget edge case returns an empty plan; overstocked items are skipped.

## Project structure

```
Group-3-ATP/
├── README.md                  ← you are here
├── team.md                    roles, file ownership, Git workflow
├── main.py                    command-line driver
├── app.py                     local web planner (stdlib http.server)
├── pyproject.toml, uv.lock    project metadata (no runtime dependencies)
├── greencart/                 the engine
│   ├── models.py              Item, RestockCandidate, RestockPlan (frozen dataclasses)
│   ├── loader.py              CSV loading & validation
│   └── algorithms.py          build_candidates, solve_dp, solve_greedy
├── data/
│   ├── normal_standard.csv    weekday scenario
│   ├── normal_peak.csv        weekend peak (DP beats Greedy)
│   ├── edge_tight_cap.csv     edge case: no pack fits the budget
│   └── grocery_items.csv      100-item price list (different schema)
├── tests/test_algorithms.py   unit tests
├── notebooks/                 walkthrough · benchmark · sensitivity · catalog_simulation
├── docs/
│   ├── pseudocode.md          decomposition & pseudocode
│   ├── assumptions.md         assumptions, scope, known limitations
│   ├── algorithmanalysis.md   Greedy vs DP: theory, benchmark, recommendation
│   ├── ai_usage_log.md        AI-assistance disclosure
│   └── img/                   figures used in the docs
└── members/                   one file per member (course convention)
```

## Documentation

| Document | Read it for |
| :-- | :-- |
| [`docs/pseudocode.md`](docs/pseudocode.md) | The algorithms in plain pseudocode, a worked trace, edge cases, complexity |
| [`docs/assumptions.md`](docs/assumptions.md) | What the model assumes (A1–A23) and verified known limitations (L1–L8) |
| [`docs/algorithmanalysis.md`](docs/algorithmanalysis.md) | Complexity, proofs, benchmark results, decision guide |
| [`docs/ai_usage_log.md`](docs/ai_usage_log.md) | How AI tools were used and checked |
| [`team.md`](team.md) | Who owns what, and how we collaborate |

## Limitations

The model is deliberately simple. Highlights (full list in [`docs/assumptions.md`](docs/assumptions.md)):

* Demand is a constant daily average; no seasonality, shelf life, substitution or multiple suppliers.
* Each item is restocked for its **whole** shortfall or not at all (0/1) — no partial packs.
* One cycle is optimised in isolation.
* Priority weights (1.5 / 1.0 / 0.8) are team judgement, not measured.
* Known robustness gaps (all documented with reproductions): NaN values in a CSV are not rejected, duplicate SKUs confuse the UI's row flags, a UTF-8 BOM breaks the CLI loader, and the DP's memory grows with `N × B`.

## Team

| Member | Role |
| :-- | :-- |
| Sreeram Seenikkannan | Team Leader — core engine, integration, tests |
| Raghav Khandelwal | Design & Framing — assumptions, flowchart |
| Thomas John Thekkekara | Algorithm Analysis — benchmark and analysis |
| Varun Karthik Nagaram | Data & QA — scenarios, edge cases |
| Athish Kiran Olety | Docs & Slides — README, AI log, presentation |

File-by-file ownership: [`team.md`](team.md).

## How we work

* **One owner per file**; only the owner edits it (table in `team.md`).
* **Branch → Pull Request → review → merge.** Create your branch from `main` (`git checkout -b <branch-name>`), push it, and open a PR. Never commit straight to `main`.
* **Adding a package:** `uv add package-name` (or `uv add --dev …` for notebook tools), then commit the changed `pyproject.toml` and `uv.lock` so teammates get it with `uv sync`.
* **Definition of done:** tests pass, `uv run main.py` runs, every quoted number is reproducible, assumptions are cited by ID, AI use is logged.

## AI usage

AI assistance is disclosed in [`docs/ai_usage_log.md`](docs/ai_usage_log.md): what was asked, what was kept or changed, and how the output was verified.
