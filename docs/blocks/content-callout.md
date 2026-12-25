# Content callout and banner

Semantic info blocks extend **`GridViewContent`** with roles **`callout`** and **`banner`**. Tone
uses **`GridViewSemanticTone`**: `default | info | success | warning | danger`, or an empty string.
Wire decoding maps `error` to `danger` and `warn` to `warning`.

## Callout (in-flow)

```python
GridViewContent(
    id="finances_empty",
    role="callout",
    tone="success",
    title="Complete",
    body="All financial data is filled in.",
)
```

Renders: `cm-callout cm-tone-{tone}` with left accent border. The `default` and empty tones add no
tone class.

## Banner (full-width strip)

```python
GridViewContent(
    id="page_notice",
    role="banner",
    tone="info",
    body="Maintenance window tonight.",
)
```

Renders: `cm-banner cm-tone-{tone}` at area width.

## Dismissible callouts

```python
GridViewContent(
    id="hint",
    role="callout",
    tone="info",
    body="Click a row to open the order.",
    dismissible=True,
)
```

The close button stores the dismissal in `sessionStorage` under `cm-dismiss-{id}`. `dismissible` applies
to the `callout` and `banner` roles.

## Reveal a callout on click

A hidden callout stays in the layout and a button reveals it. For floating messages use
[`GridView.notify`](dialogs-notifications.md#3-toast-notifications-gridviewnotify).

```python
GridViewContent(
    id="save_hint",
    role="callout",
    tone="info",
    body="Changes are not saved.",
    extra={"initial_hidden": True},
)

GridViewActions(
    id="page_actions",
    items=(
        GridViewButtonAction(
            id="validate_btn",
            label="Validate",
            action="show_content",
            target="save_hint",
            params={"auto_hide_ms": 4000},
        ),
    ),
)
```

`auto_hide_ms` takes effect when the actions block is placed in the layout. A button that a toolbar
renders reveals the callout and leaves it visible.

Runtime: `initContentActions` in unified `bootScope` (HTMX-safe).

MCP fixture: `gridview_examples(case="semantic_ui")`.

See [maintainers architecture — semantic UI](../maintainers/gridviewspec-architecture.md#semantic-ui-tones-callouts-actions).
