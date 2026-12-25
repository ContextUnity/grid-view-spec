import { t } from "../grid-view/i18n";
import { invokeDrop } from "../grid-view/registry-api";

/**
 * GridViewNav presentation="tree" client runtime.
 *
 * Handles:
 * 1. Expand / collapse branch nodes ([data-tree-toggle="1"]).
 * 2. In-tree search filtering ([data-cm-tree-search="1"]).
 * 3. "+ Create" dropdown menu toggling ([data-cm-tree-create-trigger]).
 * 4. Active row selection styling (.cm-nav-tree-row).
 * 5. Drag & Drop: checks level rules and awaits a named host action before moving.
 */

type NavScope = Document | Element | null | undefined;

function matchQuery(haystack: string, query: string): boolean {
  if (!query || !query.trim()) return true;
  const match = window.GridView?.matchToolbarQuery;
  if (match) return match(haystack, query);
  return haystack.toLowerCase().includes(query.trim().toLowerCase());
}

let _outsideClickBound = false;

function bindOutsideClick(): void {
  if (_outsideClickBound || typeof document === "undefined") return;
  _outsideClickBound = true;

  document.addEventListener("click", (e) => {
    const target = e.target as Element | null;
    if (!target?.closest("[data-cm-tree-create-container]")) {
      document.querySelectorAll<HTMLElement>("[data-cm-tree-create-menu]").forEach((menu) => {
        menu.classList.add("hidden");
        const trigger = menu.parentElement?.querySelector("[data-cm-tree-create-trigger]");
        const arrow = trigger?.querySelector(".cm-nav-tree-create-arrow");
        if (arrow) arrow.classList.remove("rotate-180");
      });
    }
    if (!target?.closest("[data-cm-tree-saved-container]")) {
      document.querySelectorAll<HTMLElement>("[data-cm-tree-saved-menu]").forEach((menu) => {
        menu.classList.add("hidden");
      });
    }
  });
}

function moveTreeNode(source: HTMLElement, target: HTMLElement, root: Element | null): void {
  if (target.classList.contains("cm-root-drop-zone")) {
    root?.append(source);
  } else {
    const sourceAtRoot = source.parentElement?.classList.contains("cm-nav-tree-items");
    const targetAtRoot = target.parentElement?.classList.contains("cm-nav-tree-items");
    let children = target.querySelector<HTMLElement>(":scope > .cm-nav-tree-children");
    if (sourceAtRoot && targetAtRoot) {
      target.after(source);
    } else if (targetAtRoot || children || target.getAttribute("data-cm-node-can-have-children") === "1") {
      if (!children) {
        children = document.createElement("div");
        children.className = "cm-nav-tree-children";
        target.classList.add("is-branch");
        target.append(children);
      }
      children.append(source);
    } else {
      target.after(source);
    }
  }
  const parent = source.parentElement?.closest<HTMLElement>(".cm-nav-tree-node");
  const parentId = parent?.getAttribute("data-node-id");
  if (parentId) {
    source.setAttribute("data-parent-id", parentId);
  } else {
    source.removeAttribute("data-parent-id");
  }
}

