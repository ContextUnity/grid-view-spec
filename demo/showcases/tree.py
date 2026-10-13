"""Product tree navigation and host-owned detail records from shared sample data."""

from __future__ import annotations

import json
from typing import TypedDict

from django.core.signing import BadSignature
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.nav import GridViewNav, GridViewNavItem, GridViewNavLevel

from demo.data import get_products

_STATE_COOKIE = "demo_product_tree"
_STATE_SALT = "demo.product-tree"


class TreeState(TypedDict):
    categories: list[str]
    products: dict[str, list[str]]


def _default_state() -> TreeState:
    products: dict[str, list[str]] = {}
    for product in get_products():
        products.setdefault(str(product["category"]), []).append(str(product["sku"]))
    return {"categories": sorted(products), "products": products}


def _tree_state(request: HttpRequest | None) -> TreeState:
    default = _default_state()
    if request is None:
        return default
    try:
        raw = request.get_signed_cookie(_STATE_COOKIE, salt=_STATE_SALT)
        state = json.loads(raw)
    except (BadSignature, KeyError, ValueError, TypeError):
        return default
    if not isinstance(state, dict):
        return default
    categories, products = state.get("categories"), state.get("products")
    if not isinstance(categories, list) or not isinstance(products, dict):
        return default
    if any(not isinstance(category, str) for category in categories):
        return default
    if len(categories) != len(default["categories"]) or set(categories) != set(default["categories"]):
        return default
    if set(products) != set(default["products"]):
        return default
    if any(not isinstance(items, list) or any(not isinstance(sku, str) for sku in items) for items in products.values()):
        return default
    all_ids = [sku for items in products.values() for sku in items]
    expected_ids = [sku for items in default["products"].values() for sku in items]
    if len(all_ids) != len(expected_ids) or set(all_ids) != set(expected_ids):
        return default
    return {"categories": categories, "products": products}


def save_product_tree_state(response: HttpResponse, request: HttpRequest, state: TreeState) -> None:
    response.set_signed_cookie(
        _STATE_COOKIE,
        json.dumps(state, separators=(",", ":")),
        salt=_STATE_SALT,
        httponly=True,
        secure=request.is_secure(),
        samesite="Lax",
    )


def move_product_tree_item(request: HttpRequest, source_id: str, target_id: str, position: str) -> TreeState:
    state = _tree_state(request)
    if source_id == target_id:
        raise ValueError("Cannot move an item onto itself")
    categories = state["categories"]
    groups = state["products"]
    if source_id.startswith("category:"):
        if position != "after":
            raise ValueError("Categories can only be reordered")
        source_category = source_id.partition(":")[2]
        target_category = target_id.partition(":")[2] if target_id.startswith("category:") else None
        if source_category not in categories or target_category not in categories:
            raise ValueError("Category moves require another category")
        categories.remove(source_category)
        categories.insert(categories.index(target_category) + 1, source_category)
        return state
    source_category = next((category for category, items in groups.items() if source_id in items), None)
    if source_category is None:
        raise ValueError("Unknown product")
    if target_id.startswith("category:"):
        if position != "inside":
            raise ValueError("Products must be dropped inside a category")
        target_category = target_id.partition(":")[2]
        if target_category not in groups:
            raise ValueError("Unknown category")
        target_index = len(groups[target_category])
    else:
        if position != "after":
            raise ValueError("Products can only be placed after another product")
        target_category = next((category for category, items in groups.items() if target_id in items), None)
        if target_category is None:
            raise ValueError("Unknown target product")
        target_index = groups[target_category].index(target_id) + 1
    groups[source_category].remove(source_id)
    if source_category == target_category and target_index > len(groups[target_category]):
        target_index = len(groups[target_category])
    elif source_category == target_category and not target_id.startswith("category:"):
        target_index = groups[target_category].index(target_id) + 1
    groups[target_category].insert(target_index, source_id)
    return state


def load_product_tree(request: HttpRequest | None = None, *, interactive: bool = True) -> tuple[GridViewNavItem, ...]:
    state = _tree_state(request)
    records = {str(product["sku"]): product for product in get_products()}
    return tuple(
        GridViewNavItem(
            id=f"category:{category}",
            label=category,
            icon="▦",
            type="category",
            count=len(state["products"][category]),
            children=tuple(
                GridViewNavItem(
                    id=item_id,
                    label=str(records[item_id]["name"]),
                    icon="•",
                    type="product",
                    parent_id=f"category:{category}",
                    extra={
                        "hx_get": reverse("demo_product_tree_details", kwargs={"item_id": item_id}),
                        "hx_target": "#product-tree-details",
                    } if interactive else {},
                )
                for item_id in state["products"][category]
            ),
            extra={
                "hx_get": reverse("demo_product_tree_details", kwargs={"item_id": f"category:{category}"}),
                "hx_target": "#product-tree-details",
            } if interactive else {},
        )
        for category in state["categories"]
    )


def get_product_tree_detail(item_id: str, request: HttpRequest | None = None) -> JsonObject | None:
    state = _tree_state(request)
    if item_id.startswith("category:"):
        category = item_id.partition(":")[2]
        if category in state["products"]:
            return {"name": category, "kind": _("Category"), "count": len(state["products"][category])}
        return None
    for product in get_products():
        if product["sku"] == item_id:
            category = next(name for name, items in state["products"].items() if item_id in items)
            return {
                "name": str(product["name"]),
                "kind": _("Product"),
                "sku": item_id,
                "category": category,
                "stock": int(product["stock"]),
                "price": float(product["price"]),
                "updated": str(product["updated"]),
            }
    return None


def build_product_tree_nav(block_id: str, *, interactive: bool = True, request: HttpRequest | None = None) -> GridViewNav:
    return GridViewNav(
        id=block_id,
        presentation="tree",
        items=load_product_tree(request, interactive=interactive),
        levels=(
            GridViewNavLevel(level=0, type="category", draggable=True, droppable=True,
                             accept_drop_types=("category", "product")),
            GridViewNavLevel(level=1, type="product", can_have_children=False, draggable=True, droppable=True,
                             accept_drop_types=("product",)),
        ),
        search_placeholder=_("Search products"),
        extra={"allow_drag": True, "drop_action": "demo.product_tree.move"} if interactive else {},
    )


def build_product_tree_spec(request: HttpRequest | None = None) -> GridViewSpec:
    tree = build_product_tree_nav("product_tree", request=request)
    details = GridViewTemplate(
        id="product_tree_details",
        mode="file",
        template="demo/_product_tree_details.html",
        context={"empty": True},
    )
    spec = GridViewSpec(
        id="product_tree_showcase",
        blocks=(tree, details),
        layout=GridViewLayout(root=GridViewArea(
            id="root", type="split", areas=(
                GridViewArea(id="product_tree_nav_area", blocks=(tree.id,)),
                GridViewArea(id="product_tree_details_area", blocks=(details.id,)),
            ),
        )),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec
