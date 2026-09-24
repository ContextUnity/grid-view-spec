"""Typed sample collection products for the GridViewSpec demo showcase."""

from __future__ import annotations

from typing import TypedDict


class DemoCollectionProduct(TypedDict):
    id: str
    upc: str
    title: str
    image_url: str
    collection_id: str
    collection_name: str


SAMPLE_COLLECTION_PRODUCTS: tuple[DemoCollectionProduct, ...] = (
    {
        "id": "p-1",
        "upc": "Z002AB01",
        "title": "Настільний стенд та підлоговий стенд для ліхтарів Petzl",
        "image_url": "https://traverse.com.ua/content/images/45/17465905211858_+32e2763f4f.jpeg",
        "collection_id": "headlamps",
        "collection_name": "Headlamps Series",
    },
    {
        "id": "p-2",
        "upc": "E060AA00",
        "title": "Налобний ліхтар Petzl Tikkina 300 lm Classic",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "headlamps",
        "collection_name": "Headlamps Series",
    },
    {
        "id": "p-3",
        "upc": "E093HA00",
        "title": "Налобний ліхтар Petzl Actik Core 600 lm Rechargeable",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "none",
        "collection_name": "Without collection",
    },
    {
        "id": "p-4",
        "upc": "C022AA00",
        "title": "Страхувальна система Petzl Corax Dark Grey",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "harnesses",
        "collection_name": "Harnesses & Belts",
    },
    {
        "id": "p-5",
        "upc": "M34A-TL",
        "title": "Карабін Petzl Am'D Triact-Lock Aluminium",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "climb",
        "collection_name": "Climbing & Mountaineering",
    },
    {
        "id": "p-6",
        "upc": "B01BN",
        "title": "Затискач грудний Petzl Croll S Rope Clamp",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "climb",
        "collection_name": "Climbing & Mountaineering",
    },
    {
        "id": "p-7",
        "upc": "A073AA00",
        "title": "Шолом скелелазний Petzl Sirocco Ultralight",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "none",
        "collection_name": "Without collection",
    },
    {
        "id": "p-8",
        "upc": "D014BA00",
        "title": "Спусковий пристрій Petzl Grigri Grey",
        "image_url": "https://traverse.com.ua/content/images/18/likhtar-nalobnyi-petzl-tikkina-e060aa00-68222236700046_+7eb5fb53f3.png",
        "collection_id": "climb",
        "collection_name": "Climbing & Mountaineering",
    },
)


def get_demo_collection_products() -> list[DemoCollectionProduct]:
    """Return strictly-typed collection product rows for the showcase."""
    rows: list[DemoCollectionProduct] = []
    for idx in range(120):
        base = SAMPLE_COLLECTION_PRODUCTS[idx % len(SAMPLE_COLLECTION_PRODUCTS)]
        rows.append(
            {
                "id": f"p-{idx + 1}",
                "upc": f"{base['upc']}-{idx + 1:03d}",
                "title": f"{base['title']} #{idx + 1}",
                "image_url": base["image_url"],
                "collection_id": base["collection_id"],
                "collection_name": base["collection_name"],
            }
        )
    return rows
