(() => {
  const config = document.currentScript.dataset;
  const root = document.querySelector('[data-cm-grid-view-spec][data-spec-id="sales_grid"]');
  const demo = document.querySelector('[data-page-state-demo]');
  if (!root || !demo || !window.GridView?.PageState) return;

  const state = window.GridView.PageState.forRoot(root);
  const toggle = demo.querySelector('[data-page-state-toggle]');
  const width = demo.querySelector('[data-page-state-width]');
  const reset = demo.querySelector('[data-page-state-reset]');
  const inspector = demo.querySelector('[data-page-state-inspector]');
  const summary = demo.querySelector('[data-page-state-summary]');
  const presetStatus = demo.querySelector('[data-page-state-preset-status]');
  const defaultValue = { open: false, width: 360 };
  let value = { ...defaultValue, ...state.get('layout.inspector') };

  const render = () => {
    inspector.hidden = !value.open;
    inspector.style.width = `${value.width}px`;
    toggle.setAttribute('aria-expanded', String(value.open));
    toggle.textContent = value.open ? config.close : config.open;
    width.value = String(value.width);
    summary.textContent = `${value.width}px`;
  };
  const persist = () => state.put('layout.inspector', value);

  const registerPresetHooks = () => {
    const settings = window.GridView?.byId?.get('sales_grid_table')?._colSettings;
    if (!settings || typeof settings.setPageStateHooks !== 'function') return false;
    settings.setPageStateHooks({
      getPageState: () => ({ inspector: { ...value } }),
      applyPageState: (pageState) => {
        const saved = pageState?.inspector;
        const widthValue = Number(saved?.width);
        value = {
          open: saved?.open === true,
          width: Number.isFinite(widthValue)
            ? Math.min(560, Math.max(280, widthValue))
            : defaultValue.width,
        };
        persist();
        render();
      },
    });
    presetStatus.textContent = config.ready;
    return true;
  };

  toggle.addEventListener('click', () => {
    value = { ...value, open: !value.open };
    persist();
    render();
  });
  width.addEventListener('input', () => {
    value = { ...value, width: Number(width.value) };
    persist();
    render();
  });
  reset.addEventListener('click', () => {
    value = { ...defaultValue };
    state.remove('layout.inspector');
    render();
  });
  render();
  document.addEventListener('cm-grid-ready', (event) => {
    if (event.detail?.gridId === 'sales_grid_table') registerPresetHooks();
  });
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element)) return;
    const trigger = event.target.closest(
      '#col-selector-btn-sales_grid_table, [data-cm-col-action][data-cm-grid-id="sales_grid_table"]'
    );
    if (trigger) window.setTimeout(registerPresetHooks, 0);
  });
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', registerPresetHooks, { once: true });
  } else {
    registerPresetHooks();
  }
})();
