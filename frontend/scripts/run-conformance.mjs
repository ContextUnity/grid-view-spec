import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  isOwnOriginUrl,
  isSafeLinkUrl,
  isToolbarQueryCommitReady,
  matchAgGridQuickFilter,
  matchColumnFilter,
  matchColumnFilterEntry,
  matchSetFilter,
  matchSmartHaystack,
  matchToolbarQuery,
  numbersInText,
  readNumber,
  resolveKpis,
  verifyAgGridColumnStateFallback,
  verifyPageStateContract,
} from "./dist/conformance-search.mjs";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const fixturesDir = path.join(repoRoot, "tests/fixtures");

function load(name) {
  return JSON.parse(readFileSync(path.join(fixturesDir, name), "utf8"));
}

let failures = 0;

for (const case_ of load("link_url_conformance.json")) {
  const got = isSafeLinkUrl(case_.url);
  if (got !== case_.safe) {
    console.error(`link_url ${JSON.stringify(case_.url)}: expected ${case_.safe} got ${got}`);
    failures += 1;
  }
  // What Python calls same-site is exactly what a browser keeps on the page's origin.
  const own = isOwnOriginUrl(case_.url, "https://page.test/list/");
  if (own !== case_.same_site) {
    console.error(`same_site ${JSON.stringify(case_.url)}: expected ${case_.same_site} got ${own}`);
    failures += 1;
  }
}

for (const case_ of load("filter_conformance.json")) {
  const got = matchColumnFilter(case_.cell, case_.query);
  if (got !== case_.expect) {
    console.error(
      `filter ${case_.id}: cell=${JSON.stringify(case_.cell)} query=${JSON.stringify(case_.query)} expected ${case_.expect} got ${got}`
    );
    failures += 1;
  }
}

function smartHaystackOptions(case_) {
  const options = {};
  if (Array.isArray(case_.cells)) options.cells = case_.cells;
  if (case_.cells_by_key && typeof case_.cells_by_key === "object") {
    options.cellsByKey = case_.cells_by_key;
    if (!options.cells) options.cells = Object.values(case_.cells_by_key);
  }
  if (Array.isArray(case_.columns)) options.columns = case_.columns;
  return Object.keys(options).length ? options : undefined;
}

for (const case_ of load("smart_search_conformance.json")) {
  const options = smartHaystackOptions(case_);
  const cells = options?.cells;
  const haystack = case_.haystack ?? (cells ? cells.join(" ") : "");
  const got = options
    ? matchSmartHaystack(haystack, case_.query, options)
    : matchSmartHaystack(haystack, case_.query);
  if (got !== case_.expect) {
    console.error(
      `smart ${case_.id}: haystack=${JSON.stringify(haystack)} query=${JSON.stringify(case_.query)} expected ${case_.expect} got ${got}`
    );
    failures += 1;
  }
}

// [what, got, expected]
const columns = [{ key: "price", label: "Price" }];
const answers = [
  ["quick filter excludes a word", matchAgGridQuickFilter("foo", "-foo"), false],
  ["quick filter ignores hyphens", matchAgGridQuickFilter("20240503", "2024-05-03"), true],
  ["zero is empty in a number column", matchColumnFilterEntry("0 kg", { mode: "empty" }, { numeric: true }), true],
  ["zero is text elsewhere", matchColumnFilterEntry("0", { mode: "empty" }, { profile: "text" }), false],
  ["a filter that does not fit hides nothing", matchColumnFilterEntry("Alpha", ">10", { profile: "text" }), true],
  ["the default profile compares", matchColumnFilterEntry("5", ">10", { profile: "default" }), false],
  ...['"15', "..20", "10..", ">", "Price:", "Price:>", "a+Price:"].flatMap((query) => [
    [`${query} is unfinished`, isToolbarQueryCommitReady(query, { columns }), false],
    [`${query} hides nothing`, matchToolbarQuery("7", query, { columns }), true],
  ]),
  ...['"15"', "Price:>5", "10..20", "50% off", "a..b", "Prices:", '"a:"'].map((query) => [
    `${query} is finished`, isToolbarQueryCommitReady(query, { columns }), true,
  ]),
];
for (const [what, got, expected] of answers) {
  if (got !== expected) {
    console.error(`${what}: expected ${expected} got ${got}`);
    failures += 1;
  }
}

for (const case_ of load("column_scope_conformance.json")) {
  const options = smartHaystackOptions(case_);
  const haystack = options?.cells ? options.cells.join(" ") : "";
  const got = matchToolbarQuery(haystack, case_.query, options);
  if (got !== case_.expect) {
    console.error(
      `scope ${case_.id}: query=${JSON.stringify(case_.query)} expected ${case_.expect} got ${got}`
    );
    failures += 1;
  }
}

for (const case_ of load("set_filter_conformance.json")) {
  const got = matchSetFilter(case_.cell, case_.model, {
    tokens: Array.isArray(case_.tokens) ? case_.tokens : undefined,
  });
  if (got !== case_.expect) {
    console.error(
      `set ${case_.id}: cell=${JSON.stringify(case_.cell)} model=${JSON.stringify(case_.model)} expected ${case_.expect} got ${got}`
    );
    failures += 1;
  }
}

const EPS = 1e-9;
for (const case_ of load("kpi_conformance.json")) {
  const got = resolveKpis(case_.specs, case_.rows);
  if (got.length !== case_.expect.length) {
    console.error(`kpi ${case_.id}: length expected ${case_.expect.length} got ${got.length}`);
    failures += 1;
    continue;
  }
  for (let i = 0; i < case_.expect.length; i += 1) {
    const g = got[i];
    const e = case_.expect[i];
    if (g.label !== e.label) {
      console.error(`kpi ${case_.id}[${i}]: label expected ${e.label} got ${g.label}`);
      failures += 1;
    }
    const raw = g.rawValue ?? g.raw_value;
    if (Math.abs(raw - e.rawValue) > EPS) {
      console.error(`kpi ${case_.id}[${i}]: rawValue expected ${e.rawValue} got ${raw}`);
      failures += 1;
    }
    const tone = g.tone || "default";
    if (tone !== (e.tone || "default")) {
      console.error(`kpi ${case_.id}[${i}]: tone expected ${e.tone} got ${tone}`);
      failures += 1;
    }
  }
}

for (const case_ of load("numbers_conformance.json")) {
  const gotNum = readNumber(case_.text, case_.locale);
  if (gotNum !== case_.number) {
    console.error(
      `number ${JSON.stringify(case_.text)} (${JSON.stringify(case_.locale)}): expected ${case_.number} got ${gotNum}`
    );
    failures += 1;
  }
  const gotInText = numbersInText(case_.text, case_.locale);
  if (JSON.stringify(gotInText) !== JSON.stringify(case_.in_text)) {
    console.error(
      `in_text ${JSON.stringify(case_.text)} (${JSON.stringify(case_.locale)}): expected ${JSON.stringify(case_.in_text)} got ${JSON.stringify(gotInText)}`
    );
    failures += 1;
  }
}

try {
  verifyPageStateContract();
  verifyAgGridColumnStateFallback();
} catch (error) {
  console.error("PageState contract:", error);
  failures += 1;
}

if (failures) {
  console.error(`${failures} conformance case(s) failed`);
  process.exit(1);
}

console.log("JS conformance: filter + smart_search + column_scope + set_filter + kpi + numbers + page_state + link_url passed");
