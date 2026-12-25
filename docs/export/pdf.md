# Server-side PDF export

**grid-view-spec** provides a PDF export view (`export_pdf`) that:

1. Resolves a registered builder key from `?builder=`
2. Calls the builder → `GridViewExportJob(spec, rows, table_id=…)`
3. Renders report HTML (Jinja2) and converts it to PDF with WeasyPrint

HTML and PDF share the same **`GridViewSpec` + rows** from your page loader.

## Install

```bash
pip install "grid-view-spec[django,pdf]"
```

```python
GRID_VIEW_PDF_BACKEND = "weasyprint"  # default
```

Mount routes — [Django integration](../integration/django.md):

```python
path("", include("grid_view_spec.backends.django.urls")),
# GET /grid/export/pdf/?builder=<key>&…
```

```python
GRID_VIEW_SPEC_EXPORT_PDF_URL = "api_export_pdf"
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

`GridViewExportJob` fields:

| Field | Purpose |
|-------|---------|
| `spec`, `rows` | Page spec and row data (`rows` is a tuple) |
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

## HTTP handler

Implemented in `grid_view_spec.backends.django.views.export_pdf`:

- Allows 5 requests per 60 seconds for each user and path, then answers `429`
- Answers `404` for an unknown builder
- Returns the PDF with an `inline` disposition through
  `grid_view_spec.backends.django.pdf_response.pdf_response_from_html`

The view does not check authentication. Protect the route in the host.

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
