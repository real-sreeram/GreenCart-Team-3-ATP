import json
import os
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from greencart.algorithms import build_candidates, solve_dp, solve_greedy
from greencart.loader import load_inventory

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

PRESETS = {
    "standard": {
        "label": "Weekday",
        "file": DATA_DIR / "normal_standard.csv",
        "days": 3,
        "budget": 2000,
    },
    "peak": {
        "label": "Weekend Peak",
        "file": DATA_DIR / "normal_peak.csv",
        "days": 3,
        "budget": 1000,
    },
    "tight": {
        "label": "Tight Budget",
        "file": DATA_DIR / "edge_tight_cap.csv",
        "days": 3,
        "budget": 200,
    },
}


def priority_tier(weight: float | None) -> str:
    if weight is None:
        return "Standard"
    if weight >= 1.4:
        return "Essential"
    if weight >= 0.95:
        return "Standard"
    return "Discretionary"


def serialize_plan(plan, runtime_ms: float) -> dict:
    ranked = sorted(plan.selected, key=lambda c: c.value, reverse=True)
    return {
        "total_value": plan.total_value,
        "total_cost": plan.total_cost,
        "unused_budget": plan.unused_budget,
        "runtime_ms": round(runtime_ms, 2),
        "selected": [
            {
                "rank": idx,
                "id": c.item.item_id,
                "name": c.item.name,
                "packs": c.packs_needed,
                "cost": c.order_cost,
                "value": c.value,
            }
            for idx, c in enumerate(ranked, start=1)
        ],
    }


