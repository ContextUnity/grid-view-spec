---
title: "GridViewSpec Demo Documentation"
doc_type: guide
---

# GridViewSpec Demo Documentation

The [demo README](../README.md) provides an overview and quick start for running the Django showcase application. These documentation pages define the host architectural boundaries, operational runbooks, verification gates, and proposal history.

## Documentation index

- **Architecture**: [Django host architecture](architecture/README.md) details the host-vs-spec boundary, showcase builder pattern, and PageState integration.
- **Runbooks**: [Development runbook](runbooks/development.md) describes environment setup, local server execution, translation workflows, and export formats.
- **Testing**: [Testing and verification gates](testing/README.md) outlines test domains, browser automation, and conformance commands.
- **Plans**: [Audit plans and proposals](plans/README.md) documents design-system audits and applied layout improvements.

## Workspace topology

The demo lives in the `demo/` directory of the `grid-view-spec` repository:

- **Demo (`demo/`)**: Owns Django views, URLs, showcase specifications, templates, static themes, and database/session state.
- **Package (`src/grid_view_spec/`)**: Owns validated layout structures, Python spec types (`GridViewSpec`, `GridViewTable`, `DateTimeFormatter`), SSR template tags, and frontend client runtimes.
