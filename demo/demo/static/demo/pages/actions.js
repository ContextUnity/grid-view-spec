(() => {
  const config = document.currentScript.dataset;
  // Host-side handlers for the GridViewButtonAction items in this preview.
  window.GridView.registerAction("catalog.notify", () => window.GridView.notify({
    message: config.notified,
    tone: "success",
  }));
  window.GridView.registerAction("catalog.archive", () => window.GridView.notify({
    message: config.archived,
    tone: "info",
  }));
})();
