# Server-side PDF export

**grid-view-spec** provides a PDF export view (`export_pdf`) that:

1. Resolves a registered builder key from `?builder=`
2. Calls the builder → `GridViewExportJob(spec, rows, table_id=…)`
3. Renders report HTML (Jinja2) and converts it to PDF with WeasyPrint

HTML and PDF share the same **`GridViewSpec` + rows** from your page loader.

## Install

```bash
pip install "grid-view-spec[django,pdf]"
pip install "grid-view-spec[fastapi,pdf]"  # FastAPI
```

WeasyPrint 68 is the minimum version.

```python
GRID_VIEW_SPEC_PDF_ENGINE = "weasyprint"  # default and only engine; manage.py check reports another name
```

`GridView(app, guard=…)` of FastAPI and Starlette has the route. In Django, mount it —
[Django integration](../integration/django.md):

```python
path("", include("grid_view_spec.backends.django.urls")),
# GET /grid/export/pdf/?builder=<key>&…
```

## Register a builder

In `AppConfig.ready()`:

```python
from grid_view_spec.export.registry import GridViewExportJob, register_pdf_export

def register_exports():
    def builder(host, ctx):
        page = load_orders_page(ctx.request)  # DjangoExportContext request
        return GridViewExportJob(
            spec=page.spec,
            rows=page.rows,
            table_id="orders_table",
        )

    register_pdf_export("orders", builder)
```

Builder signature: `(GridViewHost, ExportContextLike) → GridViewExportJob`.

| Parameter | Purpose |
|-----------|---------|
| `name` | URL `?builder=` key |
| `builder` | Returns `GridViewExportJob` |
| `template` | Jinja template name (default `spec_report.html`) |
| `filename_fn` | Optional `(host, ctx, payload) → str`; the default is `<builder>_<spec.id>.pdf` |
| `url_fetcher` | Optional source for images, fonts, and stylesheets — see [Images and stylesheets](#images-and-stylesheets) |

`GridViewExportJob` fields:

| Field | Purpose |
|-------|---------|
| `spec` | Page spec |
| `rows` | The [rows](page-pattern.md#rows-of-an-export): a list, a `QuerySource`, or a `RowPage` |
| `table_id` | The table to print; it must use `backend="simple"` — see [AG Grid export](page-pattern.md#ag-grid-export) |
| `chart_images` | Base64-encoded PNG strings |
| `extra_meta_lines` | Extra lines for the report header |
| `extra` | Extra context for a custom PDF template |
| `prebuilt_xlsx` | [XLSX only](xlsx.md#pre-built-workbook-advanced) |

## Custom templates

Package templates live under `grid_view_spec/templates/export/`. Add your own directory at
startup, then name the template when you register the builder:

```python
from pathlib import Path

from grid_view_spec.export import register_export_template_dir, register_pdf_export

register_export_template_dir(Path(__file__).parent / "export_templates")
register_pdf_export("orders", builder, template="orders_report.html")
```

## Images and stylesheets

The PDF loads only `data:` addresses. A local file or an address on a server is left out, because data
in a row could name a private one. To load your own files, pass a WeasyPrint `url_fetcher`; it serves
only the builder that you register it with:

```python
from weasyprint.urls import URLFetcherResponse

def fetch_asset(url):
    if url != "app:logo":
        raise ValueError(f"unknown asset {url!r}")
    return URLFetcherResponse(url, LOGO_PNG, {"Content-Type": "image/png"})

register_pdf_export("orders", builder, template="orders_report.html", url_fetcher=fetch_asset)
```

Accept only the addresses that you know. `data:` addresses do not reach the function.

## HTTP handler

Implemented in `grid_view_spec.backends.django.views.export_pdf`:

- Answers `429` after 5 exports in 60 seconds; see [Export limit](#export-limit)
- Answers `404` for an unknown builder
- Answers `400` when `table_id` names no simple table, or when every column of the table is hidden or
  not exportable, or when a queryset has more rows than the
  [limit](page-pattern.md#rows-of-an-export). Without a `table_id`, a page that has no simple table prints only its charts;
  with rows and no chart image it answers `400`. Chart images need the `static-charts` extra
- Uses the `title` query parameter as the report title
- Returns the PDF with an `inline` disposition through
  `grid_view_spec.backends.django.pdf_response.pdf_response_from_html`

`GRID_VIEW_SPEC_GUARD` decides who can use the route; see [Access](../integration/django.md#access).

## Export limit

The Django export views allow 5 exports in 60 seconds for each visitor, format, and builder. A refused
request and an unknown builder do not count. The visitor is the signed-in user, else the session if the
server has it, else the client address (`REMOTE_ADDR`).

Behind a proxy, `REMOTE_ADDR` can be the proxy, so all visitors without a session share one limit. The
package trusts no forwarded header. Name your own function:

```python
# settings.py
GRID_VIEW_SPEC_EXPORT_LIMIT_KEY = "myapp.access.visitor"

# myapp/access.py
def visitor(request):
    return request.headers["X-Real-IP"]  # only if your proxy always sets it
```

The function replaces the whole choice above, returns a string, and is synchronous. If it fails, the
export fails too.

The counter is in Django's default cache, which decides how exact it is:

| Cache | Limit |
|-------|-------|
| Memcached, Redis | At most 5 in 60 seconds |
| Local memory | At most 5 for each server process |
| Database | Parallel requests can take an expired slot more than once |
| File | Not exact |
| Dummy | No limit |

## Charts in PDF

With matplotlib installed, the pipeline draws the page's `GridViewCharts` as static images
from the exported rows:

```bash
pip install "grid-view-spec[django,pdf,static-charts]"
```

To supply your own images, pass base64-encoded PNG data, not file paths:

```python
import base64

png = base64.b64encode(chart_png_bytes).decode("ascii")

return GridViewExportJob(
    spec=page.spec,
    rows=page.rows,
    table_id="records",
    chart_images=(png,),
)
```

## Related

- [Page pattern](page-pattern.md)
- [XLSX export](xlsx.md)
- [Host contract](../integration/host-contract.md)
