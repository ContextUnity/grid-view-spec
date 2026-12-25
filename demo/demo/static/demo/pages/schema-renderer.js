(() => {
  const input = document.getElementById("wire-input");
  const form = input.form;
  const mirror = document.getElementById("wire-input-copy");
  const samples = JSON.parse(document.getElementById("wire-samples").textContent);
  const sync = () => { mirror.textContent = input.value; };
  input.addEventListener("input", sync);
  sync();
  document.querySelectorAll("[data-wire-sample]").forEach((button) => {
    button.addEventListener("click", () => {
      input.value = samples[button.dataset.wireSample];
      sync();
      form.requestSubmit();
    });
  });
  // Ctrl/Cmd+Enter submits.
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) { event.preventDefault(); form.requestSubmit(); }
  });
})();
