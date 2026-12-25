const ENTITIES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#039;",
};

/**
 * `value` as text inside HTML, for element content and quoted attributes alike.
 * `null`, `undefined` and `""` give an empty string.
 */
export function escapeHtml(value: unknown): string {
  if (value === undefined || value === null) return "";
  return String(value).replace(/[&<>"']/g, (character) => ENTITIES[character] ?? character);
}
