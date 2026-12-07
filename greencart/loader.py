import csv
import hashlib
from pathlib import Path
from greencart.models import Item


CATEGORY_WEIGHTS = {
    "grains & flours": 1.6,
    "pulses": 1.5,
    "vegetables": 1.6,
    "dairy": 1.5,
    "spices": 1.2,
    "cleaning & household": 1.1,
    "beauty & hygiene": 1.0,
    "kitchen, garden & pets": 0.9,
    "gourmet & world food": 0.8,
}


def _deterministic_int(seed_text: str, low: int, high: int) -> int:
    """Return a consistent integer in [low, high] for a given item."""
    digest = int(hashlib.md5(seed_text.encode("utf-8")).hexdigest()[:8], 16)
    return low + (digest % (high - low + 1))


def load_inventory(filepath: str | Path) -> list[Item]:
    """Load and validate grocery inventory items from either a full or 5-column catalog CSV."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Inventory file not found: {path}")

    items: list[Item] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError("CSV file is empty or missing a header row.")

        headers = {h.strip() for h in reader.fieldnames if h}
        is_catalog = {"ID", "Item", "Price (INR)"}.issubset(headers)

        for row_num, row in enumerate(reader, start=2):
            if is_catalog:
                item_id = row["ID"].strip()
                unit = row.get("Unit", "").strip()
                raw_name = row["Item"].strip()
                name = f"{raw_name} ({unit})" if unit else raw_name
                category = row.get("Category", "General").strip()
                unit_price = float(row["Price (INR)"])

                # Generate realistic, repeatable inventory metrics from the catalog item
                daily_sales_rate = float(_deterministic_int(f"rate:{item_id}:{raw_name}", 2, 10))
                current_stock = _deterministic_int(f"stock:{item_id}:{raw_name}", 0, 20)
                pack_size = _deterministic_int(f"pack:{item_id}:{raw_name}", 4, 10)
                pack_cost = max(1, round(unit_price * pack_size * 0.85))
                essential_weight = CATEGORY_WEIGHTS.get(category.lower(), 1.0)
            else:
                item_id = row["item_id"].strip()
                name = row["name"].strip()
                category = row["category"].strip()
                current_stock = int(row["current_stock"])
                daily_sales_rate = float(row["daily_sales_rate"])
                pack_size = int(row["pack_size"])
                pack_cost = int(row["pack_cost"])
                unit_price = float(row["unit_price"])
                essential_weight = float(row["essential_weight"])

            if current_stock < 0 or daily_sales_rate < 0 or unit_price < 0:
                raise ValueError(f"Row {row_num}: stock, sales rate, and price must be >= 0.")
            if pack_size <= 0 or pack_cost <= 0 or essential_weight <= 0:
                raise ValueError(f"Row {row_num}: pack_size, pack_cost, and essential_weight must be > 0.")

            items.append(
                Item(
                    item_id=item_id,
                    name=name,
                    category=category,
                    current_stock=current_stock,
                    daily_sales_rate=daily_sales_rate,
                    pack_size=pack_size,
                    pack_cost=pack_cost,
                    unit_price=unit_price,
                    essential_weight=essential_weight,
                )
            )
    return items