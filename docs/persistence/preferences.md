# Saved preferences

Named column presets and saved quick-search bookmarks are user-managed data of one
grid. They are separate from browser-local persistent
[page state](page-state.md).

```mermaid
sequenceDiagram
  participant U as User
  participant M as GridView runtime
  participant LS as localStorage
  participant API as POST api_grid_preferences
  participant DB as GridPreference

  U->>M: save named preset
  M->>LS: browser copy (page state)
  M->>API: colPresets + grid_id
  API->>DB: upsert col_presets
  U->>M: bookmark search
  M->>API: searches + grid_id
  API->>DB: upsert searches
```

## GridPreference model

| Field | Type | Constraint |
|-------|------|------------|
| `user` | FK → `AUTH_USER_MODEL` | Owner |
| `grid_id` | `CharField(100)` | Table block id; for toolbar searches the `search.bind` target, else the toolbar `target` or its own id |
| `col_presets` | JSON object | `{ "Preset name": [ colState, … ] }` or `{ "Preset name": { "columns": [ colState, … ], "pageState": { … } } }` |
| `searches` | JSON list of scalars | Quick-search bookmarks |

Unique: `(user, grid_id)`.

## Host setup

```bash
python manage.py migrate grid_view_spec_django
```

```python
from django.urls import include, path

urlpatterns = [
    path("", include("grid_view_spec.backends.django.urls")),  # POST /grid/preferences/
]
```

To choose another path, register the view under the same name:

```python
from django.urls import path

from grid_view_spec.backends.django.views import save_grid_prefs

urlpatterns = [
    path("api/grid/preferences/", save_grid_prefs, name="api_grid_preferences"),
]
```

The package finds the endpoint by the URL name `api_grid_preferences`; the setting
`GRID_VIEW_SPEC_GRID_PREFERENCES_URL` selects another name.

## Initial load

The renderer reads the preferences of the signed-in user through the host's `get_grid_prefs`; the
view passes nothing:

| Surface | Loaded with the page |
|---------|----------------------|
| AG Grid table | Presets and searches |
| Toolbar with `GridViewSearch(saved=True)` | Searches |
| Simple table with `settings` | Presets; without saved ones, the browser copy |

## Save API contract

| | |
|---|---|
| Method | `POST` |
| URL | `/grid/preferences/` with the package routes, or host-defined |
| Auth | Authenticated users persist to `GridPreference`; anonymous requests are local-only |
| Content-Type | `application/json` |

### Request body

```json
{
  "grid_id": "products",
  "colPresets": {
    "Finance view": [{ "colId": "name", "hide": false, "width": 220 }]
  },
  "searches": ["north region", "priority"]
}
```

| Field | Required | Semantics |
|-------|----------|-----------|
| `grid_id` | yes | Target grid |
| `colPresets` | no | Object with all named presets |
| `searches` | no | List of all saved searches |

A field present in the request replaces the stored value; `{}` or `[]` clears it. An omitted
field, or one of the wrong type, keeps the stored value, so presets and searches are saved
independently, also by two tabs at the same time. Of two saves of the same field, the later one wins.

| Refused body | Answer |
|--------------|--------|
| Larger than 2,621,440 bytes, whatever the upload limit of the project is | `413` |
| Invalid JSON, `NaN` or a number out of range, nested too deeply, a lone surrogate, or U+0000 | `400` |
| `grid_id` missing, empty, or longer than 100 characters | `400` |

`colPresets` values are AG Grid `getColumnState()` arrays for column-only views. A
host can register `PageStateHooks` on the column-settings handle. A newly saved
preset then stores an envelope with columns and host-owned `pageState`. This payload
belongs to the named preset and is applied only when that preset is selected. It is
not `GridView.PageState` and is not a generic host UI store.

```js
// An AG Grid handle holds the settings in _colSettings; a simple-table handle is the settings object.
const handle = window.GridView.byId.get("orders");
const settings = handle._colSettings || handle;
settings.setPageStateHooks({
  getPageState: () => ({ filters: readHostFilters() }),
  applyPageState: ({ filters }) => applyHostFilters(filters),
});
```

### Responses

| Status | Body |
|--------|------|
| `200` | `{"status": "ok"}` |
| `200` | `{"status": "ok", "local_only": true, "message": "…"}` for an anonymous request |
| `400` | `{"status": "error", "message": "Invalid JSON"}`; the body is not a JSON object |
| `400` | `{"status": "error", "message": "Missing grid_id parameter"}` |

Anonymous requests do not create a `GridPreference` row. The Django endpoint returns
`local_only: true`; the browser can retain its local named-view cache.

## Security

| Concern | Behavior |
|---------|----------|
| Write scope | Authenticated user; row keyed by `(user, grid_id)` |
| Read scope | The host loads prefs for `request.user` only |
| Row-level data | Package stores layout JSON only; host validates sensitive grids |
