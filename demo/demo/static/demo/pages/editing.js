// Host side: the HTML table refreshes its editable cells from the saved row;
// read-only cells are the host's, so recalculate Stock value on cm:row-saved.
document.addEventListener('cm:row-saved', (event) => {
  const { rowId, row } = event.detail || {};
  if (!row || !(event.target instanceof Element)) return;
  const cell = event.target.querySelector(`tr[data-cm-row-id="${CSS.escape(rowId)}"] td[data-cm-col-key="stock_value"] .cm-currency`);
  if (cell) cell.textContent = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(row.stock_value);
});
