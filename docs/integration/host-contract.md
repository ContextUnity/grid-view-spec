# Host contract — backends, `GridViewHost`, HTTP routes

GridViewSpec is **framework-agnostic**. The spec describes layout and blocks only. Every runtime
needs a **host adapter** (`GridViewHost`) plus optional **HTTP routes** for persistence, export, and
lazy fragments.

This document is the integration contract for Django, Starlette, FastAPI, and headless renderers.
The same facts are exposed in MCP via `gridview_catalog` → `host_backends`, `host_protocol`,
`http_routes`.

---

## Two “backend” concepts

| Concept | Where | Examples |
|---------|-------|----------|
| **Render backend** | HTTP / framework adapter | Django templates, Jinja2, Starlette, FastAPI, JSON wire |
| **Table backend** | `GridViewTable.backend` field | `simple` (server HTML), `ag_grid` (AG Grid + datasource) |

Do not mix them. A Django app can render `backend="ag_grid"` tables; a Starlette app can render
`backend="simple"` tables.

---

## `GridViewHost` protocol

Defined in `grid_view_spec.types.host.GridViewHost`. **Not part of the spec JSON** — no callables
in wire payloads.

| Method | Responsibility |
|--------|----------------|
| `translate(key)` | i18n for package templates / JS catalog |
| `url_for(route, **params)` | Resolve logical route names (see below) |
| `template_exists(name)` | Host-owned `GridViewTemplate` files |
| `render_host_template(name, context)` | Render host template blocks |
| `get_grid_prefs(subject_id, grid_id)` | Load named column presets + saved searches |
| `save_grid_prefs(subject_id, grid_id, *, col_presets=None, searches=None)` | Persist the given parts; `None` keeps the stored value (optional per host) |
| `filter_state_from_request(spec)` | Read filter selection from request (no ORM) |
| `current_subject_id()` | Opaque user/subject id (`user pk`, token subject, …) |
| `hidden_form_fields()` | Names and values that a `post` form on the same site sends, such as a CSRF token; an empty mapping for none |

A host also has the attribute `config`, a `GridViewHostConfig`:

