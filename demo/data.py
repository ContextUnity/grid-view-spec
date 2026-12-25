"""One coherent, deterministic sample dataset for every showcase.

The demo models a fictional outdoor-gear wholesaler. Every page reads the same
products, customers, and orders, so numbers agree across tables, KPIs, and charts.
Rows are generated once from a fixed seed; a real host queries its ORM or
services inside the loader instead.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from functools import lru_cache
from typing import Any, TypedDict

REGIONS: tuple[str, ...] = ("North America", "Europe", "Asia-Pacific", "Latin America")
CHANNELS: tuple[str, ...] = ("Wholesale", "Online", "Retail")
ORDER_STATUSES: tuple[str, ...] = ("pending", "processing", "shipped", "delivered", "returned")
CATEGORIES: tuple[str, ...] = ("Tents", "Sleep systems", "Packs", "Climbing", "Lighting", "Camp kitchen")
PERIOD_START = date(2026, 1, 5)
PERIOD_END = date(2026, 12, 20)
ORDER_COUNT = 2400


class Product(TypedDict):
    sku: str
    name: str
    category: str
    price: float
    stock: int
    reorder_level: int
    rating: float
    updated: str
    availability: str


class Customer(TypedDict):
    id: str
    name: str
    region: str
    country: str
    channel: str


class Order(TypedDict):
    id: int
    number: str
    date: str
    customer: str
    region: str
    country: str
    channel: str
    sku: str
    product: str
    category: str
    qty: int
    unit_price: float
    amount: float
    status: str
    rep: str


_PRODUCT_SEED: tuple[tuple[str, str, str, float], ...] = (
    ("TNT-101", "Ridgeline 2P Tent", "Tents", 389.0),
    ("TNT-102", "Ridgeline 3P Tent", "Tents", 469.0),
    ("TNT-110", "Basecamp 4P Dome", "Tents", 599.0),
    ("TNT-121", "Featherlite 1P Bivy", "Tents", 279.0),
    ("TNT-130", "Summit 2P Four-Season", "Tents", 749.0),
    ("TNT-140", "Trail Tarp 3x3", "Tents", 119.0),
    ("SLP-201", "Northwind -9°C Down Bag", "Sleep systems", 329.0),
    ("SLP-202", "Northwind 0°C Down Bag", "Sleep systems", 259.0),
    ("SLP-210", "Meadow +5°C Synthetic Bag", "Sleep systems", 129.0),
    ("SLP-220", "AirCore Insulated Pad", "Sleep systems", 159.0),
    ("SLP-221", "FoamLite Closed-Cell Pad", "Sleep systems", 49.0),
    ("SLP-230", "Packable Camp Pillow", "Sleep systems", 34.0),
    ("PCK-301", "Traverse 65L Pack", "Packs", 289.0),
    ("PCK-302", "Traverse 45L Pack", "Packs", 239.0),
    ("PCK-310", "Dayhike 24L Pack", "Packs", 119.0),
    ("PCK-320", "Alpine 35L Climbing Pack", "Packs", 199.0),
    ("PCK-330", "Dry Bag Set (3)", "Packs", 45.0),
    ("PCK-340", "Trail Running Vest 8L", "Packs", 139.0),
    ("CLB-401", "Granite Sport Harness", "Climbing", 89.0),
    ("CLB-402", "Granite Alpine Harness", "Climbing", 109.0),
    ("CLB-410", "Locking Carabiner (HMS)", "Climbing", 16.0),
    ("CLB-411", "Wiregate Quickdraw 12cm", "Climbing", 22.0),
    ("CLB-420", "Dynamic Rope 9.5mm 60m", "Climbing", 219.0),
    ("CLB-430", "Assisted-Braking Belay Device", "Climbing", 99.0),
    ("CLB-440", "Lightweight Climbing Helmet", "Climbing", 79.0),
    ("LGT-501", "Beacon 450 Headlamp", "Lighting", 49.0),
    ("LGT-502", "Beacon 900 Rechargeable Headlamp", "Lighting", 89.0),
    ("LGT-510", "Camp Lantern 600", "Lighting", 59.0),
    ("LGT-520", "Clip Light Mini", "Lighting", 19.0),
    ("LGT-530", "Solar Power Bank 10K", "Lighting", 69.0),
    ("KTC-601", "Canister Stove Ultralight", "Camp kitchen", 64.0),
    ("KTC-602", "Two-Burner Camp Stove", "Camp kitchen", 149.0),
    ("KTC-610", "Titanium Pot 900ml", "Camp kitchen", 58.0),
    ("KTC-620", "Insulated Bottle 1L", "Camp kitchen", 38.0),
    ("KTC-630", "Water Filter Squeeze", "Camp kitchen", 44.0),
    ("KTC-640", "Folding Cutlery Set", "Camp kitchen", 15.0),
)

_CUSTOMER_SEED: tuple[tuple[str, str, str, str], ...] = (
    ("Cascade Supply Co.", "North America", "United States", "Wholesale"),
    ("Timberline Outfitters", "North America", "United States", "Retail"),
    ("Granite Peak Sports", "North America", "Canada", "Retail"),
    ("Blue Heron Trading", "North America", "United States", "Online"),
    ("Yukon Trail Goods", "North America", "Canada", "Wholesale"),
    ("Sierra Basecamp", "North America", "United States", "Online"),
    ("Alpenhof Bergsport", "Europe", "Germany", "Retail"),
    ("Fjordline Friluft", "Europe", "Norway", "Wholesale"),
    ("Karpaty Outdoor", "Europe", "Ukraine", "Retail"),
    ("Dolomiti Montagna", "Europe", "Italy", "Retail"),
    ("Highland Gear Exchange", "Europe", "United Kingdom", "Online"),
    ("Pyrenees Aventure", "Europe", "France", "Wholesale"),
    ("Tatra Wspinaczka", "Europe", "Poland", "Online"),
    ("Southern Cross Outdoors", "Asia-Pacific", "Australia", "Wholesale"),
    ("Kiwi Tramping Co.", "Asia-Pacific", "New Zealand", "Retail"),
    ("Hokkaido Yama Shop", "Asia-Pacific", "Japan", "Retail"),
    ("Annapurna Expedition Supply", "Asia-Pacific", "Nepal", "Wholesale"),
    ("Seoul Summit Store", "Asia-Pacific", "South Korea", "Online"),
    ("Patagonia Sur Equipos", "Latin America", "Argentina", "Wholesale"),
    ("Andes Trek Outfitters", "Latin America", "Peru", "Retail"),
    ("Sierra Madre Deportes", "Latin America", "Mexico", "Online"),
    ("Atacama Aventura", "Latin America", "Chile", "Retail"),
)

_REPS: dict[str, tuple[str, ...]] = {
    "North America": ("Maya Thompson", "Daniel Ortiz"),
    "Europe": ("Olena Kovalenko", "Jonas Lindqvist"),
    "Asia-Pacific": ("Aiko Tanaka", "Liam Walker"),
    "Latin America": ("Camila Reyes",),
}

# Region weights make the charts non-uniform; category seasonality gives the
# monthly trend a believable shape (camping peaks in summer, lighting in autumn).
_REGION_WEIGHTS = {"North America": 40, "Europe": 32, "Asia-Pacific": 18, "Latin America": 10}
_SEASON = {
    "Tents": (0.5, 0.6, 0.9, 1.3, 1.7, 2.0, 2.0, 1.6, 1.1, 0.7, 0.5, 0.5),
    "Sleep systems": (0.8, 0.8, 0.9, 1.1, 1.4, 1.6, 1.5, 1.3, 1.1, 1.0, 0.9, 1.0),
    "Packs": (0.7, 0.8, 1.0, 1.3, 1.5, 1.5, 1.4, 1.3, 1.1, 0.9, 0.8, 1.0),
    "Climbing": (0.8, 0.9, 1.1, 1.3, 1.4, 1.3, 1.2, 1.2, 1.3, 1.1, 0.8, 0.7),
    "Lighting": (1.1, 0.9, 0.8, 0.8, 0.8, 0.8, 0.9, 1.0, 1.3, 1.6, 1.7, 1.8),
    "Camp kitchen": (0.7, 0.7, 0.9, 1.2, 1.5, 1.7, 1.7, 1.5, 1.1, 0.8, 0.7, 0.9),
}


def _availability(stock: int, reorder_level: int) -> str:
    if stock == 0:
        return "out_of_stock"
    return "low_stock" if stock <= reorder_level else "in_stock"


@lru_cache(maxsize=1)
def get_products() -> tuple[Product, ...]:
    """Return the product catalogue shared by tables, trees, and the dashboard."""
    rng = random.Random(7)
    products: list[Product] = []
    for sku, name, category, price in _PRODUCT_SEED:
        reorder_level = rng.choice((10, 15, 20, 25))
        stock = rng.choice((0, 4, 8, 12, 18, 26, 34, 48, 60, 85, 120, 160))
        products.append(
            {
                "sku": sku,
                "name": name,
                "category": category,
                "price": price,
                "stock": stock,
                "reorder_level": reorder_level,
                "rating": round(rng.uniform(3.6, 4.9), 1),
                "updated": (PERIOD_END - timedelta(days=rng.randrange(0, 45))).isoformat(),
                "availability": _availability(stock, reorder_level),
            }
        )
    return tuple(products)


@lru_cache(maxsize=1)
def get_customers() -> tuple[Customer, ...]:
    return tuple(
        {"id": f"C-{index:03d}", "name": name, "region": region, "country": country, "channel": channel}
        for index, (name, region, country, channel) in enumerate(_CUSTOMER_SEED, start=1)
    )


def _status_for(order_date: date, rng: random.Random) -> str:
    age = (PERIOD_END - order_date).days
    if age <= 3:
        return "pending"
    if age <= 8:
        return rng.choice(("pending", "processing", "processing", "shipped"))
    if age <= 18:
        return rng.choice(("processing", "shipped", "shipped", "delivered"))
    return "returned" if rng.random() < 0.04 else "delivered"


@lru_cache(maxsize=1)
def get_orders() -> tuple[Order, ...]:
    """Return every order of the sample year, oldest first."""
    rng = random.Random(42)
    products = get_products()
    by_region: dict[str, list[Customer]] = defaultdict(list)
    for customer in get_customers():
        by_region[customer["region"]].append(customer)
    regions = tuple(_REGION_WEIGHTS)
    region_weights = tuple(_REGION_WEIGHTS.values())
    span = (PERIOD_END - PERIOD_START).days

    drafts: list[tuple[date, Customer, Product, int]] = []
    while len(drafts) < ORDER_COUNT:
        order_date = PERIOD_START + timedelta(days=rng.randrange(span + 1))
        product = rng.choice(products)
        # Rejection sampling against the category's monthly seasonality (max 2.0).
        if rng.random() * 2.0 > _SEASON[product["category"]][order_date.month - 1]:
            continue
        customer = rng.choice(by_region[rng.choices(regions, region_weights)[0]])
        bulk = 4 if customer["channel"] == "Wholesale" else 1
        ceiling = max(2, int(900 / product["price"]))
        drafts.append((order_date, customer, product, bulk * rng.randint(1, min(ceiling, 12))))
    drafts.sort(key=lambda draft: draft[0])

    orders: list[Order] = []
    for index, (order_date, customer, product, qty) in enumerate(drafts, start=1):
        orders.append(
            {
                "id": index,
                "number": f"SO-{10000 + index}",
                "date": order_date.isoformat(),
                "customer": customer["name"],
                "region": customer["region"],
                "country": customer["country"],
                "channel": customer["channel"],
                "sku": product["sku"],
                "product": product["name"],
                "category": product["category"],
                "qty": qty,
                "unit_price": product["price"],
                "amount": round(qty * product["price"], 2),
                "status": _status_for(order_date, rng),
                "rep": rng.choice(_REPS[customer["region"]]),
            }
        )
    return tuple(orders)


def get_recent_orders(limit: int = 60) -> tuple[Order, ...]:
    """Return the newest orders first; small enough for a server-rendered table."""
    return tuple(reversed(get_orders()[-limit:]))


def get_sales() -> tuple[Order, ...]:
    """Newest 60 orders, used by the compact client-side examples."""
    return get_recent_orders(60)


def get_grid_sales() -> tuple[Order, ...]:
    """Every order, for the AG Grid infinite datasource."""
    return get_orders()


def sum_by(rows: Sequence[Mapping[str, Any]], key: str, *, value: str = "amount") -> list[dict[str, Any]]:
    """Group rows by ``key`` and total ``value``; largest group first."""
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        group = str(row[key])
        totals[group] += float(row[value])
        counts[group] += 1
    return [
        {key: group, "revenue": round(total, 2), "orders": counts[group]}
        for group, total in sorted(totals.items(), key=lambda item: -item[1])
    ]


def group_sales_by_region(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Revenue and order count per region, for charts."""
    return sum_by(rows, "region")


def revenue_by_month(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Revenue, order count, and units per calendar month, in date order."""
    months: dict[str, dict[str, float]] = {}
    for row in rows:
        bucket = months.setdefault(str(row["date"])[:7], {"revenue": 0.0, "orders": 0, "units": 0})
        bucket["revenue"] += float(row["amount"])
        bucket["orders"] += 1
        bucket["units"] += int(row["qty"])
    return [
        {
            "month": date.fromisoformat(f"{month}-01").strftime("%b %Y"),
            "revenue": round(values["revenue"], 2),
            "orders": int(values["orders"]),
            "units": int(values["units"]),
        }
        for month, values in sorted(months.items())
    ]
