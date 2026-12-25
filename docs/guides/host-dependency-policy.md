# Host dep policy — grid-view-spec

## PyPI name

```toml
dependencies = ["grid-view-spec[django]>=2.2.0"]
```

Drop `[django]` for hosts that do not use Django. The package needs Python 3.11 or later; the
Django extra supports Django 4.2 up to, but not including, 6.0. All extras:
[Host contract](../integration/host-contract.md#optional-python-extras).

Editable local dev:

```toml
[tool.uv.sources]
grid-view-spec = { path = "../../../ContextUnity/projects/grid-view-spec", editable = true }
```

## Upgrade workflow

1. Tag/release in the `grid-view-spec` repo.
2. In the host: `uv lock --upgrade-package grid-view-spec && uv sync`.
3. Run `python manage.py migrate grid_view_spec_django` and `python manage.py collectstatic`.
4. Load the pages that render grids and check the browser console.

First-time setup is in [Django integration](../integration/django.md).

## MCP

```bash
pip install "grid-view-spec[mcp]"
gridviewspec-mcp
```