| Field | Default | Meaning |
|-------|---------|---------|
| `default_locale` | `"en"` | Language and number format of the output. `DjangoGridViewHost` puts the active language here |
| `data_locale` | `default_locale`; on Django `LANGUAGE_CODE` | How a number that is stored as text is read. Never the language of the visitor |
| `max_rows` | `1000000`; on Django `GRID_VIEW_SPEC_MAX_ROWS` | Most rows that an [export](../export/page-pattern.md#rows-of-an-export) reads from a queryset; `None` for no limit |
| `ag_grid_cdn_url`, `echarts_cdn_url`, `htmx_cdn_url` | `""` | Addresses of your own copies |

**Host rules (renderer):**

- Domain **rows** come from host `page_data` — the renderer does not query ORM for table bodies.
- **Permissions** are resolved by the host before building the spec; the package does not call Brain
  or tenant APIs.
- Authenticated `subject_id` values must match the authenticated subject when saving prefs; the
  bundled Django save endpoint accepts anonymous requests as `local_only` and does not persist
  server-side preferences.

### Logical route names (`url_for`)

Constants for these ids are in `grid_view_spec.hosts` (`ROUTE_GRID_PREFS`, `ROUTE_EXPORT_PDF`,
`ROUTE_EXPORT_XLSX`, `ROUTE_LAZY`, `ROUTE_FILTER_DICTIONARY`):

| Route id | Purpose |
|----------|---------|
| `grid_prefs` | POST save named presets / searches |
| `export_pdf` | GET PDF export |
| `export_xlsx` | GET XLSX export |
| `lazy` | Lazy block fragment, fetched by the runtime |
| `filter_dictionary` | GET values for AG Grid set filters |

In Django, the ids are URL names in the namespace `grid_view_spec`. An unmounted `grid_prefs` gives an
empty address: the browser still keeps named presets, but saved toolbar searches last only until the
page is reloaded. Any other unmounted or unknown id is an error. The host of `GridView` returns its own routes, and an unknown id is an error.
`InMemoryHost` has no routes and returns `/<route id>`.
`GridViewHostConfig.default_locale` sets the PDF language; `DjangoGridViewHost` uses the active Django
language.

---

## Render backends

### Django (`grid_view_spec.backends.django`)

| Piece | Module / entry |
|-------|----------------|
| Host | `DjangoGridViewHost` |
| Prefs storage | `DjangoOrmPrefs` → `grid_view_spec.backends.django.models.GridPreference` |
| Render tag | `{% render_grid_view_spec %}` (`grid_view_spec.backends.django.templatetags`) |
| Views | `save_grid_prefs`, `export_pdf`, `export_xlsx`, `load_lazy_block`, `column_filter_dictionary` |

**Install:** `pip install "grid-view-spec[django]"`, `INSTALLED_APPS += ["grid_view_spec.backends.django"]`,
`python manage.py migrate grid_view_spec_django`.

**Default HTTP routes** (optional include):

```python
path("", include("grid_view_spec.backends.django.urls"))
# → POST /grid/preferences/     (name grid_view_spec:grid_prefs)
# → GET  /grid/export/pdf/      (name grid_view_spec:export_pdf)
# → GET  /grid/export/xlsx/     (name grid_view_spec:export_xlsx)
# → GET  /grid/lazy/            (name grid_view_spec:lazy)
# → GET  /grid/filter-dictionary/ (name grid_view_spec:filter_dictionary)
```

Or choose [your own paths](django.md#urls-host-mounted) for the views. `GRID_VIEW_SPEC_GUARD` decides on every
request to them; without it only the preferences view is open. See
[Django integration](django.md#access).

**Export:** register builders in `AppConfig.ready()`. See [Export page pattern](../export/page-pattern.md).

### Jinja2 (`grid_view_spec.backends.jinja2`)

| Piece | Entry |
|-------|-------|
| Render | `grid_view_spec.backends.jinja2.renderer.render_html(spec, rows, host=…)` |
| Host | Any `GridViewHost` implementation (often `InMemoryHost` in tests) |

No Django, no ORM prefs. Host supplies `translate`, templates, and optionally custom prefs storage
behind `get_grid_prefs` / `save_grid_prefs`.

### Starlette / FastAPI (`grid_view_spec.backends.starlette`, `.fastapi`)

`GridView(app)` adds the bundles and the data routes to one application, and renders its pages.
Both backends export the same class; `backends.starlette` also exports `StarletteExportContext`.

```python
from collections.abc import Mapping

from fastapi import FastAPI, Request
from grid_view_spec.backends.fastapi import GridView
from grid_view_spec.export.registry import GridViewExportJob, register_xlsx_export
from grid_view_spec.hosts import MemoryPrefs
from grid_view_spec.types import (
    GridViewArea,
    GridViewColumn,
    GridViewLayout,
    GridViewSearch,
    GridViewSpec,
    GridViewTable,
    GridViewToolbar,
)

SPEC = GridViewSpec(
    id="orders",
    blocks=(
        GridViewToolbar(id="bar", search=GridViewSearch(bind="records")),
        GridViewTable(id="records", columns=(GridViewColumn(id="name", label="Name", field="name"),)),
    ),
    layout=GridViewLayout(root=GridViewArea(id="root", blocks=("bar", "records"))),
)
SESSIONS = {"secret": "ada"}  # your own sign-in


def load_orders(query: Mapping[str, str]):
    return ({"name": "First order"}, {"name": "Second order"})


def current_user(request: Request) -> str | None:
    return SESSIONS.get(request.cookies.get("session", ""))


def guard(request: Request) -> bool:
    return current_user(request) is not None


def export_orders(host, ctx) -> GridViewExportJob:
    return GridViewExportJob(spec=SPEC, rows=load_orders(ctx.query))


register_xlsx_export("orders", export_orders)

app = FastAPI()
grid = GridView(app, guard=guard, preferences=MemoryPrefs(), current_user=current_user)


@app.get("/orders")
async def orders(request: Request):
    return grid.page(request, spec=SPEC, rows=load_orders(request.query_params))
```

`MemoryPrefs` loses its content on restart. For production, see [your own store](#preference-store).

**Rendering**

| Call | Result |
|------|--------|
| `grid.page(request, spec=…, rows=…)` | Complete HTML document with the bundles that the spec needs |
| `grid.page(…, template="page.html", context=…)` | Your own page template from `jinja_env`, with your own layout |
| `grid.fragment(request, spec=…, rows=…, block_id=…)` | Markup of one block |
| `grid.url_for(request, "export_xlsx", builder="orders")` | Path of a package route or of a named application route |

Your page template gets `spec`, `rows`, `title`, `language`, `request`, the values of `context`, and two
functions. `grid_view` renders a spec; `grid_view_assets` returns the tags that the page needs:

```jinja
{% extends "base.html" %}
{% block head %}{{ grid_view_assets("css") }}{% endblock %}
{% block body %}
  {{ grid_view(spec, rows) }}
  {{ grid_view(totals, totals_rows) }}
  {{ grid_view_assets("js") }}
{% endblock %}
```

A template can render several specs. Name the others in `more_specs`, so that their bundles and
preferences are loaded too:

```python
grid.page(
    request, spec=orders, rows=rows, template="orders.html",
    more_specs=[totals], context={"totals": totals, "totals_rows": totals_rows},
)
```

`page` and `fragment` work in `def` and `async def` routes, without `await`.

`GridView` replaces `mount_page`, `page_route`, `grid_static_mount`, and `StarletteGridViewHost`.

**HTMX:** the built-in document of `grid.page` loads HTMX if the spec declares fragment paging, a
filter `fragment_endpoint` or `facets`, or a navigation tree. `GridViewHostConfig.htmx_cdn_url`
replaces its URL. Your own template must load HTMX itself for these; without it, paging and
filters load the whole page, and the buttons of a tree do nothing.

**Routes**, below `prefix` (default `/grid`), with the paths and answers of the Django routes:

| Route | Name for `url_for` | Needs |
|-------|--------------------|-------|
| `GET /grid/export/pdf/?builder=…` | `export_pdf` | `register_pdf_export` and the `[pdf]` extra |
| `GET /grid/export/xlsx/?builder=…` | `export_xlsx` | `register_xlsx_export` and the `[xlsx]` extra |
| `GET /grid/lazy/?page=…&block_id=…` | `lazy` | `grid_view_spec.hosts.lazy.register_lazy_page_loader` |
| `GET /grid/filter-dictionary/?grid=…&field=…` | `filter_dictionary` | `register_facet_source` with a source that returns rows |
| `POST /grid/preferences/` | `grid_prefs` | `preferences` and a user |
| `/grid/static/…` | — | — |

An export without its library answers `501` and names the extra. Builders and loaders can be
asynchronous; synchronous ones run in a worker thread. A loader gets the Starlette request. The
context of an export builder is a `StarletteExportContext`: `ctx.query` holds the first value of a
repeated parameter, and `ctx.request.query_params.getlist("status")` returns all of them.
Facet callbacks are synchronous. For an AG Grid table, put
`grid.url_for(request, "filter_dictionary")` into `extra["dictionary_url"]`.

**Access:** `guard` decides on every request to these routes, except the static files. A request
passes only if the guard returns `True`. A response that the guard returns is sent as the refusal,
any other result gives `403`, and an exception also refuses. Without a guard, the export,
lazy-block, and filter-dictionary routes answer `403` and the log says why. The preference route
stays open, because it only reads and writes the values of the current user.

An unknown builder, page, or grid answers `404`; an unknown `block_id` or a field that the facet
source does not declare answers `400`. Error answers of the package are plain text, but JSON when preferences are saved. Its answers
have `Cache-Control: private, no-store`, also those of `grid.page` and `grid.fragment`, because they
can hold the user's saved searches.

> [!WARNING]
> `guard=allow_all` (from `grid_view_spec.hosts.guard`) makes every registered builder, loader,
> and facet source public.

The guard does not cover your own page routes. Exports have no limit here, unlike in
Django, because the package knows no cache that the workers of an ASGI application share; limit
requests in your own middleware or proxy.

**Identity and preferences:** `preferences` is an object with two methods,
`get(subject_id, grid_id) -> GridPrefs` and
`save(subject_id, grid_id, *, col_presets, searches)`. The browser saves one part at a time, so `save`
must write only the parts that are not `None`, in one step: a store that reads the row and writes it
back can lose the part that another tab saved. An empty part clears the value. `current_user` gets the request and
returns the user id as a string, or `None` for an anonymous request. Without this function, the user
comes from Starlette's `AuthenticationMiddleware`. `GridView` asks for the user once for a request,
and only if there is a store. `grid.page`, `grid.fragment`, and the lazy route then render that
user's saved searches and column presets. A save without a store or without a user answers
`local_only`.

The guard, `current_user`, and the two store methods can be asynchronous; they then run on the event
loop. Synchronous ones run in worker threads, so they must allow calls from several threads. The host
that a builder or loader gets neither reads nor saves preferences; use your store there.

#### Preference store

A store in an SQLite file needs only the standard library. It is a part of
[`demo/fastapi/app.py`](https://github.com/ContextUnity/grid-view-spec/blob/main/demo/fastapi/app.py),
which runs as it is:

```python
import json
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from grid_view_spec.types import GridPrefs, JsonScalar
from grid_view_spec.types.json import JsonObject


class SqlitePrefs:
    """Saved column views and searches of each user; needs only the standard library."""

    def __init__(self, path: Path) -> None:
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS grid_prefs (subject TEXT, grid TEXT, "
                "presets TEXT NOT NULL, searches TEXT NOT NULL, PRIMARY KEY (subject, grid))"
            )

    def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT presets, searches FROM grid_prefs WHERE subject = ? AND grid = ?",
                (subject_id, grid_id),
            ).fetchone()
        return GridPrefs(json.loads(row[0]), tuple(json.loads(row[1]))) if row else GridPrefs()

    def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None,
        searches: Sequence[JsonScalar] | None,
    ) -> None:
        """Write the given parts in one statement; None keeps what another tab has saved."""
        presets = None if col_presets is None else json.dumps(col_presets)
        found = None if searches is None else json.dumps(list(searches))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO grid_prefs VALUES (?1, ?2, coalesce(?3, '{}'), coalesce(?4, '[]')) "
                "ON CONFLICT (subject, grid) DO UPDATE SET "
                "presets = coalesce(?3, presets), searches = coalesce(?4, searches)",
                (subject_id, grid_id, presets, found),
            )


grid = GridView(app, preferences=SqlitePrefs(Path("prefs.sqlite3")), current_user=current_user)
```

For another database replace the two methods `get` and `save`. The same store for PostgreSQL with
asyncpg:

```python
import json

from grid_view_spec.types import GridPrefs

# CREATE TABLE grid_prefs (subject text, grid text, presets jsonb, searches jsonb,
#                          PRIMARY KEY (subject, grid));


class PostgresPrefs:
    pool = None  # asyncpg.create_pool(...) in the lifespan of the application

    async def get(self, subject_id, grid_id):
        sql = "SELECT presets, searches FROM grid_prefs WHERE subject = $1 AND grid = $2"
        row = await self.pool.fetchrow(sql, subject_id, grid_id)
        if row is None:
            return GridPrefs()
        return GridPrefs(json.loads(row["presets"]), tuple(json.loads(row["searches"])))

    async def save(self, subject_id, grid_id, *, col_presets, searches):
        await self.pool.execute(
            "INSERT INTO grid_prefs AS saved "
            "VALUES ($1, $2, coalesce($3::jsonb, '{}'), coalesce($4::jsonb, '[]')) "
            "ON CONFLICT (subject, grid) DO UPDATE SET "
            "presets = coalesce($3::jsonb, saved.presets), "
            "searches = coalesce($4::jsonb, saved.searches)",
            subject_id,
            grid_id,
            None if col_presets is None else json.dumps(col_presets),
            None if searches is None else json.dumps(searches),
        )
```

A preference save must come from the same origin. The route reads `Sec-Fetch-Site`, which browsers
send over HTTPS and to localhost, and otherwise compares `Origin` with `Host`; a refused save gets
`403`. A proxy that ends TLS needs no setting. A proxy that serves plain HTTP must forward the
public `Host`, or each save gets `403`. The [rules for the body](../persistence/preferences.md#request-body)
are the same on every host.

**Install extras:** `pip install "grid-view-spec[starlette]"` or `"grid-view-spec[fastapi]"`.

### JSON / wire (`grid_view_spec.backends.json`)

`render_context_to_wire(ctx)` serializes a resolved render context: blocks plus their bound rows.
`render_grid_view_spec(spec, rows, host=…, backend="json")` returns the same payload.

The spec alone needs no host: use `spec_to_wire`, `spec_from_wire`, and `validate_spec` from
`grid_view_spec`, or the MCP tools.

### In-memory host (tests & scripts)

`grid_view_spec.hosts.memory.InMemoryHost` + `MemoryPrefs` — full protocol, no HTTP.

---

## Persistent state

GridViewSpec provides two persistence mechanisms:

| Mechanism | What | Owner |
|-----------|------|-------|
| `GridView.PageState` | Browser-local persistent UI layout and renderer state | Browser; `spec.id` + optional scope + namespace |
| `GridPreference` | Authenticated user's named presets and saved searches | Django ORM default; any `GridViewHost` persistence adapter |

The URL is authoritative shareable request state, not a persistence mechanism.
`MemoryPrefs` keeps named preferences in memory for tests and scripts that hold on to one
`InMemoryHost`.

`GridView.PageState` needs no host protocol method or HTTP route. It is not a server
session. `preferencesUrl` in the [page configuration](../reference/javascript.md#page-configuration)
controls only the named-preferences POST. An empty URL disables that POST while browser
page state continues to work.

**Django save API**

| | |
|---|---|
| Method | `POST` |
| URL name | `grid_view_spec:grid_prefs` |
| Auth | Authenticated users write their own `GridPreference`; anonymous requests return `local_only: true` |
| Body | `{ "grid_id", "colPresets", "searches" }`; invalid JSON or a missing `grid_id` returns `400` |

See [Saved preferences](../persistence/preferences.md).

---

## Export — registry and HTTP

The package owns the routes; the host owns the builders and the access to them.

1. Host registers builders: `register_pdf_export(key, …)`, `register_xlsx_export(key, …)` in
   `AppConfig.ready()` (or equivalent startup).
2. Django mounts GET views via `include("grid_view_spec.backends.django.urls")` or explicit paths.
   `GridView(app)` adds them to a Starlette or FastAPI application.
3. Templates / `GridViewExportAction` pass `?builder=<key>` plus the same filter GET params the
   page loader reads.

**Export routes** need registered builders and a guard: `GRID_VIEW_SPEC_GUARD` in Django, `guard` of
`GridView` on ASGI hosts. The table shows the Django defaults.

| Concern | Prefs default | Export |
|---------|---------------|--------|
| Auth on view | None needed: anonymous requests return `local_only` and store nothing | `GRID_VIEW_SPEC_GUARD`, and [5 exports in 60 seconds](../export/pdf.md#export-limit) for each visitor, then `429` |
| Empty registry | Harmless (save own prefs) | 404 until builders registered |
| Data access | User's own JSON | Builder runs host queries → **data dump surface** |
| Optional deps | Django ORM only | `weasyprint`, `xlsxwriter` |

Mounting `/export/pdf` and `/export/xlsx` is fine once builders are registered **and** the host
enforces authentication/authorization on those routes.

See [Export page pattern](../export/page-pattern.md), [PDF](../export/pdf.md), [XLSX](../export/xlsx.md).

---

## Optional Python extras

| Extra | Purpose |
|-------|---------|
| `[django]` | Installs Django for the adapter |
| `[pdf]` | WeasyPrint PDF backend |
| `[xlsx]` | xlsxwriter |
| `[xlsx-all]` | xlsxwriter and openpyxl |
| `[static-charts]` | matplotlib, for charts in PDF exports |
| `[starlette]` / `[fastapi]` | `GridView` for ASGI applications |

Import laziness: optional PDF/XLSX deps load only when export views run.

---

## Checklist — new Django host page

1. `INSTALLED_APPS` + `migrate grid_view_spec_django`
2. Mount prefs: `include("grid_view_spec.backends.django.urls")` or your own path for `grid_prefs`
3. `{% grid_view_spec_assets part='css' %}` in `<head>` + `part='js' force_core=True` before `</body>`
4. `page_data` → `GridViewSpec` + rows; `{% render_grid_view_spec page.spec page.rows %}`
5. Optional export: register builders + mount `export_pdf` / `export_xlsx` + auth

---

## Checklist — Starlette / FastAPI host page

1. `grid = GridView(app)` before the application starts; add `guard=` to open the data routes
2. Return `grid.page(request, spec=…, rows=…)`; for your own layout, add `template=` and `context=`
3. Optional: `preferences=` and `current_user=` for saved searches and column presets
4. Optional: register export builders, lazy loaders, and facet sources at startup

---

## MCP discovery

`gridview_catalog` returns `host_backends`, `host_protocol`, and `http_routes` alongside block
types and spec rules. Use it before authoring specs in any host codebase.
