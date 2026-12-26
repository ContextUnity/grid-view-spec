# Forms

## GridViewForm

Declarative forms with typed native controls, localized values, server errors, and optional host widget
slots. The package renders the complete semantic form; the host owns validation, persistence, and any
enhancement mounted beside a native control.

```python
GridViewForm(
    id="import_form",
    fields=(
        GridViewField(name="file", label="File", type="file", validators=(GridViewValidator(kind="required"),)),
        GridViewField(name="period", label="Period", type="select", options=(
            GridViewFilterOption(value="q1", label="Q1"),
            GridViewFilterOption(value="q2", label="Q2"),
        )),
    ),
    submit=GridViewButtonAction(id="import_submit", label="Import"),
    endpoint="/api/import/preview/",
)
```

| Field | Role |
|-------|------|
| `fields` | Ordered `GridViewField` tuple |
| `fieldsets` | `GridViewFieldset(id, label, fields, columns)` groups; ungrouped fields follow them |
| `values`, `errors` | Submitted values and server errors, keyed by field name |
| `presentation` | `stack` (default), `inline`, `grid`, or `panel` |
| `method`, `endpoint` | Form `method` (`post` by default) and `action` ([link URL rule](../spec/validation.md#link-urls)) |
| `submit` | Action whose `label` names the submit button; the form ignores its other fields |

Wire input may name only a same-site `endpoint` unless
[`allow_external_endpoints`](../spec/validation.md#policy) is set.

A `post` form with a same-site `endpoint` contains the hidden inputs from the host's
[`hidden_form_fields()`](../integration/host-contract.md#gridviewhost-protocol). `DjangoGridViewHost` gives
the CSRF token of the request; the other hosts give nothing. A form with another method or another site
never gets them. Do not cache the HTML of such a form for more than one user.

| Concept | Rule |
|---------|------|
| Validators | Declarative metadata mapped to compatible native attributes; `domain` and `custom` remain server-authoritative |
| Bespoke wizards | Use `GridViewTemplate` instead |

Field types: `text`, `textarea`, `number`, `select`, `multiselect`, `date`, `date_range`, `boolean`, `file`.

Validator kinds:

| Kind | Field types | `value` |
|---|---|---|
| `required` | all | none |
| `email`, `url` | `text` | none |
| `number`, `integer` | `number` | none |
| `min`, `max` | `number` | number |
| `min_length`, `max_length` | `text`, `textarea` | non-negative integer |
| `pattern` | `text` | regular expression |
| `domain` | `text` | optional string |
| `custom` | all | none; `name` identifies the host validator |

`GridViewField.visible_when` renders `data-cm-visible-when-field` and `data-cm-visible-when-value` on the
field. The package does not hide the field; a host script reads these attributes.

### File uploads

When any field has `type="file"`, including a field inside a fieldset, the renderer sets
`enctype="multipart/form-data"` on the form. The host receives the upload in
`request.FILES`; it remains responsible for authentication, the CSRF check, size and content checks,
storage, and processing. Rendering a file control does not persist the upload.

```python
upload = request.FILES.get("file")
if upload is None:
    return HttpResponseBadRequest("A file is required.")
validate_uploaded_file(upload)  # Host-owned size and content validation.
```

### Localized fields

Field names are locale-neutral. Declare localization once on the field and supply the explicit
locale envelope on the form:

```python
GridViewForm(
    id="product_form",
    fields=(GridViewField(name="description", type="textarea", localized=True, widget="richtext"),),
    translations=GridViewTranslationEnvelope(
        locales=(GridViewLocale(code="uk", label="Українська"), GridViewLocale(code="en", label="English")),
        default_locale="uk",
        fallback_locale="en",
        values={"uk": {"description": "..."}, "en": {"description": "..."}},
        errors={"uk": {"description": ("Required",)}},
    ),
)
```

The renderer emits every declared locale in order. Localized controls use
`translations[<locale>][<field>]` names; non-localized controls use the field name directly.
It never selects, hides, or falls back between locales in the browser. `widget` is an opaque safe
capability token: the native control remains operable and the package emits an adjacent
`data-cm-widget-slot` for a host enhancement.

Values are validated without coercion. Select values must be declared options; multiselect values
preserve ordered distinct options; files are never pre-populated; and explicit `null`, `false`, zero,
and empty strings are supplied values rather than defaults. Invalid identities, locales, fieldsets,
values, or validator/field combinations fail spec validation explicitly.
