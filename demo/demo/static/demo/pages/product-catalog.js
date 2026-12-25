(() => {
  const config = document.currentScript.dataset;
  const table = document.querySelector('#block-catalog_table');
  const panel = document.getElementById('catalog-details');
  if (!table || !panel || !window.GridView) return;
  const mark = (rowId) => table.querySelectorAll('.cm-row[data-cm-row-id]').forEach((row) => {
    row.classList.toggle('is-detail-selected', row.dataset.cmRowId === rowId);
  });
  // The table's row_action names this function; the host fetches its own detail fragment.
  window.GridView.registerAction(config.action, ({ rowId }) => {
    if (!rowId) return;
    mark(rowId);
    htmx.ajax('GET', config.detailsUrl.replace('__id__', encodeURIComponent(rowId)), { target: '#catalog-details', swap: 'innerHTML' });
  });
  mark(config.selectedId);
})();
