/** Panel and cookie helpers for column settings. */

export function portColSelectorPanel(panel: HTMLElement): HTMLElement {
  if (panel.dataset.cmColSelectorPortaled === "1") return panel;
  if (panel.parentElement !== document.body) {
    document.body.appendChild(panel);
  }
  panel.dataset.cmColSelectorPortaled = "1";
  return panel;
}

export function getColSelectorPanel(gridId: string): HTMLElement | null {
  const panel = document.getElementById("col-selector-panel-" + gridId);
  return panel ? portColSelectorPanel(panel) : null;
}

export function colPanelIsHidden(panel: HTMLElement): boolean {
  return panel.classList.contains("is-hidden") || panel.classList.contains("hidden");
}

export function setColPanelHidden(panel: HTMLElement, hidden: boolean): void {
  panel.classList.toggle("is-hidden", hidden);
  panel.classList.toggle("hidden", hidden);
}
