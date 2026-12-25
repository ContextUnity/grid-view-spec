"""Sample marketing copy and placeholder pictures for the product detail card."""

from __future__ import annotations

from typing import NamedTuple

from django.templatetags.static import static
from django.utils.functional import Promise
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from grid_view_spec.types.json import JsonObject


class CategoryCopy(NamedTuple):
    summary: Promise
    features: tuple[Promise, ...]


_COPY: dict[str, CategoryCopy] = {
    "Tents": CategoryCopy(
        _(
            "Shelters for nights above the tree line and long weekends at the lake. Every model packs small, pitches in minutes, and holds its shape in wind."
        ),
        (_("Taped seams and a bathtub floor"), _("Colour-coded poles"), _("Repair kit included")),
    ),
    "Sleep systems": CategoryCopy(
        _(
            "Bags, pads, and pillows chosen to work together. Pick a comfort rating for the coldest night you expect, then add a pad that matches it."
        ),
        (_("Comfort rating printed on the label"), _("Packs into its own sack"), _("Machine washable lining")),
    ),
    "Packs": CategoryCopy(
        _(
            "Packs that carry the load on the hips, from a morning run to a week on the trail. The harness adjusts without taking the pack off."
        ),
        (_("Ventilated back panel"), _("Fits a 3 L water bladder"), _("Rain cover in the base pocket")),
    ),
    "Climbing": CategoryCopy(
        _(
            "Hardware and harnesses for the gym, the crag, and the alpine. Each piece carries its strength rating and an individual serial number."
        ),
        (_("Certified to EN and UIAA standards"), _("Individually inspected"), _("Inspection card included")),
    ),
    "Lighting": CategoryCopy(
        _(
            "Light for the camp, the tent, and the walk back in the dark. All models charge over USB-C and show the remaining battery."
        ),
        (_("USB-C charging"), _("Red night-vision mode"), _("Splash-proof housing")),
    ),
    "Camp kitchen": CategoryCopy(
        _(
            "Everything between the grocery bag and a hot dinner. Pieces nest inside each other, so the whole kitchen takes the space of one pot."
        ),
        (_("Nests for packing"), _("Food-safe materials"), _("Dishwasher safe at home")),
    ),
}


def detail_copy(category: str) -> JsonObject:
    """Picture, description, and highlights shared by a category and its products."""
    copy = _COPY[category]
    return {
        "image": static(f"demo/img/gallery-{slugify(category)}.svg"),
        "image_alt": category,
        "summary": str(copy.summary),
        "features": [str(feature) for feature in copy.features],
    }
