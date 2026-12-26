# Server-side XLSX export

Mirrors PDF: one HTTP endpoint, registered builders, same page loader as HTML.

## Install

```bash
pip install "grid-view-spec[django,xlsx]"
pip install "grid-view-spec[fastapi,xlsx]"  # FastAPI
# xlsxwriter and openpyxl:
pip install "grid-view-spec[django,xlsx-all]"
```

```python
path("", include("grid_view_spec.backends.django.urls")),
# GET /grid/export/xlsx/?builder=<key>&…
```

## Register a builder

```python
from grid_view_spec.export.registry import GridViewExportJob, register_xlsx_export

def register_exports():
    def builder(host, ctx):
        page = load_orders_page(ctx.request)
        return GridViewExportJob(
            spec=page.spec,
            rows=page.rows,
            table_id="orders_table",
        )

    register_xlsx_export("orders", builder)
```

The pipeline resolves the target `GridViewTable`, applies the search, column filters, and
export column selection from the query string, and builds an `XlsxReport`. The table must use
`backend="simple"`; without one the pipeline raises
`grid_view_spec.export.registry.ExportTableNotFoundError` (a `ValueError`), which the Django view
answers with HTTP 400. A table whose columns are all hidden or not exportable gives the same answer
(`NoExportableColumnError`, a subclass). For AG Grid pages see
[AG Grid export](page-pattern.md#ag-grid-export).

The sheet takes its name from `spec.id`. In every `XlsxSheet` name, `_` replaces a character that Excel
refuses (`[]:*?/\`), a longer name is cut to 31 characters, and a repeated name, or the reserved
`History`, gets a number.

The response is an attachment named `<builder>_<spec.id>.xlsx`. Pass
`filename_fn=(host, ctx, payload) → str` to change the name. Throttling, `404` for unknown
builders, and host-owned authentication work [as for PDF](pdf.md#http-handler).

## Pre-built workbook (advanced)

Set `prebuilt_xlsx` when the host builds the workbook layout itself, for example with several
sheets. The pipeline then skips table resolution. Most pages should use spec + rows only.

```python
from grid_view_spec.export.xlsx import XlsxReport, XlsxSheet

report = XlsxReport(
    sheets=[
        XlsxSheet(name="Orders", header_rows=[("Order", "Total")], data_rows=[("A-1", 120)]),
        XlsxSheet(name="Refunds", header_rows=[("Order", "Total")], data_rows=[("A-2", 15)]),
    ]
)
job = GridViewExportJob(spec=page.spec, rows=page.rows, prebuilt_xlsx=report)
```

`XlsxSheet` also accepts `title_rows`, `footer_rows`, `merges` (`XlsxMergeRange`),
`col_widths` (`XlsxColWidth`), and `freeze_panes`.

A string cell is always written as text, with both engines: a value such as `=1+1` or a URL appears
as written and is not a formula or a hyperlink. Numbers, dates, and booleans keep their type. A
string longer than 32767 characters is truncated to the Excel cell limit.

## Engine

```python
GRID_VIEW_SPEC_XLSX_ENGINE = "xlsxwriter"  # default; or "openpyxl"; manage.py check reports another name
```

## Related

- [Page pattern](page-pattern.md)
- [PDF export](pdf.md)
