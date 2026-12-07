from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    item_id: str
    name: str
    category: str
    current_stock: int
    daily_sales_rate: float
    pack_size: int
    pack_cost: int       # Cost per supplier pack in integer INR
    unit_price: float    # Retail selling price per unit in INR
    essential_weight: float  # 1.5 = essential, 1.0 = standard, 0.8 = discretionary


@dataclass(frozen=True)
class RestockCandidate:
    item: Item
    projected_demand: int
    shortfall: int
    packs_needed: int
    order_cost: int
    value: int           # Priority-weighted stockout revenue protected


@dataclass(frozen=True)
class RestockPlan:
    algorithm: str
    selected: list[RestockCandidate]
    total_cost: int
    total_value: int
    budget_cap: int
    unused_budget: int