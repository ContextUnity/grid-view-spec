(() => {
  const escapeHtml = (value) => value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const highlight = (source, pattern, classify) => {
    let html = "", cursor = 0, match;
    while ((match = pattern.exec(source))) {
      html += escapeHtml(source.slice(cursor, match.index));
      html += `<span class="${classify(match)}">${escapeHtml(match[0])}</span>`;
      cursor = match.index + match[0].length;
    }
    return html + escapeHtml(source.slice(cursor));
  };
  const highlightJson = (source) => highlight(
    source,
    /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g,
    (m) => "json-" + (m[2] ? "key" : m[1] ? "string" : m[3] ? "literal" : "number"),
  );
  const highlightPython = (source) => highlight(
    source,
    /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(\b(?:def|return|class|import|from|if|elif|else|for|while|in|as|assert|with|try|except|finally|lambda|yield|raise|pass|None|True|False)\b)|(\b[A-Z][a-zA-Z0-9_]*\b)|(\b[a-z_][a-zA-Z0-9_]*(?=\s*\())|(\b[a-z_][a-zA-Z0-9_]*(?=\s*=))|(\b\d+(?:\.\d+)?\b)/g,
    (m) => "py-" + (m[1] ? "comment" : m[2] ? "string" : m[3] ? "keyword" : m[4] ? "class" : m[5] ? "func" : m[6] ? "param" : "number"),
  );
  window.highlightAllCode = () => {
    document.querySelectorAll("pre.code-block, pre.code-block code, .schema-json-code, code.language-json, code.language-python, .python-code").forEach((el) => {
      if (el.dataset.highlighted || el.querySelector("code")) return;
      const text = el.textContent || "";
      const trimmed = text.trim();
      if (!trimmed) return;
      const isJson = trimmed.startsWith("{") || trimmed.startsWith("[");
      if (el.classList.contains("language-shell")) return;
      el.innerHTML = isJson ? highlightJson(trimmed) : highlightPython(text);
      el.dataset.highlighted = "true";
    });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", window.highlightAllCode);
  else window.highlightAllCode();
})();