def run_optimization(case_key: str, days: int, budget: int, csv_text: str | None = None) -> dict:
    tmp_path = None
    try:
        if csv_text and csv_text.strip():
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".csv", delete=False, encoding="utf-8", newline=""
            ) as tmp:
                tmp.write(csv_text)
                tmp_path = Path(tmp.name)
            items = load_inventory(tmp_path)
        else:
            preset = PRESETS.get(case_key, PRESETS["peak"])
            csv_path = preset["file"]
            if not csv_path.exists():
                return {"error": f"Could not find {csv_path.name} inside data/."}
            items = load_inventory(csv_path)
    except Exception as exc:
        return {"error": f"Could not read CSV data: {exc}"}
    finally:
        if tmp_path and tmp_path.exists():
            os.unlink(tmp_path)

    candidates = build_candidates(items, days)
    all_candidates_cost = sum(c.order_cost for c in candidates)

    if not candidates:
        return {
            "item_count": len(items),
            "all_candidates_cost": 0,
            "days": days,
            "budget": budget,
            "dp": None,
            "greedy": None,
            "shelf": [],
            "insight": {
                "type": "info",
                "tag": "NO RESTOCK NEEDED",
                "detail": f"All {len(items)} items have enough stock to last the {days}-day delivery cycle.",
            },
        }

    t0 = time.perf_counter()
    dp_plan = solve_dp(candidates, budget)
    dp_ms = (time.perf_counter() - t0) * 1000

    t0 = time.perf_counter()
    gr_plan = solve_greedy(candidates, budget)
    gr_ms = (time.perf_counter() - t0) * 1000

    dp_ids = {c.item.item_id for c in dp_plan.selected}
    gr_ids = {c.item.item_id for c in gr_plan.selected}

    shelf = []
    for c in candidates:
        stock = getattr(c.item, "current_stock", None)
        rate = getattr(c.item, "daily_sales_rate", None)
        weight = getattr(c.item, "essential_weight", None)
        days_left = round(stock / rate, 1) if (stock is not None and rate and rate > 0) else None
        shelf.append(
            {
                "id": c.item.item_id,
                "name": c.item.name,
                "tier": priority_tier(weight),
                "rate": rate,
                "days_left": days_left,
                "packs": c.packs_needed,
                "cost": c.order_cost,
                "value": c.value,
                "dp": c.item.item_id in dp_ids,
                "greedy": c.item.item_id in gr_ids,
            }
        )
    shelf.sort(key=lambda x: x["value"], reverse=True)

    diff = dp_plan.total_value - gr_plan.total_value
    if diff > 0:
        first_greedy = gr_plan.selected[0].item.name if gr_plan.selected else "a high-ratio item"
        insight = {
            "type": "win",
            "tag": f"OPTIMAL PLAN +{diff:,} PTS",
            "detail": (
                f"Simple Plan (Greedy) picked {first_greedy} first for its score-per-rupee ratio, "
                f"leaving ₹{gr_plan.unused_budget:,} unused. Optimal Plan (Knapsack DP) combined packs "
                f"to spend ₹{dp_plan.total_cost:,} of ₹{budget:,}."
            ),
        }
    elif dp_plan.total_value == 0:
        insight = {
            "type": "warn",
            "tag": "EDGE CASE: BUDGET TOO TIGHT",
            "detail": f"No supplier pack fits inside ₹{budget:,}. Both plans defer all items.",
        }
    else:
        insight = {
            "type": "info",
            "tag": f"TIE: {dp_plan.total_value:,} PTS",
            "detail": f"Optimal Plan (Knapsack DP) and Simple Plan (Greedy) chose the same restock list for this {days}-day cycle and ₹{budget:,} cap.",
        }

    return {
        "item_count": len(items),
        "all_candidates_cost": all_candidates_cost,
        "days": days,
        "budget": budget,
        "dp": serialize_plan(dp_plan, dp_ms),
        "greedy": serialize_plan(gr_plan, gr_ms),
        "shelf": shelf,
        "insight": insight,
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GreenCart — Store Restocking Planner</title>
<style>
  :root {
    --bg: #f8f7f5;
    --surface: #ffffff;
    --surface-muted: #f1f0ed;
    --ink: #111110;
    --muted: #625f5a;
    --subtle: #9c9890;
    --line: #e6e4df;
    --line-strong: #d4d1ca;
    --accent: #c2410c;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }
  * { box-sizing: border-box; }
  body { font-family: var(--sans); background: var(--bg); color: var(--ink); margin: 0; -webkit-font-smoothing: antialiased; }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 26px 24px 44px; }

  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; padding-bottom: 18px; border-bottom: 1px solid var(--line); margin-bottom: 18px; }
  .kicker { font-family: var(--mono); font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); margin-bottom: 4px; }
  h1 { margin: 0; font-size: 25px; font-weight: 700; letter-spacing: -0.03em; line-height: 1.1; }

  .nav-wrap { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
  .seg-nav { display: inline-flex; background: var(--surface-muted); padding: 4px; border-radius: 999px; border: 1px solid var(--line); gap: 2px; }
  .tab { font-family: var(--sans); font-size: 12.5px; font-weight: 500; padding: 7px 14px; background: transparent; color: var(--muted); border: none; border-radius: 999px; cursor: pointer; transition: all 0.15s ease; }
  .tab:hover { color: var(--ink); }
  .tab.active { background: var(--surface); color: var(--ink); font-weight: 600; box-shadow: 0 1px 2px rgba(0,0,0,0.06); }
  .upload-btn { font-family: var(--sans); font-size: 12.5px; font-weight: 600; padding: 8px 15px; background: var(--ink); color: #fff; border: none; border-radius: 999px; cursor: pointer; transition: opacity 0.15s ease; }
  .upload-btn:hover { opacity: 0.85; }

  .controls { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 16px 20px; display: grid; grid-template-columns: 1fr 1.5fr auto; gap: 22px; align-items: center; margin-bottom: 14px; }
  @media (max-width: 800px) { .controls { grid-template-columns: 1fr; } }
  .ctrl-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 7px; }
  .ctrl-head span { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
  .ctrl-head strong { font-family: var(--mono); font-size: 13px; font-variant-numeric: tabular-nums; }
  .ctrl-row { display: flex; align-items: center; gap: 10px; }
  .ctrl-sub { font-family: var(--mono); font-size: 11px; color: var(--muted); margin-top: 6px; }
  input[type="range"] { flex: 1; accent-color: var(--ink); cursor: pointer; height: 4px; }
  input[type="number"] { font-family: var(--mono); font-variant-numeric: tabular-nums; width: 88px; padding: 6px 10px; border: 1px solid var(--line); border-radius: 8px; font-size: 12.5px; background: var(--bg); color: var(--ink); outline: none; }
  input[type="number"]:focus { border-color: var(--ink); background: var(--surface); }
  .meta-box { text-align: right; font-family: var(--mono); font-size: 11.5px; color: var(--muted); line-height: 1.5; max-width: 240px; }
  .meta-box strong { color: var(--ink); }
  .custom-pill { display: inline-flex; align-items: center; gap: 6px; background: var(--ink); color: #fff; padding: 3px 10px; border-radius: 999px; font-size: 11px; margin-top: 5px; }
  .custom-pill button { border: none; background: none; color: #fff; cursor: pointer; padding: 0; font-size: 13px; }

  .verdict { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; padding: 12px 16px; border: 1px solid var(--line); background: var(--surface); border-radius: 12px; margin-bottom: 16px; font-size: 13.5px; line-height: 1.45; }
  .v-tag { font-family: var(--mono); font-size: 11px; font-weight: 700; letter-spacing: 0.04em; padding: 4px 10px; border-radius: 999px; background: var(--ink); color: #fff; white-space: nowrap; }
  .verdict.win .v-tag { background: var(--accent); }
  .verdict.warn .v-tag { background: #b45309; }

  .grid { display: grid; grid-template-columns: minmax(0, 1fr) 36px minmax(0, 1fr); gap: 10px; align-items: stretch; margin-bottom: 16px; }
  .cmp-col { display: flex; align-items: flex-start; justify-content: center; padding-top: 96px; }
  .cmp-sign { font-family: var(--mono); font-size: 26px; font-weight: 600; color: var(--subtle); line-height: 1; user-select: none; }
  .cmp-sign.win { color: var(--accent); }
  @media (max-width: 860px) { .grid { grid-template-columns: 1fr; } .cmp-col { padding: 4px 0; align-items: center; } }

  .card, .shelf-card { background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 20px; }
  .card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; padding-bottom: 14px; border-bottom: 1px solid var(--line); margin-bottom: 14px; }
  .card h2 { margin: 0 0 3px; font-size: 16px; font-weight: 700; letter-spacing: -0.02em; }
  .card-sub { margin: 0; font-size: 12px; color: var(--muted); }
  .card-actions { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
  .time-pill { font-family: var(--mono); font-size: 11px; color: var(--muted); background: var(--surface-muted); padding: 4px 9px; border-radius: 999px; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .export-btn { font-family: var(--mono); font-size: 11px; font-weight: 600; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); cursor: pointer; white-space: nowrap; transition: all 0.15s ease; }
  .export-btn:hover { background: var(--ink); color: #fff; border-color: var(--ink); }

  .metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 16px; }
  .metrics div { background: var(--bg); padding: 10px 12px; border-radius: 10px; }
  .metrics span { display: block; font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 3px; }
  .metrics strong { font-family: var(--mono); font-size: 17px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .metrics small { font-size: 11px; font-weight: 500; color: var(--muted); margin-left: 2px; }

  .knapsack-wrap { margin-bottom: 16px; }
  .knapsack-label { display: flex; justify-content: space-between; font-family: var(--mono); font-size: 11px; color: var(--muted); margin-bottom: 6px; }
  .knapsack-track { display: flex; height: 30px; width: 100%; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; background: var(--bg); }
  .k-seg { display: flex; align-items: center; justify-content: center; color: #fff; font-family: var(--mono); font-size: 10.5px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 0 8px; border-right: 1px solid rgba(255,255,255,0.3); transition: width 0.2s ease; }
  .k-seg:last-child { border-right: none; }
  .k-unused { display: flex; align-items: center; justify-content: center; font-family: var(--mono); font-size: 10.5px; color: var(--muted); white-space: nowrap; overflow: hidden; padding: 0 8px; background: repeating-linear-gradient(-45deg, #f5f5f4, #f5f5f4 5px, #e7e5e4 5px, #e7e5e4 10px); }

  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { text-align: left; padding: 9px 6px; border-bottom: 1px solid var(--line); }
  tbody tr:last-child td { border-bottom: none; }
  th { font-family: var(--mono); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); font-weight: 600; }
  td.num, th.num { text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; }
  .rank { font-family: var(--mono); font-size: 11px; font-weight: 700; color: var(--muted); width: 28px; }
  .sku { font-family: var(--mono); font-size: 10.5px; color: var(--subtle); margin-left: 5px; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 999px; margin-right: 7px; vertical-align: middle; }
  .empty { font-family: var(--mono); font-size: 12px; color: var(--muted); background: var(--bg); border: 1px dashed var(--line-strong); padding: 14px; border-radius: 10px; margin: 0; }

  .shelf-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  .shelf-card h3 { margin: 0; font-size: 14.5px; font-weight: 700; letter-spacing: -0.01em; }
  .shelf-sub { margin: 0; font-size: 12px; color: var(--muted); }

  .badge { font-family: var(--mono); font-size: 10.5px; font-weight: 600; padding: 3px 9px; border-radius: 999px; display: inline-block; }
  .b-dp { background: var(--ink); color: #fff; }
  .b-gr { background: var(--surface-muted); color: var(--ink); }
  .b-defer { color: var(--subtle); border: 1px solid var(--line); }
  .tier { font-family: var(--mono); font-size: 10px; font-weight: 600; padding: 2px 8px; border-radius: 999px; display: inline-block; }
  .t-ess { background: #ffedd5; color: #9a3412; }
  .t-std { background: var(--surface-muted); color: var(--muted); }
  .t-dis { background: transparent; color: var(--subtle); border: 1px solid var(--line); }
  .urgent { color: var(--accent); font-weight: 700; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="kicker">GreenCart Inventory Operations</div>
      <h1>Store Restocking Planner</h1>
    </div>
    <div class="nav-wrap">
      <div class="seg-nav">
        <button class="tab" data-case="standard">Weekday</button>
        <button class="tab active" data-case="peak">Weekend Peak</button>
        <button class="tab" data-case="tight">Tight Budget</button>
      </div>
      <label class="upload-btn">
        + Upload CSV
        <input type="file" id="csvFile" accept=".csv" hidden>
      </label>
    </div>
  </header>

  <div class="controls">
    <div>
      <div class="ctrl-head">
        <span>Delivery Cycle (No Emergency Orders)</span>
        <strong id="daysVal">3 days</strong>
      </div>
      <div class="ctrl-row">
        <input type="range" id="daysRange" min="1" max="14" value="3">
        <input type="number" id="daysNum" min="1" max="30" value="3">
      </div>
    </div>
    <div>
      <div class="ctrl-head">
        <span>Per-Cycle Budget Cap</span>
        <strong id="budgetVal">₹1,000</strong>
      </div>
      <div class="ctrl-row">
        <input type="range" id="budgetRange" min="0" max="20000" step="50" value="1000">
        <input type="number" id="budgetNum" min="0" max="100000" step="50" value="1000">
      </div>
      <div id="budgetContext" class="ctrl-sub">All eligible packs cost: —</div>
    </div>
    <div class="meta-box">
      <div id="metaCounts">Loading...</div>
      <div id="customBadge"></div>
    </div>
  </div>

  <div id="verdict" class="verdict">Loading optimization...</div>

  <div id="cardsGrid" class="grid"></div>
  <div id="shelfWrap"></div>
</div>

<script>
const PRESET_DEFAULTS = {
  standard: { days: 3, budget: 2000, maxBudget: 15000 },
  peak: { days: 3, budget: 1000, maxBudget: 20000 },
  tight: { days: 3, budget: 200, maxBudget: 10000 },
};

const PALETTE = ["#18181b", "#c2410c", "#1d4ed8", "#0f766e", "#a16207", "#6d28d9", "#be123c", "#3f6212"];

let state = { caseKey: "peak", days: 3, budget: 1000, csvText: null, csvName: null };
let lastData = null;
let timer = null;
const fmt = (n) => Number(n).toLocaleString("en-IN");

function colorForId(id, colorMap) {
  if (!colorMap[id]) {
    colorMap[id] = PALETTE[Object.keys(colorMap).length % PALETTE.length];
  }
  return colorMap[id];
}

function tierBadge(tier) {
  const cls = tier === "Essential" ? "t-ess" : (tier === "Discretionary" ? "t-dis" : "t-std");
  return `<span class="tier ${cls}">${tier}</span>`;
}

function downloadOrderCsv() {
  if (!lastData || !lastData.dp || !lastData.dp.selected.length) return;
  const plan = lastData.dp;
  const header = ["Rank", "Item ID", "Item Name", "Packs", "Order Cost (INR)", "Priority Score"];
  const rows = plan.selected.map((c) => [
    c.rank,
    c.id,
    `"${String(c.name).replace(/"/g, '""')}"`,
    c.packs,
    c.cost,
    c.value,
  ]);
  rows.push(["", "", "TOTAL", "", plan.total_cost, plan.total_value]);

  const csvContent = [header.join(","), ...rows.map((r) => r.join(","))].join("\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `greencart_order_${state.caseKey}_${state.budget}.csv`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function syncInputs() {
  document.getElementById("daysRange").value = Math.min(14, state.days);
  document.getElementById("daysNum").value = state.days;
  document.getElementById("daysVal").textContent = `${state.days} day${state.days === 1 ? "" : "s"}`;

  const bRange = document.getElementById("budgetRange");
  if (state.budget > Number(bRange.max)) bRange.max = Math.ceil(state.budget / 1000) * 1000;
  bRange.value = state.budget;
  document.getElementById("budgetNum").value = state.budget;
  document.getElementById("budgetVal").textContent = `₹${fmt(state.budget)}`;

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.case === state.caseKey);
  });

  document.getElementById("customBadge").innerHTML = state.csvName
    ? `<span class="custom-pill">${state.csvName} <button onclick="clearCsv()" title="Back to preset">×</button></span>`
    : "";
}

function clearCsv() {
  state.csvText = null;
  state.csvName = null;
  document.getElementById("csvFile").value = "";
  syncInputs();
  fetchPlan();
}

function scheduleFetch() {
  clearTimeout(timer);
  timer = setTimeout(fetchPlan, 35);
}

async function fetchPlan() {
  try {
    const res = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        case: state.caseKey,
        days: state.days,
        budget: state.budget,
        csv_text: state.csvText,
      }),
    });
    const data = await res.json();
    render(data);
  } catch (err) {
    const v = document.getElementById("verdict");
    v.className = "verdict warn";
    v.innerHTML = `<span class="v-tag">CONNECTION ERROR</span><span>Make sure <code>python app.py</code> is running.</span>`;
  }
}

function renderKnapsackBar(plan, budget, colorMap) {
  if (budget <= 0) {
    return `<div class="knapsack-wrap"><div class="knapsack-label"><span>BUDGET PACKING</span><span>0%</span></div><div class="knapsack-track"><div class="k-unused" style="width:100%">₹0 Budget</div></div></div>`;
  }
  const pctUsed = Math.min(100, Math.round((plan.total_cost / budget) * 100));
  let segments = plan.selected.map((c) => {
    const w = (c.cost / budget) * 100;
    const col = colorForId(c.id, colorMap);
    const shortName = c.name.split(" ").slice(0, 2).join(" ");
    const label = w >= 18 ? `${shortName} · ₹${fmt(c.cost)}` : (w >= 9 ? `₹${fmt(c.cost)}` : "");
    return `<div class="k-seg" style="width:${w}%;background:${col}" title="${c.name} — ₹${fmt(c.cost)} (${Math.round(w)}%)">${label}</div>`;
  }).join("");

  const unusedPct = Math.max(0, 100 - (plan.total_cost / budget) * 100);
  if (unusedPct > 0.5) {
    const uLabel = unusedPct >= 16 ? `Unused ₹${fmt(plan.unused_budget)}` : "";
    segments += `<div class="k-unused" style="width:${unusedPct}%" title="Unused Budget: ₹${fmt(plan.unused_budget)}">${uLabel}</div>`;
  }

  return `
    <div class="knapsack-wrap">
      <div class="knapsack-label"><span>BUDGET PACKING</span><span>${pctUsed}% USED</span></div>
      <div class="knapsack-track">${segments}</div>
    </div>`;
}

function renderCard(plan, title, subtitle, budget, colorMap, showExport = false) {
  const rows = plan.selected.length
    ? `<table><thead><tr><th>#</th><th>Item</th><th class="num">Packs</th><th class="num">Cost</th><th class="num">Priority Score</th></tr></thead><tbody>` +
      plan.selected.map((c) => {
        const col = colorForId(c.id, colorMap);
        return `<tr><td class="rank">#${c.rank}</td><td><span class="dot" style="background:${col}"></span>${c.name}<span class="sku">${c.id}</span></td><td class="num">${c.packs}</td><td class="num">₹${fmt(c.cost)}</td><td class="num"><strong>${fmt(c.value)} pts</strong></td></tr>`;
      }).join("") +
      `</tbody></table>`
    : `<p class="empty">No supplier packs fit inside this budget cap. All items deferred.</p>`;

  const exportBtn = showExport && plan.selected.length
    ? `<button type="button" class="export-btn" onclick="downloadOrderCsv()">Download CSV</button>`
    : "";

  return `
    <div class="card">
      <div class="card-head">
        <div><h2>${title}</h2><p class="card-sub">${subtitle}</p></div>
        <div class="card-actions">
          ${exportBtn}
          <span class="time-pill">${plan.runtime_ms.toFixed(2)} ms</span>
        </div>
      </div>
      <div class="metrics">
        <div><span>Priority Score</span><strong>${fmt(plan.total_value)}<small>pts</small></strong></div>
        <div><span>Budget Spent</span><strong>₹${fmt(plan.total_cost)}</strong></div>
        <div><span>Unused</span><strong>₹${fmt(plan.unused_budget)}</strong></div>
      </div>
      ${renderKnapsackBar(plan, budget, colorMap)}
      ${rows}
    </div>`;
}

function render(data) {
  const verdict = document.getElementById("verdict");
  const grid = document.getElementById("cardsGrid");
  const shelfWrap = document.getElementById("shelfWrap");
  lastData = data;

  if (data.error) {
    verdict.className = "verdict warn";
    verdict.innerHTML = `<span class="v-tag">ERROR</span><span>${data.error}</span>`;
    grid.innerHTML = "";
    shelfWrap.innerHTML = "";
    return;
  }

  const dpOrdered = data.dp ? data.dp.selected.length : 0;
  document.getElementById("metaCounts").innerHTML =
    `<strong>${data.item_count}</strong> catalog items · <strong>${dpOrdered}</strong> ordered (DP)`;

  const allCost = data.all_candidates_cost || 0;
  document.getElementById("budgetContext").textContent =
    `All eligible packs cost: ₹${fmt(allCost)} · Cycle: ${data.days}d`;

  verdict.className = `verdict ${data.insight.type}`;
  verdict.innerHTML = `<span class="v-tag">${data.insight.tag}</span><span>${data.insight.detail}</span>`;

  if (!data.dp) {
    grid.innerHTML = "";
    shelfWrap.innerHTML = "";
    return;
  }

  const colorMap = {};
  data.shelf.forEach((s) => colorForId(s.id, colorMap));

  const sign = data.dp.total_value > data.greedy.total_value ? ">" : (data.dp.total_value < data.greedy.total_value ? "<" : "=");
  const signCls = sign === ">" ? "cmp-sign win" : "cmp-sign";

  grid.innerHTML =
    renderCard(data.dp, "Optimal Plan (Knapsack DP)", "Evaluates pack combinations to maximize priority score.", data.budget, colorMap, true) +
    `<div class="cmp-col"><div class="${signCls}" title="Optimal Plan (Knapsack DP) ${sign} Simple Plan (Greedy)">${sign}</div></div>` +
    renderCard(data.greedy, "Simple Plan (Greedy)", "Picks highest score-per-rupee packs one by one.", data.budget, colorMap, false);

  const shelfRows = data.shelf.map((s) => {
    const daysText = s.days_left !== null ? `${s.days_left}d` : "—";
    const daysCls = (s.days_left !== null && s.days_left <= 1) ? "num urgent" : "num";
    return `
      <tr>
        <td><span class="dot" style="background:${colorForId(s.id, colorMap)}"></span>${s.name}<span class="sku">${s.id}</span></td>
        <td>${tierBadge(s.tier)}</td>
        <td class="${daysCls}">${daysText}</td>
        <td class="num">${s.rate !== null ? s.rate + "/day" : "—"}</td>
        <td class="num">${s.packs}</td>
        <td class="num">₹${fmt(s.cost)}</td>
        <td class="num"><strong>${fmt(s.value)} pts</strong></td>
        <td><span class="badge ${s.dp ? "b-dp" : "b-defer"}">${s.dp ? "RESTOCK" : "DEFER"}</span></td>
        <td><span class="badge ${s.greedy ? "b-gr" : "b-defer"}">${s.greedy ? "RESTOCK" : "DEFER"}</span></td>
      </tr>`;
  }).join("");

  shelfWrap.innerHTML = `
    <div class="shelf-card">
      <div class="shelf-head">
        <h3>Restock Queue (${data.shelf.length} items)</h3>
        <p class="shelf-sub">Priority Score (pts) = Expected lost sales × Essential weight</p>
      </div>
      <table>
        <thead>
          <tr><th>Item</th><th>Tier</th><th class="num">Days Left</th><th class="num">Sales Rate</th><th class="num">Packs</th><th class="num">Cost</th><th class="num">Priority Score</th><th>Optimal</th><th>Simple</th></tr>
        </thead>
        <tbody>${shelfRows}</tbody>
      </table>
    </div>`;
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    const k = btn.dataset.case;
    state.caseKey = k;
    state.days = PRESET_DEFAULTS[k].days;
    state.budget = PRESET_DEFAULTS[k].budget;
    document.getElementById("budgetRange").max = PRESET_DEFAULTS[k].maxBudget;
    syncInputs();
    fetchPlan();
  });
});

["daysRange", "daysNum"].forEach((id) => {
  document.getElementById(id).addEventListener("input", (e) => {
    state.days = Math.max(1, Math.min(30, parseInt(e.target.value, 10) || 1));
    syncInputs();
    scheduleFetch();
  });
});

["budgetRange", "budgetNum"].forEach((id) => {
  document.getElementById(id).addEventListener("input", (e) => {
    state.budget = Math.max(0, Math.min(100000, parseInt(e.target.value, 10) || 0));
    syncInputs();
    scheduleFetch();
  });
});

document.getElementById("csvFile").addEventListener("change", (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    state.csvText = reader.result;
    state.csvName = file.name;
    syncInputs();
    fetchPlan();
  };
  reader.readAsText(file);
});

syncInputs();
fetchPlan();
</script>
</body>
</html>
"""


class GreenCartHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        encoded = HTML_PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_POST(self) -> None:
        if self.path != "/api/plan":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {}

        case_key = payload.get("case", "peak")
        days = max(1, min(30, int(payload.get("days", 3))))
        budget = max(0, min(100000, int(payload.get("budget", 1000))))
        csv_text = payload.get("csv_text")

        result = run_optimization(case_key, days, budget, csv_text)
        encoded = json.dumps(result).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format: str, *args) -> None:
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), GreenCartHandler)
    print("GreenCart UI running at http://localhost:8000 (Press Ctrl+C to stop)")
    server.serve_forever()