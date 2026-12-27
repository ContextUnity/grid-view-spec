---
title: "Development and Local Operations"
doc_type: guide
---

# Development and Local Operations

This runbook documents setup, execution, localization, and export workflows for the demo.

## Environment setup

The project uses `uv` for Python dependency management.

```bash
# Sync virtual environment dependencies
uv sync

# Ensure the database is initialized
uv run python manage.py migrate
```

The `make` targets use the package source in the parent directory; a deploy uses the release in `uv.lock`.

## Running the local server

Start the development server with live reload:

```bash
make live
```

Or run Django directly:

```bash
DEMO_DEBUG=1 uv run --with-editable .. python manage.py runserver 127.0.0.1:8383
```

Open http://127.0.0.1:8383/ in your browser.

## Translations (i18n)

The demo supports English and Ukrainian (`uk`). Message catalogs live in `locale/uk/LC_MESSAGES/`.

```bash
# Extract updated translation strings into .po
uv run python manage.py makemessages -l uk

# Compile binary .mo catalogs
uv run python manage.py compilemessages
```

## Export pipelines

The demo demonstrates server-side PDF and Excel generation without separate export views:

- **PDF Export**: Handled via `weasyprint` through package export endpoints.
- **XLSX Export**: Handled via `xlsxwriter` through package export endpoints.

Both pipelines reuse showcase page loaders (`ctx.request`) to ensure exported columns, filters, and records match the active browser view.
