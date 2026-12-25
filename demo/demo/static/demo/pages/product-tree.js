(() => {
  const config = document.currentScript.dataset;
  const status = document.querySelector('[data-product-tree-status]');
  if (!status || !window.GridView) return;
  // The nav block's drop_action names this function; returning false cancels the move.
  window.GridView.registerDrop('demo.product_tree.move', async ({ sourceId, targetId, position }) => {
    status.textContent = config.saving;
    try {
      const response = await fetch(config.moveUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'X-CSRFToken': document.querySelector('[name=csrfmiddlewaretoken]')?.value || '' },
        body: new URLSearchParams({ source_id: sourceId, target_id: targetId, position }),
      });
      if (!response.ok) {
        const reason = (await response.json().catch(() => ({}))).error || '';
        window.GridView.notify({ message: reason || config.rejected, tone: 'error' });
        status.textContent = config.unchanged;
        return false;
      }
      // Returning true lets the tree move the node; the counts come from the host's answer.
      const saved = await response.json();
      document.querySelectorAll('.cm-nav-tree-node[data-node-type="category"]').forEach((node) => {
        const items = saved.products[node.dataset.nodeId.replace('category:', '')] || [];
        const count = node.querySelector(':scope > .cm-nav-tree-row .cm-nav-tree-count');
        if (count) count.textContent = String(items.length);
      });
      status.textContent = config.saved;
      return true;
    } catch (_) {
      status.textContent = config.unreachable;
      return false;
    }
  });
})();
