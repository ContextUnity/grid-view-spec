---
id: GV-302
title: Django and FastAPI side by side in documentation, README, and demo
doc_type: contract
status: planned
owners:
- README.md
- docs/
- website/
- demo/
- scripts/ci-gate.sh
- .github/workflows/ci.yml
invariants:
- 'INV-ONBOARDING-PARITY: Every page that starts a new project shows Django and FastAPI with the same page and the same depth.'
- 'INV-ONBOARDING-HONEST: A feature that one host lacks is named where the hosts are compared.'
- 'INV-ONBOARDING-EXECUTED: The FastAPI example and the Django demo run in CI against the package source.'
acceptance_criteria:
- 'AC-1: GIVEN a new user of Django or FastAPI, WHEN they follow the quickstart for their framework, THEN they get the same working orders page without opening another guide.'
- 'AC-2: GIVEN the README, landing page, and demo install page, WHEN a reader compares the hosts, THEN each shows both install commands and links to a feature table that matches the shipped code.'
- 'AC-3: GIVEN the FastAPI example in the repository, WHEN CI runs, THEN its page, assets, search, export, and preference save are checked in the same way as in the Django demo.'
depends_on:
- GV-301
- GV-304
- GV-305
- GV-306
- GV-307
---

# Django and FastAPI side by side in documentation, README, and demo

## Outcome and purpose

The quickstart, the export guides, the README, and the demo install page start from
`grid-view-spec[django]` and mention other hosts in passing. After
[GV-301](archive/GV-301-asgi-host-parity.md) both hosts have the same services, so the material presents them
as equal choices.

## Scope boundaries

- The Django demo stays the live showcase. The FastAPI example is one small application, not a second demo.
- Starlette shares the FastAPI text with its own import line.
- Database search stays documented as a Django ORM feature.

## Tasks in this milestone

### task: fastapi-example

Edge cases:

- the example starts from a clean checkout with one command that names its dependencies
- the demo is deployed -> the FastAPI example is not copied to the server
- the example runs without a database server and without network access, except for the CDN libraries
- preferences are kept in a SQLite file through the standard library -> they survive a restart, and two users do
  not see each other's values

```yaml
task_ref: fastapi-example
target: |
  Add a small FastAPI application with an orders page that has search, filters, a chart, editing, export, and saved preferences, and run it in the repository gate and CI.
scope:
- demo/fastapi/**
- demo/Makefile
- demo/README.md
- scripts/ci-gate.sh
- .github/workflows/ci.yml
depends_on: []
```

### task: side-by-side-guides

Edge cases:

- a reader opens a Django-only guide, such as database search -> the page says so in its first lines
- the README on PyPI -> links and images are absolute
- a FastAPI reader wants to save table preferences -> the host guide shows the complete SQLite store of the
  example, ready to copy, and names the two methods to replace for PostgreSQL or another store

```yaml
task_ref: side-by-side-guides
target: |
  Present Django and FastAPI together in the quickstart, export guides, README, landing page, and demo install page, and publish one feature table for the hosts.
scope:
- README.md
- docs/getting-started.md
- docs/index.md
- docs/demo.md
- docs/concepts/backends.md
- docs/export/**
- docs/filtering/server.md
- docs/filtering/facets.md
- docs/integration/**
- docs/llm/grid-view-spec-llm-context.md
- website/templates/index.html
- website/sync-docs.py
- demo/demo/templates/demo/**
- demo/locale/**
depends_on:
- fastapi-example
```
