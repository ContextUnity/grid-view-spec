"""Pure sample data for GridViewSpec demo showcases.

All data is static and in-memory to keep the demo self-contained and minimal.
In a real host you would query ORM / services here (inside the loader).
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

# Simple table showcase data
SAMPLE_PRODUCTS: tuple[dict[str, Any], ...] = (
    {"sku": "A-100", "name": "Wireless Mouse", "category": "Accessories", "stock": 45, "price": 29.99, "updated": "2026-06-20"},
    {"sku": "B-220", "name": "USB-C Hub", "category": "Accessories", "stock": 12, "price": 49.50, "updated": "2026-06-18"},
    {"sku": "C-301", "name": "Mechanical Keyboard", "category": "Peripherals", "stock": 0, "price": 89.00, "updated": "2026-06-10"},
    {"sku": "D-410", "name": "27\" Monitor", "category": "Displays", "stock": 7, "price": 299.99, "updated": "2026-06-22"},
    {"sku": "E-550", "name": "Laptop Stand", "category": "Accessories", "stock": 33, "price": 34.95, "updated": "2026-06-15"},
    {"sku": "F-660", "name": "Webcam 1080p", "category": "Peripherals", "stock": 19, "price": 59.00, "updated": "2026-06-21"},
)


# Dashboard showcase data (sales-like)
SAMPLE_SALES: tuple[dict[str, Any], ...] = (
    {"id": 1, "date": "2026-06-01", "region": "West", "product": "Mouse", "qty": 12, "amount": 359.88, "status": "shipped"},
    {"id": 2, "date": "2026-06-02", "region": "East", "product": "Hub", "qty": 5, "amount": 247.50, "status": "shipped"},
    {"id": 3, "date": "2026-06-03", "region": "West", "product": "Keyboard", "qty": 3, "amount": 267.00, "status": "pending"},
    {"id": 4, "date": "2026-06-04", "region": "South", "product": "Monitor", "qty": 2, "amount": 599.98, "status": "shipped"},
    {"id": 5, "date": "2026-06-05", "region": "East", "product": "Stand", "qty": 8, "amount": 279.60, "status": "shipped"},
    {"id": 6, "date": "2026-06-06", "region": "West", "product": "Webcam", "qty": 15, "amount": 885.00, "status": "pending"},
    {"id": 7, "date": "2026-06-07", "region": "North", "product": "Mouse", "qty": 20, "amount": 599.80, "status": "shipped"},
    {"id": 8, "date": "2026-06-08", "region": "South", "product": "Hub", "qty": 4, "amount": 198.00, "status": "shipped"},
    {"id": 9, "date": "2026-06-09", "region": "East", "product": "Keyboard", "qty": 7, "amount": 623.00, "status": "shipped"},
    {"id": 10, "date": "2026-06-10", "region": "North", "product": "Monitor", "qty": 1, "amount": 299.99, "status": "pending"},
)


def get_products() -> tuple[dict[str, Any], ...]:
    """Return enough resettable rows to exercise server pagination."""
    return tuple(
        {**row, "sku": f"{row['sku']}-{batch}", "name": f"{row['name']} {batch}"}
        for batch in range(1, 4)
        for row in SAMPLE_PRODUCTS
    )


def get_sales() -> tuple[dict[str, Any], ...]:
    """Return sales rows for dashboard demo."""
    return SAMPLE_SALES


def get_grid_sales() -> tuple[dict[str, Any], ...]:
    """Return 1,000 deterministic rows for AG Grid's infinite datasource."""
    return tuple(
        {
            **SAMPLE_SALES[index % len(SAMPLE_SALES)],
            "id": index + 1,
            "date": f"2026-06-{(index % 28) + 1:02d}",
            "product": f"{SAMPLE_SALES[index % len(SAMPLE_SALES)]['product']} {index + 1}",
            "qty": SAMPLE_SALES[index % len(SAMPLE_SALES)]["qty"] + (index % 7),
            "amount": round(SAMPLE_SALES[index % len(SAMPLE_SALES)]["amount"] + index * 1.25, 2),
        }
        for index in range(1000)
    )


def group_sales_by_region(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group for chart data (computed in loader)."""
    by_region: dict[str, float] = defaultdict(float)
    for r in rows:
        by_region[r["region"]] += r["amount"]
    return [{"region": k, "revenue": round(v, 2)} for k, v in sorted(by_region.items())]
