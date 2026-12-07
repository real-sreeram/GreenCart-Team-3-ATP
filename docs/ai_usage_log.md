# AI Usage Log

This log records **every use of an AI tool** in the GreenCart project: what was asked, what the AI produced, what the team kept or changed, and **how the result was checked**. Its purpose is honesty and reproducibility — a reader should be able to tell which parts of the project were AI-assisted and how much to trust them.

**Contents:** [1 Principles](#1-principles) · [2 Index of entries](#2-index-of-entries) · [3 Entry AI-001](#3-entry-ai-001--documentation-notebooks-and-analysis-suite) · [4 Earlier / other AI use](#4-earlier-and-other-ai-use-to-be-completed-by-members) · [5 Entry template](#5-entry-template) · [6 Review checklist](#6-human-review-checklist-for-ai-001) · [7 Member declarations](#7-member-declarations)

---

## 1. Principles

1. **Disclose.** Any AI assistance — code, text, analysis, explanations that shaped a decision — gets an entry.
2. **Verify.** AI output is a draft. Numbers must be reproducible from a command or notebook cell; code must run; claims about the code must be checked against the code.
3. **Own it.** A member who commits AI-assisted work has read and understood it and can explain it.
4. **Be specific.** Say what was asked and what changed afterwards, not just "used ChatGPT/Claude".
5. **No secrets.** Do not paste credentials or personal data into AI tools.
6. **Record corrections.** When the AI was wrong and we caught it, write it down — that is the most useful part of a log.

## 2. Index of Entries

| ID | Date | Tool | Member | Purpose | Status |
| :-: | :-- | :-- | :-- | :-- | :-- |
| **AI-001** | 2026-12-02 | Claude (Anthropic) | *[name of the member who ran the session — add]* | Project documentation, analysis notebooks, benchmark | Drafted by AI · **human review pending** (§6) |
| AI-002 | | | | *(add further entries here)* | |

## 3. Entry AI-001 — Documentation, notebooks and analysis suite

| Field | Details |
| :-- | :-- |
| **Date** | 2026-12-02 |
| **Tool / model** | Claude (Anthropic), *Claude Sonnet 5.5*, used through the claude.ai chat interface with a sandboxed code-execution environment (Python 3.12.3, Linux). The sandbox had **no internet access**. |
| **Used by** | *[member name — add]* |
| **Input given to the AI** | The repository as a zip file (`Group-3-ATP-main.zip`): source, data, tests, existing docs and the old `benchmark.ipynb`. |
| **Purpose** | Produce the project's documentation set and analysis notebooks, and improve the benchmark. |

### 3.1 What was asked (summary of the prompts)

1. *"Go through all the files in this zip."* Then, in one message: replace `README.md`; make proper notebooks that add value; make a perfect `team.md`; write `algorithmanalysis.md` comparing Greedy with DP; make an **improved analysis/benchmark**; make `pseudocode.md` with all the basic pseudocode; make a complete `assumptions.md`; make a perfect `docs/ai_usage_log.md`; do it comprehensively and carefully.
2. *"Give me all the files; make anything pending complete."*

### 3.2 What the AI did

| Step | Action |
| :-: | :-- |
| 1 | Listed and read **every file** in the repository (code, CSVs, existing docs, the 127 KB benchmark notebook with its outputs). |
| 2 | **Ran the project**: `main.py` (all three bundled cases), the unit tests (4 passing), and the web server on loopback (GET `/`, three presets, clamping, error paths). |
| 3 | **Probed behaviour** with small experiments (floating-point `ceil`, NaN/inf values, duplicate IDs, BOM files, boundary budgets, malformed API input) to document the code as it *actually* behaves. |
| 4 | **Designed and executed experiments** for the benchmark (brute-force oracle, tightness-normalised gap study, granularity study, adversarial instance, scaling, memory, GCD scaling) and wrote the four notebooks. |
| 5 | **Executed the notebooks** in the sandbox (the notebook tools `nbformat`/`jupyter` were unavailable, so a small custom runner executed every cell and embedded the real outputs and figures into standard `.ipynb` files). Each notebook's code was also re-run as a script from the repository root; the benchmark was re-run in `QUICK_MODE`. |
| 6 | Wrote the documents, quoting numbers from those runs, then corrected statements that the data contradicted (see §3.4). |

### 3.3 Files produced and the level of AI involvement

| File | Status | AI contribution | Facts that came from the team |
| :-- | :-- | :-- | :-- |
| `README.md` | Replaces old file | Drafted in full | Problem text, member names, setup/`uv` instructions (from the old README) |
| `team.md` | Replaces old file | Drafted in full | Member names, roles, file ownership, branch names, Git workflow (from the old `team.md`) |
| `docs/pseudocode.md` | Replaces old file | Drafted; kept the original structure and extended it | Original formulation, module list and edge cases |
| `docs/assumptions.md` | New | Drafted in full | The code, CSVs and brief it documents |
| `docs/algorithmanalysis.md` | New | Drafted in full | The two algorithms in `greencart/algorithms.py` |
| `docs/ai_usage_log.md` | New | Drafted in full | Nothing beyond this session (§4) |
| `docs/img/*.png` | New | Generated by the notebooks | — |
| `notebooks/benchmark.ipynb` | Replaces old file | Rewritten in full | Idea of comparing DP and Greedy; the v1 generator is kept verbatim for comparison |
| `notebooks/walkthrough.ipynb`, `sensitivity.ipynb`, `catalog_simulation.ipynb` | New | Written in full | `data/*.csv` |

**Not modified by the AI:** `greencart/`, `main.py`, `app.py`, `tests/`, `data/`, `pyproject.toml`, `uv.lock`, `members/README.md`, `notebooks/README.md`. All findings about the code are documented (`assumptions.md` §7) rather than "fixed".

### 3.4 Verification performed in the session

| Check | Result |
| :-- | :-- |
| `python main.py` and the unit tests before writing anything | All three cases ran; 4/4 tests passed. |
| Walkthrough notebook replicates `build_candidates`, `solve_greedy`, `solve_dp` by hand | Each replica is checked with an `assert` against the real function. |
| DP vs. exhaustive brute force | 391 random instances, 0 mismatches; 0 invariant violations. |
| Notebook code re-run from the repository root; run from outside the repo | Works from the root; fails with a clear message outside the repo. |
| Benchmark in `QUICK_MODE` | Runs end to end. |
| Numbers in the docs | Copied from the executed notebooks' outputs. |

**Mistakes the AI made and corrected during the session** (kept here on purpose):

| # | What was wrong | How it was caught | Fix |
| :-: | :-- | :-- | :-- |
| 1 | Assumed `1.1 × 10` triggers a floating-point `ceil` bug. | Ran it: the product is exactly `11.0`. | Searched systematically instead; the real cases are rare (38 of 90,000, only at T = 15, 25, 30) — documented as **L1**. |
| 2 | Hypothesised that Greedy's value can *drop* when the budget increases. | Tested on thousands of points: never happened. | Dropped the claim; reported "never decreased in any sampled case". |
| 3 | Wrote that "if the delivery gap doubles the budget needs to roughly double". | The sensitivity output showed the cost of restocking everything rose 3.2× from T = 3 to T = 6. | Rewrote the interpretation (need grows faster than T; coverage can hit 0 %). |
| 4 | Wrote that forecast-error stability would show "robust" picks. | Output: the baseline plan survived ±20 % noise in only ≈ 52 % / ≈ 24 % of draws. | Rewrote the text to say the bundled scenarios are *not* stable. |
| 5 | Wrote DP time is "linear in B" and memory "≈ 0.2 GB". | Measured exponent 1.15 and 253 MB. | Corrected the notebook text and docs. |
| 6 | Used a wrong cost in a boundary-budget test. | Result looked inconsistent. | Re-ran with the correct cost. |

### 3.5 Decisions needing a human

These were judgement calls by the AI; the team should confirm or change them.

1. **Ownership.** `team.md` assigns the four notebooks and `docs/algorithmanalysis.md` to **Thomas** (Algorithm Analysis role). The original `team.md` did not list these files.
2. **Team name.** The old `team.md` was titled "Team-2-ATP" while the README and repository say Team 3; the new file says **Team 3**.
3. **Notebook naming.** `notebooks/README.md` asks for `yourname-topic.ipynb` scratch files, but `team.md` assigns the shared `benchmark.ipynb`. The new notebooks use descriptive names. The team may want to update `notebooks/README.md`.
4. **Notebook dependencies.** The notebooks need `matplotlib` (+ `ipykernel`), which `pyproject.toml` does not declare. The docs tell users to run `uv add --dev matplotlib ipykernel`; the AI did **not** edit `pyproject.toml`/`uv.lock` (it could not regenerate the lock file offline).
5. **Findings L1–L8** are documented, not fixed. Fixing them is a change to code the Team Leader owns.

### 3.6 Limitations of this AI-produced work

* **Notebook outputs come from the sandbox**, not from a Jupyter kernel on a team laptop. Quality numbers are seeded and will reproduce; **timings will differ**.
* **Synthetic data.** Benchmark stores and the catalogue simulation (except prices) are generated; they illustrate behaviour and are not GreenCart's real numbers.
* **Mermaid diagrams** in the README and `pseudocode.md` were written but **not rendered** in the sandbox; check them on GitHub.
* The AI cannot know the team's real meeting history, task completion or individual contributions, so `team.md` contains **only** facts present in the original files.
* AI can be confidently wrong. See the mistakes in §3.4 — that is why §6 asks for human re-verification.

## 4. Earlier and Other AI Use (to be completed by members)

> **This log deliberately does not guess.** It records only what is known: the session above. If any member used an AI tool earlier — for the code in `greencart/`, `main.py`, `app.py`, the tests, the CSV data, the original pseudocode or README text, brainstorming, debugging — **that member must add an entry** using the template in §5, or state "no AI used". Leaving a gap here and submitting the log as complete would be inaccurate.

| Area | Member | AI used? (yes / no) | Entry ID |
| :-- | :-- | :-- | :-- |
| `greencart/` engine and `main.py` | | | |
| `app.py` (web planner) | | | |
| `tests/` | | | |
| `data/*.csv` scenarios | | | |
| Original `docs/pseudocode.md` | | | |
| Slides / Presentation | | | |
| Other | | | |

## 5. Entry Template

Copy this block, fill it in, and add a row to the index (§2).

```markdown
### Entry AI-00X — <short title>

| Field | Details |
| :-- | :-- |
| Date | YYYY-MM-DD |
| Tool / model | e.g. ChatGPT (GPT-…), Claude (…), Copilot — and how it was accessed |
| Used by | Member name |
| Files / topic | What the AI helped with |
| Prompt(s) | The actual request, or a faithful summary (paste key prompts) |
| What the AI produced | A sentence or two |
| What we kept / changed | Be specific: lines, functions, wording |
| How we verified it | Tests run, numbers re-derived, docs/code compared, expert check |
| Errors found in the AI output | What was wrong and how it was fixed (or "none found") |
| Understanding check | Which member can explain this work without the AI? |
```

## 6. Human Review Checklist for AI-001

AI-001 is **not complete until a member has done and ticked these.** (Commands assume the repository root.)

- [ ] Read `README.md`, `team.md`, `docs/*.md` end to end; fix anything that does not match what the team actually did.
- [ ] `uv run main.py` and `uv run python -m unittest discover -s tests -v` — confirm results match the README.
- [ ] `uv add --dev matplotlib ipykernel`, then **Restart & Run All** on each notebook; confirm the *quality* numbers (gains, counts) match the documents. (Timings will differ — that is expected.)
- [ ] Spot-check three claims in `docs/assumptions.md` §7 by reproducing them (e.g. L1: `import math; math.ceil(2.2 * 25)` gives `56`).
- [ ] Open the Mermaid diagrams on GitHub and confirm they render.
- [ ] Confirm or change the decisions in §3.5, then update `team.md` accordingly.
- [ ] Fill in the *Used by* fields (§2, §3) and complete §4.
- [ ] Be able to explain, without the AI: the DP recurrence, why Greedy can fail (the ₹100 staple vs. bulk pack example), and why memory — not time — limits the DP.

## 7. Member Declarations

Each member confirms that this log is complete for their own work and that they can explain what they submitted.

| Member | Declaration (initial / date) |
| :-- | :-- |
| Sreeram Seenikkannan | |
| Raghav Khandelwal | |
| Varun Karthik Nagaram | |
| Thomas John Thekkekara | |
| Athish Kiran Olety | |
