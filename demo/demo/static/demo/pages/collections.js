(() => {
  const config = document.currentScript.dataset;
  const gv = window.GridView;
  const gridId = 'collections_grid_table';
  const targets = Array.from(document.querySelectorAll('.drop-target'));
  if (!gv || !targets.length) return;
  const labelOf = (id) => targets.find((el) => el.dataset.collectionId === id)?.dataset.collectionLabel || id;
  const gridApi = () => gv.byId.get(gridId)?.gridApi;

  // Host flow shared by drag-and-drop and the toolbar action: confirm, POST, toast, refresh.
  async function assign(rows, collectionId) {
    const ids = rows.map((row) => row.id);
    if (!ids.length) {
      gv.notify({ message: config.pickFirst, tone: 'warning' });
      return;
    }
    const label = labelOf(collectionId);
    const confirmed = await gv.confirm({
      title: config.title,
      message: ids.length === 1
        ? `${rows[0].name} → ${label}`
        : `${ids.length} ${config.products} → ${label}`,
      tone: 'primary',
      confirmText: config.confirm,
    });
    if (!confirmed) return;
    const response = await fetch(config.assignUrl, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || '',
      },
      body: JSON.stringify({ product_ids: ids, collection_id: collectionId }),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok || !result.ok) {
      gv.notify({ message: result.error || config.rejected, tone: 'error' });
      return;
    }
    targets.forEach((el) => {
      el.querySelector('[data-collection-count]').textContent = String(result.counts[el.dataset.collectionId] || 0);
    });
    const api = gridApi();
    api?.deselectAll();
    api?.refreshInfiniteCache();
    gv.notify({ message: `${result.updated} ${config.assignedTo} ${label}`, tone: 'success' });
  }

  gv.registerAction(config.action, ({ selectedValue }) => {
    assign(gridApi()?.getSelectedRows() || [], selectedValue);
  });
  // Header checkbox: toggle every loaded row. Handled here, before the package's own
  // handler, which also touches not-yet-loaded placeholder rows and logs AG Grid warnings.
  document.getElementById('block-' + gridId)?.addEventListener('click', (event) => {
    const api = gridApi();
    if (!api || !(event.target instanceof Element) || !event.target.closest('.ag-header-select-all')) return;
    event.stopPropagation();
    const select = api.getSelectedRows().length === 0;
    api.forEachNode((node) => { if (node.data) node.setSelected(select); });
  }, true);
  // AG Grid's external drop zones: one per collection card.
  let attached = false;
  const attach = (event) => {
    const api = gridApi();
    if (attached || event.detail?.gridId !== gridId || !api) return;
    attached = true;
    targets.forEach((el) => api.addRowDropZone({
      getContainer: () => el,
      onDragEnter: () => el.classList.add('is-over'),
      onDragLeave: () => el.classList.remove('is-over'),
      onDragStop: (params) => {
        el.classList.remove('is-over');
        const dragged = (params.nodes?.length ? params.nodes : [params.node]).map((node) => node?.data).filter(Boolean);
        assign(dragged, el.dataset.collectionId);
      },
    }));
  };
  document.addEventListener('cm-grid-ready', attach);
  if (gridApi()) attach({ detail: { gridId } });
})();
