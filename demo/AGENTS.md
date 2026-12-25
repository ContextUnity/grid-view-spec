# GridViewSpec Demo

Run demo commands from this directory. The demo owns Django host behavior; the package in
`../src/grid_view_spec` owns validated structure, renderers, and browser runtime.

- Host boundary: [docs/architecture/README.md](docs/architecture/README.md).
- Testing: [docs/testing/README.md](docs/testing/README.md).
- Operations and deploy: [docs/runbooks/README.md](docs/runbooks/README.md).

```bash
make build
make test
```

Fix a package defect in the package, not with a workaround in the demo.
Run `make deploy` only with explicit user approval.
