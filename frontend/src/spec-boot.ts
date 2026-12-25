/**
 * GridViewSpec runtime — canonical boot entry (Phase 7).
 *
 * Public API: GridView.boot(root) and GridView.bootScope(scope).
 * installRuntimeBoot boots the page and HTMX swaps.
 */
import { bootstrapGridView, createGridView } from "./grid-view/create-grid-view";
import { installRuntimeBoot } from "./runtime/boot";
import { installAssetLoader } from "./runtime/asset-loader";
import "./runtime/settings";

export { bootstrapGridView, createGridView };

// A repeated script tag keeps the running page: one runtime, one boot, one set of handlers.
if (!window.GridView?.bootScope) {
  const gridView = bootstrapGridView();
  installAssetLoader(gridView);
  installRuntimeBoot(gridView);
}