export function initNavTrees(scope?: NavScope): void {
  const root = scope && "querySelectorAll" in scope ? scope : document;
  const trees: HTMLElement[] = [];

  if ("nodeType" in root && root.nodeType === 1) {
    const el = root as HTMLElement;
    if (el.hasAttribute("data-cm-nav-tree")) {
      trees.push(el);
    }
  }
  root.querySelectorAll<HTMLElement>("[data-cm-nav-tree]").forEach((t) => {
    if (!trees.includes(t)) trees.push(t);
  });

  bindOutsideClick();

  trees.forEach((tree) => {
    const treeEl = tree as HTMLElement & { __cmTreeInit?: boolean };
    if (treeEl.__cmTreeInit) return;
    treeEl.__cmTreeInit = true;

    // 1. Click delegation
    tree.addEventListener("click", (e) => {
      const target = e.target as Element | null;
      if (!target) return;

      const toggle = target.closest('[data-tree-toggle="1"]');
      if (toggle) {
        e.stopPropagation();
        const node = toggle.closest(".cm-nav-tree-node");
        const children = node?.querySelector<HTMLElement>(".cm-nav-tree-children");
        if (children) {
          const isHidden = children.style.display === "none";
          children.style.display = isHidden ? "" : "none";
          toggle.setAttribute("aria-expanded", String(isHidden));
        }
        return;
      }

      const createTrigger = target.closest("[data-cm-tree-create-trigger]");
      if (createTrigger) {
        const container = createTrigger.closest("[data-cm-tree-create-container]");
        const menu = container?.querySelector<HTMLElement>("[data-cm-tree-create-menu]");
        const arrow = createTrigger.querySelector(".cm-nav-tree-create-arrow");
        if (menu) {
          const isHidden = menu.classList.contains("hidden");
          if (isHidden) {
            menu.classList.remove("hidden");
            if (arrow) arrow.classList.add("rotate-180");
          } else {
            menu.classList.add("hidden");
            if (arrow) arrow.classList.remove("rotate-180");
          }
        }
        return;
      }

      const createOption = target.closest("[data-cm-tree-create-menu] button");
      if (createOption) {
        const menu = createOption.closest<HTMLElement>("[data-cm-tree-create-menu]");
        if (menu) {
          menu.classList.add("hidden");
          const trigger = menu.parentElement?.querySelector("[data-cm-tree-create-trigger]");
          const arrow = trigger?.querySelector(".cm-nav-tree-create-arrow");
          if (arrow) arrow.classList.remove("rotate-180");
        }
      }

      if (target.closest(".cm-nav-tree-action")) {
        e.stopPropagation();
        return;
      }

      const row = target.closest(".cm-nav-tree-row");
      if (row && !row.hasAttribute("data-disabled") && !target.closest(".cm-nav-tree-action")) {
        tree.querySelectorAll(".cm-nav-tree-row.is-active").forEach((r) => {
          r.classList.remove("is-active");
        });
        row.classList.add("is-active");
      }
    });

    // 2. In-tree search
    const searchInput = tree.querySelector<HTMLInputElement>('[data-cm-tree-search="1"]');
    const clearBtn = tree.querySelector<HTMLElement>('[data-cm-tree-search-clear="1"]');
    if (searchInput) {
      const applySearch = (): void => {
        const q = (searchInput.value || "").trim();
        if (clearBtn) clearBtn.classList.toggle("hidden", !q);
        const nodes = tree.querySelectorAll<HTMLElement>(".cm-nav-tree-node");
        if (!q) {
          nodes.forEach((n) => {
            n.style.display = "";
            const ch = n.querySelector<HTMLElement>(".cm-nav-tree-children");
            if (ch) ch.style.display = "";
          });
          return;
        }
        nodes.forEach((n) => {
          const label = n.querySelector(".cm-nav-tree-label")?.textContent || "";
          const hasMatch = matchQuery(label, q);
          n.style.display = hasMatch ? "" : "none";
          if (hasMatch) {
            let parent = n.parentElement?.closest<HTMLElement>(".cm-nav-tree-node");
            while (parent) {
              parent.style.display = "";
              const ch = parent.querySelector<HTMLElement>(".cm-nav-tree-children");
              if (ch) ch.style.display = "";
              parent = parent.parentElement?.closest<HTMLElement>(".cm-nav-tree-node");
            }
          }
        });
      };

      searchInput.addEventListener("input", applySearch);
      if (clearBtn && !(clearBtn as HTMLElement & { _cmBound?: boolean })._cmBound) {
        (clearBtn as HTMLElement & { _cmBound?: boolean })._cmBound = true;
        clearBtn.addEventListener("click", (e) => {
          e.preventDefault();
          searchInput.value = "";
          applySearch();
          searchInput.focus();
        });
      }

      // Saved searches
      const savedContainer = tree.querySelector<HTMLElement>("[data-cm-tree-saved-container]");
      const savedTrigger = tree.querySelector<HTMLElement>("[data-cm-tree-saved-trigger]");
      const savedMenu = tree.querySelector<HTMLElement>("[data-cm-tree-saved-menu]");
      const savedList = tree.querySelector<HTMLElement>("[data-cm-tree-saved-list]");
      const saveCurrentBtn = tree.querySelector<HTMLButtonElement>("[data-cm-tree-save-current]");

      if (savedContainer && savedTrigger && savedMenu && savedList) {
        const treeId = tree.getAttribute("data-cm-nav-tree") || "default";
        const storageKey = `gvs_tree_saved_searches_${treeId}`;

        const loadSaved = (): string[] => {
          try {
            const raw = localStorage.getItem(storageKey);
            return raw ? JSON.parse(raw) : [];
          } catch (error) { // allow-discard: the list starts empty; reported
            console.warn("saved searches could not be read:", storageKey, error);
            return [];
          }
        };

        const persistSaved = (items: string[]): void => {
          try {
            localStorage.setItem(storageKey, JSON.stringify(items));
          } catch (error) { // allow-discard: the tree works unsaved; the failure is reported
            console.warn("saved searches were not stored:", storageKey, error);
          }
        };

        const renderSaved = (): void => {
          const items = loadSaved();
          savedList.innerHTML = "";
          if (!items.length) {
            const empty = document.createElement("div");
            empty.className = "cm-nav-tree-saved-empty";
            empty.textContent =
              savedList.getAttribute("data-empty-label") ||
              t("search.no_saved_searches", "No saved searches");
            savedList.appendChild(empty);
            return;
          }
          items.forEach((query) => {
            const row = document.createElement("div");
            row.className =
              "cm-nav-tree-saved-item";

            const label = document.createElement("span");
            label.className = "cm-nav-tree-saved-label";
            label.textContent = query;
            label.title = query;
            label.addEventListener("click", () => {
              searchInput.value = query;
              applySearch();
              savedMenu.classList.add("hidden");
            });

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className =
              "cm-nav-tree-saved-delete";
            delBtn.title =
              savedList.getAttribute("data-delete-title") ||
              t("common.delete", "Delete");
            delBtn.textContent = "×";
            delBtn.addEventListener("click", (e) => {
              e.stopPropagation();
              const current = loadSaved();
              const updated = current.filter((q) => q !== query);
              persistSaved(updated);
              renderSaved();
            });

            row.appendChild(label);
            row.appendChild(delBtn);
            savedList.appendChild(row);
          });
        };

        savedTrigger.addEventListener("click", (e) => {
          e.stopPropagation();
          const isHidden = savedMenu.classList.contains("hidden");
          document
            .querySelectorAll<HTMLElement>("[data-cm-tree-saved-menu]")
            .forEach((m) => m.classList.add("hidden"));
          if (isHidden) {
            savedMenu.classList.remove("hidden");
            renderSaved();
          }
        });

        if (saveCurrentBtn) {
          saveCurrentBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            const q = (searchInput.value || "").trim();
            if (!q) return;
            const current = loadSaved();
            if (!current.includes(q)) {
              current.unshift(q);
              if (current.length > 20) current.pop();
              persistSaved(current);
              renderSaved();
            }
          });
        }
      }
    }

    // 3. Drag & Drop
    const isDraggable =
      tree.hasAttribute("data-cm-nav-draggable") ||
      tree.getAttribute("data-cm-nav-tree") === "categories_page_nav";

    if (isDraggable) {
      let draggedNode: HTMLElement | null = null;
      let isDraggingTree = false;
      let dragEndTime = 0;
      let savingDrop = false;
      const dropAction = tree.getAttribute("data-cm-drop-action") || "";
      const clearDropZones = (): void => {
        tree.querySelectorAll(".cm-tree-drop-inside, .cm-tree-drop-after").forEach((node) => {
          node.classList.remove("cm-tree-drop-inside", "cm-tree-drop-after");
        });
      };

      const dropPosition = (source: HTMLElement, target: HTMLElement): "inside" | "after" => {
        const sourceAtRoot = source.parentElement?.classList.contains("cm-nav-tree-items");
        const targetAtRoot = target.parentElement?.classList.contains("cm-nav-tree-items");
        const hasChildren = !!target.querySelector(":scope > .cm-nav-tree-children");
        const acceptsChildren = target.getAttribute("data-cm-node-can-have-children") === "1";
        return (sourceAtRoot && targetAtRoot) || (!targetAtRoot && !hasChildren && !acceptsChildren)
          ? "after" : "inside";
      };

      const acceptsDrop = (source: HTMLElement, target: HTMLElement): boolean => {
        if (!dropAction) return true;
        if (source.getAttribute("data-cm-node-draggable") !== "1") return false;
        if (target.classList.contains("cm-root-drop-zone")) return true;
        if (target.getAttribute("data-cm-node-droppable") !== "1") return false;
        const sourceType = source.getAttribute("data-node-type") || "";
        let accepted: unknown;
        try {
          accepted = JSON.parse(target.getAttribute("data-cm-node-accept") || "[]");
        } catch (error) { // allow-discard: the drop is refused; reported
          console.error("node accept list is not valid JSON:", target.getAttribute("data-cm-node-accept"), error);
          return false;
        }
        return Boolean(sourceType) && Array.isArray(accepted) &&
          accepted.some((type: unknown) => type === sourceType);
      };

      const commitDrop = async (
        source: HTMLElement,
        target: HTMLElement,
        targetId: string,
        position: "inside" | "after",
        originalEvent: DragEvent,
      ): Promise<void> => {
        if (savingDrop || !acceptsDrop(source, target)) return;
        const sourceId = source.getAttribute("data-node-id") || "";
        if (!sourceId) return;
        const dropEvent = new CustomEvent("cm:nav-item-drop", {
          bubbles: true,
          cancelable: true,
          detail: {
            treeId: tree.getAttribute("data-cm-nav-tree") || "",
            sourceId,
            targetId,
            position,
            sourceNode: source,
            targetNode: target,
            originalEvent,
          },
        });
        if (!tree.dispatchEvent(dropEvent)) return;
        if (dropAction) {
          savingDrop = true;
          const accepted = await invokeDrop(dropAction, {
            treeId: tree.getAttribute("data-cm-nav-tree") || "",
            sourceId,
            targetId,
            sourceType: source.getAttribute("data-node-type") || "",
            targetType: target.getAttribute("data-node-type") || "root",
            position,
          });
          savingDrop = false;
          if (!accepted || !source.isConnected || !target.isConnected) return;
        }
        moveTreeNode(source, target, itemsContainer);
      };

      const itemsContainer = tree.querySelector(".cm-nav-tree-items");
      let rootDropZone = tree.querySelector<HTMLElement>(".cm-root-drop-zone");
      const rootDropLabel = tree.getAttribute("data-cm-root-drop-label") || null;

      if (!rootDropZone && itemsContainer && rootDropLabel) {
        rootDropZone = document.createElement("div");
        rootDropZone.className =
          "cm-root-drop-zone hidden";
        rootDropZone.textContent = rootDropLabel;
        itemsContainer.insertBefore(rootDropZone, itemsContainer.firstChild);

        rootDropZone.addEventListener("dragover", (e) => {
          e.preventDefault();
          if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
          rootDropZone?.classList.add("is-over");
        });
        rootDropZone.addEventListener("dragleave", () => {
          rootDropZone?.classList.remove("is-over");
        });
        rootDropZone.addEventListener("drop", async (e) => {
          e.preventDefault();
          rootDropZone?.classList.remove("is-over");
          if (!draggedNode) return;
          if (rootDropZone) await commitDrop(draggedNode, rootDropZone, "root", "inside", e);
        });
      }

      tree.querySelectorAll<HTMLElement>(".cm-nav-tree-row").forEach((row) => {
        if (row.hasAttribute("data-disabled")) {
          row.addEventListener("drop", (e) => {
            e.preventDefault();
            e.stopPropagation();
          });
          return;
        }
        const rowNode = row.closest<HTMLElement>(".cm-nav-tree-node");
        const canStartDrag = !dropAction || rowNode?.getAttribute("data-cm-node-draggable") === "1";
        if (canStartDrag) row.setAttribute("draggable", "true");

        row.addEventListener("dragstart", (e) => {
          if (!canStartDrag) {
            e.preventDefault();
            e.stopPropagation();
            return;
          }
          e.stopPropagation();
          const node = row.closest<HTMLElement>(".cm-nav-tree-node");
          draggedNode = node;
          isDraggingTree = true;
          if (e.dataTransfer) {
            e.dataTransfer.setData("text/plain", node?.getAttribute("data-node-id") || "");
            e.dataTransfer.effectAllowed = "move";
          }
          row.classList.add("is-dragging");
          const parentNode = draggedNode?.parentElement?.closest<HTMLElement>(".cm-nav-tree-node");
          if (rootDropZone && parentNode) {
            rootDropZone.classList.remove("hidden");
          }
        });

        row.addEventListener("dragend", () => {
          row.classList.remove("is-dragging");
          if (rootDropZone) rootDropZone.classList.add("hidden");
          clearDropZones();
          dragEndTime = Date.now();
          setTimeout(() => {
            isDraggingTree = false;
            draggedNode = null;
          }, 100);
        });

        row.addEventListener("dragover", (e) => {
          const node = row.closest<HTMLElement>(".cm-nav-tree-node");
          if (!draggedNode || !node || draggedNode === node || draggedNode.contains(node) || !acceptsDrop(draggedNode, node)) return;
          e.preventDefault();
          e.stopPropagation();
          if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
          clearDropZones();
          node.classList.add(dropPosition(draggedNode, node) === "inside" ? "cm-tree-drop-inside" : "cm-tree-drop-after");
        });

        row.addEventListener("dragleave", (e) => {
          if (!row.contains(e.relatedTarget as Node | null)) {
            rowNode?.classList.remove("cm-tree-drop-inside", "cm-tree-drop-after");
          }
        });

        row.addEventListener("drop", async (e) => {
          e.preventDefault();
          e.stopPropagation();
          clearDropZones();
          const targetNode = row.closest<HTMLElement>(".cm-nav-tree-node");
          if (!draggedNode || !targetNode || draggedNode === targetNode || draggedNode.contains(targetNode) || !acceptsDrop(draggedNode, targetNode)) {
            return;
          }

          const targetId = targetNode?.getAttribute("data-node-id");
          if (!targetId) return;

          const position = dropPosition(draggedNode, targetNode);
          await commitDrop(draggedNode, targetNode, targetId, position, e);
        });

        row.addEventListener(
          "click",
          (e) => {
            if (isDraggingTree || Date.now() - dragEndTime < 250) {
              e.preventDefault();
              e.stopPropagation();
              e.stopImmediatePropagation();
            }
          },
          true
        );
      });
    }
  });
}
