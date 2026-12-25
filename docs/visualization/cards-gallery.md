# Cards and gallery

## GridViewCards

Cards for non-tabular summaries. The spec carries the resolved card content.

```python
from grid_view_spec.types import GridViewCard, GridViewCards

GridViewCards(
    id="product_cards",
    cards=(
        GridViewCard(
            id="active",
            title="Active products",
            value="4 797",
            subtitle="Updated today",
            icon="📦",
            tone="success",
            href="/products/?status=active",
        ),
    ),
    presentation="grid",  # list | grid | tiles | panel
)
```

Every `GridViewCard` field except `id` is optional. A card with `href` is a link; see [link URLs](../spec/validation.md#link-urls). `tone` is `default`,
`muted`, `primary`, `success`, `warning`, or `danger`. `meta` holds host data and is not rendered.

## GridViewCardGroups

Titled lists of short text items with a counter, side by side:

```python
from grid_view_spec.types.content import GridViewCardGroup, GridViewCardGroups

GridViewCardGroups(
    id="stock_alerts",
    groups=(
        GridViewCardGroup(
            id="low",
            title="Low stock",
            tone="warning",
            items=("Tent 2P", "Sleeping bag"),
            count=2,
        ),
        GridViewCardGroup(id="out", title="Out of stock", tone="danger", empty_message="None"),
    ),
)
```

`count` is shown as given; the renderer does not count `items`. A group without items shows
`empty_message` (default `—`). `tone` is `default`, `muted`, `success`, `warning`, or `danger`.

## GridViewGallery

The spec carries only resolved `url` / `thumb` / `variants`. Storage (disk, S3, CDN) is a
host `page_data` builder — never a field on the spec.

```python
from grid_view_spec.types.media import GridViewGallery, GridViewImageSource

GridViewGallery(
    id="photos",
    images=(
        GridViewImageSource(id="p1", url="https://cdn.example/p1.jpg", alt="Product"),
    ),
    presentation="grid",  # grid | carousel | masonry | filmstrip
    columns=4,
    aspect="4 / 3",
    lightbox=True,
)
```

| Field | Default | Meaning |
|-------|---------|---------|
| `images` | `()` | `GridViewImageSource` items; each needs a `url`, `thumb`, or `variants` (`IMAGE_NO_URL`) |
| `datasource` | `None` | Endpoint that supplies the images of an empty gallery |
| `columns` | `0` | Column count; `0` uses the theme default |
| `aspect` | `""` | CSS aspect ratio of the thumbs |
| `lightbox` | `True` | Open images in the package viewer |

The gallery shows `thumb`, or `url` without one, and `variants` as `srcset`. The viewer opens `url`.

`lightbox=True` uses the **package** viewer in `gridviewspec.min.js`: click a
thumb, overlay with prev/next, Escape, and arrows. There is no extra pip extra or JS library.
`lightbox=False` renders thumbs only. Overlay DOM is created on first open.

Lazy gallery: leave `images` empty and set `datasource.endpoint`. The runtime GETs JSON
(`{"images": [{"url": "…", "alt": "…"}]}` or a list of those objects) and fills the thumbs.

```python
from grid_view_spec.types.media import GridViewGallery
from grid_view_spec.types.table_v2 import GridViewDataSource

GridViewGallery(
    id="photos",
    datasource=GridViewDataSource(endpoint="/api/gallery/"),
)
```

A gallery without images, `datasource`, and `lazy` gets the validation warning `GALLERY_NO_SOURCE`.

Optional host hooks: `gridview:gallery-open` and `gridview:gallery-close` on `document`
(`detail`: `galleryId`, `index`, `images`). Host code opens and closes the viewer with
`GridView.openGallery(images, index)` and `GridView.closeGallery()`. Domain actions (delete, set
primary) stay on the host.

## GridViewImage

One image block:

```python
from grid_view_spec.types.media import GridViewImage, GridViewImageSource

GridViewImage(
    id="cover",
    image=GridViewImageSource(id="c1", url="https://cdn.example/cover.jpg", alt="Cover"),
    fit="contain",  # cover | contain | fill
)
```

The block shows `image.url`. `aspect` is part of the wire shape and is not rendered.

## Images in tables

An AG Grid column with `renderer="image"` or `renderer="thumbnail"` shows the URL in its field as a
small image. See [Built-in renderers](../tables/columns.md#built-in-renderers).
