"""Tree navigation: products grouped by category, with drag and drop saved by the host.

The spec declares the tree and which node types accept which drops. The host
owns the arrangement (a signed cookie per visitor), validates every move, and
renders the detail panel.
"""

from __future__ import annotations

import inspect
import json
from typing import TypedDict

from django.core.signing import BadSignature
from django.http import HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import ngettext
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.nav import GridViewNav, GridViewNavItem, GridViewNavLevel

from demo.data import get_orders, get_products, sum_by
from demo.nav import DOCS_URL
from demo.showcases.product_catalog import product_detail
from demo.showcases.product_copy import detail_copy
from demo.showcases.shared import USD_WHOLE

_STATE_COOKIE = "demo_product_tree"
# Host rule that the browser cannot know: a category holds a limited number of products.
MAX_PRODUCTS_PER_CATEGORY = 8
_STATE_SALT = "demo.product-tree"


class TreeState(TypedDict):
    categories: list[str]
    products: dict[str, list[str]]


def _default_state() -> TreeState:
    products: dict[str, list[str]] = {}
    for product in get_products():
        products.setdefault(str(product["category"]), []).append(str(product["sku"]))
    return {"categories": list(products), "products": products}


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
    if any(
        not isinstance(items, list) or any(not isinstance(sku, str) for sku in items) for items in products.values()
    ):
        return default
    all_ids = [sku for items in products.values() for sku in items]
    expected_ids = [sku for items in default["products"].values() for sku in items]
    if len(all_ids) != len(expected_ids) or set(all_ids) != set(expected_ids):
        return default
    return {"categories": categories, "products": products}


def reset_product_tree_state(response: HttpResponse) -> None:
    response.delete_cookie(_STATE_COOKIE)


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
        raise ValueError(_("Cannot move an item onto itself"))
    categories = state["categories"]
    groups = state["products"]
    if source_id.startswith("category:"):
        if position != "after":
            raise ValueError(_("Categories can only be reordered"))
        source_category = source_id.partition(":")[2]
        target_category = target_id.partition(":")[2] if target_id.startswith("category:") else None
        if source_category not in categories or target_category not in categories:
            raise ValueError(_("Category moves require another category"))
        categories.remove(source_category)
        categories.insert(categories.index(target_category) + 1, source_category)
        return state
    source_category = next((category for category, items in groups.items() if source_id in items), None)
    if source_category is None:
        raise ValueError("Unknown product")
    if target_id.startswith("category:"):
        if position != "inside":
            raise ValueError(_("Products must be dropped inside a category"))
        target_category = target_id.partition(":")[2]
        if target_category not in groups:
            raise ValueError("Unknown category")
        target_index = len(groups[target_category])
    else:
        if position != "after":
            raise ValueError(_("Products can only be placed after another product"))
        target_category = next((category for category, items in groups.items() if target_id in items), None)
        if target_category is None:
            raise ValueError("Unknown target product")
        target_index = groups[target_category].index(target_id) + 1
    if target_category != source_category and len(groups[target_category]) >= MAX_PRODUCTS_PER_CATEGORY:
        raise ValueError(
            _("%(category)s already holds %(limit)d products")
            % {"category": target_category, "limit": MAX_PRODUCTS_PER_CATEGORY}
        )
    groups[source_category].remove(source_id)
    if source_category == target_category and target_index > len(groups[target_category]):
        target_index = len(groups[target_category])
    elif source_category == target_category and not target_id.startswith("category:"):
        target_index = groups[target_category].index(target_id) + 1
    groups[target_category].insert(target_index, source_id)
    return state


def load_product_tree(request: HttpRequest | None = None) -> tuple[GridViewNavItem, ...]:
    state = _tree_state(request)
    records = {str(product["sku"]): product for product in get_products()}
    return tuple(
        GridViewNavItem(
            id=f"category:{category}",
            label=category,
            type="category",
            active=index == 0,
            count=len(state["products"][category]),
            children=tuple(
                GridViewNavItem(
                    id=item_id,
                    label=str(records[item_id]["name"]),
                    type="product",
                    parent_id=f"category:{category}",
                    extra={
                        "hx_get": reverse("demo_product_tree_details", kwargs={"item_id": item_id}),
                        "hx_target": "#product-tree-details",
                    },
                )
                for item_id in state["products"][category]
            ),
            extra={
                "hx_get": reverse("demo_product_tree_details", kwargs={"item_id": f"category:{category}"}),
                "hx_target": "#product-tree-details",
            },
        )
        for index, category in enumerate(state["categories"])
    )


