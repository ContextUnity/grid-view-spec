(() => {
  const key = "grid-view-spec-demo-theme";
  const button = document.getElementById("theme-toggle");
  const apply = (theme) => {
    document.documentElement.dataset.theme = theme;
    button.setAttribute("aria-pressed", String(theme === "dark"));
    const label = theme === "dark" ? button.dataset.labelLight : button.dataset.labelDark;
    button.setAttribute("aria-label", label);
    button.setAttribute("title", label);
  };
  apply(document.documentElement.dataset.theme || "light");
  button.addEventListener("click", () => {
    const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem(key, theme); } catch (_) { /* private mode */ }
    apply(theme);
  });

  const toggle = document.getElementById("mobile-nav-toggle");
  const nav = document.getElementById("site-nav");
  const setOpen = (open) => {
    nav.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
  };
  toggle.addEventListener("click", () => setOpen(!nav.classList.contains("is-open")));
  document.addEventListener("click", (event) => {
    if (nav.classList.contains("is-open") && !nav.contains(event.target) && !toggle.contains(event.target)) setOpen(false);
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") setOpen(false); });

  // Tabs: [data-tabs] wraps [role=tab] buttons (aria-controls) and their panels.
  document.querySelectorAll("[data-tabs]").forEach((root) => {
    // Tabs rendered by a previewed spec belong to the package runtime, not to this helper.
    const tabs = Array.from(root.querySelectorAll('[role="tab"]')).filter((tab) => !tab.closest("[data-cm-grid-view-spec]"));
    const select = (tab) => tabs.forEach((candidate) => {
      const on = candidate === tab;
      candidate.setAttribute("aria-selected", String(on));
      candidate.tabIndex = on ? 0 : -1;
      const panel = document.getElementById(candidate.getAttribute("aria-controls"));
      if (panel) panel.hidden = !on;
    });
    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => select(tab));
      tab.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        const next = tabs[(index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
        select(next); next.focus();
      });
    });
  });

  // Browsers offer navigator.clipboard only on HTTPS and localhost; plain HTTP needs a selection.
  const copyText = async (text) => {
    if (navigator.clipboard) {
      try { await navigator.clipboard.writeText(text); return true; } catch (_) { /* denied: use the selection */ }
    }
    const area = document.createElement("textarea");
    area.value = text;
    area.style.cssText = "position:fixed;top:0;opacity:0";
    document.body.append(area);
    area.select();
    const copied = document.execCommand("copy");
    area.remove();
    return copied;
  };

  // Copy buttons: <button data-copy="#selector"> copies that element's text.
  document.addEventListener("click", async (event) => {
    const button = event.target instanceof Element ? event.target.closest("[data-copy]") : null;
    if (!button) return;
    const source = document.querySelector(button.dataset.copy);
    if (!source) return;
    if (!(await copyText((source.value ?? source.textContent).trim()))) return;
    const original = button.dataset.label || (button.dataset.label = button.textContent);
    button.textContent = button.dataset.copied || "Copied";
    setTimeout(() => { button.textContent = original; }, 1400);
  });
})();