def get_product_tree_detail(item_id: str, request: HttpRequest | None = None) -> JsonObject | None:
    """Detail record for a category or product, following the visitor's tree."""
    state = _tree_state(request)
    if not item_id.startswith("category:"):
        category = next((name for name, items in state["products"].items() if item_id in items), "")
        return product_detail(item_id, category=category) if category else None
    category = item_id.partition(":")[2]
    if category not in state["products"]:
        return None
    records = {str(product["sku"]): product for product in get_products()}
    members = [records[sku] for sku in state["products"][category]]
    sales = [row for row in sum_by(get_orders(), "sku") if row["sku"] in state["products"][category]]
    prices = [float(product["price"]) for product in members]
    return {
        "kind": _("Category"),
        "title": category,
        "subtitle": ngettext("%(count)d product", "%(count)d products", len(members)) % {"count": len(members)},
        "facts": [
            {"label": _("Units in stock"), "value": f"{sum(int(product['stock']) for product in members):,}"},
            {
                "label": _("Price range"),
                "value": f"{USD_WHOLE.format(min(prices))} – {USD_WHOLE.format(max(prices))}" if prices else "—",
            },
            {"label": _("Orders this year"), "value": f"{sum(int(row['orders']) for row in sales):,}"},
            {"label": _("Revenue"), "value": USD_WHOLE.format(sum(float(row["revenue"]) for row in sales))},
        ],
        "members": [str(product["name"]) for product in members],
        **detail_copy(category),
    }


def default_product_tree_detail(request: HttpRequest | None = None) -> JsonObject | None:
    """The first category, so the panel is useful before anything is clicked."""
    state = _tree_state(request)
    return get_product_tree_detail(f"category:{state['categories'][0]}", request)


def build_product_tree_nav(block_id: str, *, draggable: bool = True, request: HttpRequest | None = None) -> GridViewNav:
    return GridViewNav(
        id=block_id,
        presentation="tree",
        items=load_product_tree(request),
        levels=(
            GridViewNavLevel(
                level=0, type="category", draggable=True, droppable=True, accept_drop_types=("category", "product")
            ),
            GridViewNavLevel(
                level=1,
                type="product",
                can_have_children=False,
                draggable=True,
                droppable=True,
                accept_drop_types=("product",),
            ),
        ),
        search_placeholder=_("Search products"),
        extra={"allow_drag": True, "drop_action": "demo.product_tree.move"} if draggable else {},
    )


def build_product_tree_spec(
    request: HttpRequest | None = None, *, spec_id: str = "product_tree_showcase", draggable: bool = True
) -> GridViewSpec:
    tree = build_product_tree_nav("product_tree", draggable=draggable, request=request)
    details = GridViewTemplate(
        id="product_tree_details",
        mode="file",
        template="demo/_product_tree_details.html",
        context={"detail": default_product_tree_detail(request)},
    )
    spec = GridViewSpec(
        id=spec_id,
        blocks=(tree, details),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                type="split",
                areas=(
                    GridViewArea(id="product_tree_nav_area", blocks=(tree.id,)),
                    GridViewArea(id="product_tree_details_area", blocks=(details.id,)),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def product_tree_page_copy() -> dict[str, object]:
    """Texts for the page around the tree."""
    return {
        "badge": _("Navigation tree with drag and drop"),
        "page_title": _("Tree navigation"),
        "page_subtitle": _(
            "36 products grouped by category. Selecting a node loads its details; dragging a node asks "
            "the host to save the move."
        ),
        "docs_url": DOCS_URL + "blocks/header-nav/",
        "highlights": [
            {
                "title": _("Select and search"),
                "desc": _(
                    "Click a category or product to load its details. Type lamp in the search box to filter the tree."
                ),
            },
            {
                "title": _("Drag to rearrange"),
                "desc": _(
                    "Drop a product on a category or after another product, or drag a category to reorder. Reload: the order is kept."
                ),
            },
            {
                "title": _("Let the host say no"),
                "desc": _(
                    "A category holds at most 8 products. Climbing has 7: drop two more into it and the second move is rejected."
                ),
            },
        ],
        "host_boundary": _(
            "Stores the arrangement in a signed cookie, validates each move at /product-tree/move/ "
            "(answering 400 with a reason), and renders the detail fragment for the selected node."
        ),
        "spec_boundary": _(
            "Renders the tree with search, expand and collapse, and selection; allows only the drops each "
            "level accepts; calls the registered drop handler and moves the node when it returns true."
        ),
        "contract": inspect.getsource(build_product_tree_nav) + "\n\n" + inspect.getsource(move_product_tree_item),
    }
