"use strict";
(() => {
  // src/grid-view/escape-html.ts
  var ENTITIES = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#039;"
  };
  function escapeHtml(value) {
    if (value === void 0 || value === null) return "";
    return String(value).replace(/[&<>"']/g, (character) => {
      var _a;
      return (_a = ENTITIES[character]) != null ? _a : character;
    });
  }

  // src/grid-view/dom-utils.ts
  function isDarkTheme() {
    if (typeof document === "undefined") return false;
    const root = document.documentElement;
    return root.dataset.theme === "dark" || root.classList.contains("dark");
  }

  // src/grid-view/page-config.ts
  var source = null;
  var config = {};
  function pageConfig() {
    const element = document.getElementById("grid-view-config");
    if (!element || element === source) return config;
    source = element;
    try {
      config = JSON.parse(element.textContent || "{}");
    } catch (error) {
      console.error("grid-view-config is not valid JSON:", error);
      config = {};
    }
    return config;
  }

  // src/grid-view/format.ts
  var LOCALE_GROUPING = {
    "uk-ua": " ",
    "de-de": ".",
    "pl-pl": " ",
    "fr-fr": " ",
    "en-us": ",",
    "en-gb": ",",
    "ja-jp": ","
  };
  var LOCALE_ALIASES = {
    uk: "uk-ua",
    en: "en-us",
    de: "de-de",
    pl: "pl-pl",
    fr: "fr-fr",
    ja: "ja-jp"
  };
  var SYMBOL_SRC = "\u20B4|\\$|\u20AC|\xA3|z\u0142|\xA5|CHF";
  var HEAD_RE = new RegExp(
    `^(?:${SYMBOL_SRC}|[A-Z]{3}(?=\\s))?\\s*([-+\\u2212]?)\\s*(?:${SYMBOL_SRC}|[A-Z]{3}(?=\\s))?\\s*`
  );
  var TAIL_RE = new RegExp(`(?:${SYMBOL_SRC}|(?<=\\s)[A-Z]{3})$`);
  var BODY_RE = /^([\d\s.,]+)(?:[eE]([-+]?\d+))?$/;
  var WHOLE_RE = /^(?:\d+|\d{1,3}(?:([ .,])\d{3})(?:\1\d{3})*)$/;
  var IN_TEXT_RE = new RegExp(
    `(?:(?<![^\\s(\\[=:])([-\\u2212])(?:${SYMBOL_SRC})?)?((?:\\d{1,3}(?:[ \\u00a0\\u202f]\\d{3}(?!\\d))+|\\d+)(?:[.,]\\d+)*)`,
    "g"
  );
  function resolveLocale(locale) {
    var _a;
    if (locale !== void 0) return locale;
    return typeof document === "undefined" ? "" : (_a = pageConfig().locale) != null ? _a : "";
  }
  function groupingForLocale(locale) {
    var _a;
    if (!locale) return "";
    const normalized = locale.trim().replace(/_/g, "-").toLowerCase();
    const name = normalized in LOCALE_GROUPING ? normalized : (_a = LOCALE_ALIASES[normalized.split("-")[0]]) != null ? _a : "";
    return name ? LOCALE_GROUPING[name] : ",";
  }
  function plainDigits(body, grouping) {
    const cut = Math.max(body.lastIndexOf(","), body.lastIndexOf("."));
    const wholeMatch = WHOLE_RE.exec(body);
    if (wholeMatch !== null && (cut < 0 || body[cut] === grouping || body.split(body[cut]).length - 1 > 1)) {
      return body.replace(/[ .,]/g, "");
    }
    const integer = body.slice(0, cut);
    const fraction = body.slice(cut + 1);
    const intMatch = WHOLE_RE.exec(integer || "0");
    if (cut < 0 || intMatch === null || intMatch[1] === body[cut]) {
      return null;
    }
    if (fraction && !/^\d+$/.test(fraction) || !(integer || fraction)) {
      return null;
    }
    return `${integer.replace(/[ .,]/g, "")}.${fraction}`;
  }
  function readNumberString(value, locale) {
    if (typeof value === "boolean") return value ? 1 : 0;
    if (typeof value === "number") return Number.isFinite(value) ? value : null;
    if (value === null || value === void 0) return null;
    const text = String(value).trim().replace(TAIL_RE, "").replace(/\s+$/, "");
    const head = HEAD_RE.exec(text);
    if (!head) return null;
    const body = BODY_RE.exec(text.slice(head[0].length));
    if (!body) return null;
    const grouping = groupingForLocale(resolveLocale(locale));
    const digits = plainDigits(body[1].replace(/\s+$/, "").replace(/\s/g, " "), grouping);
    if (digits === null) return null;
    const sign = head[1] === "" || head[1] === "+" ? "" : "-";
    return body[2] ? `${sign}${digits}e${body[2]}` : `${sign}${digits}`;
  }
  function readNumber(value, locale) {
    if (typeof value === "boolean") return value ? 1 : 0;
    if (typeof value === "number") return Number.isFinite(value) ? value : null;
    const exact = readNumberString(value, locale);
    if (exact === null) return null;
    const parsed = typeof exact === "number" ? exact : Number(exact);
    return Number.isFinite(parsed) ? parsed : null;
  }
  function uiLocale() {
    if (typeof document === "undefined" || !document.documentElement) return void 0;
    return document.documentElement.lang || void 0;
  }

  // src/grid-view/i18n.ts
  function t(key, fallback) {
    var _a;
    const value = (_a = pageConfig().i18n) == null ? void 0 : _a[key];
    if (value && value !== key) return value;
    if (fallback !== void 0) return fallback;
    return key;
  }
  var i18n = { t };

  // src/grid-view/resolve-chart.ts
  var PALETTE = ["#22c55e", "#f59e0b", "#ef4444", "#3b82f6", "#8b5cf6", "#06b6d4", "#ec4899", "#84cc16"];
  function paletteColor(index) {
    var _a;
    return (_a = PALETTE[index % PALETTE.length]) != null ? _a : PALETTE[0];
  }
  function aggregateGrouped(rows, groupBy, valueKey, aggregate) {
    var _a, _b;
    const buckets = /* @__PURE__ */ new Map();
    for (const row of rows) {
      const label = String((_a = row[groupBy]) != null ? _a : "");
      const parsed = readNumber(row[valueKey]);
      if (parsed === null) continue;
      const bucket = (_b = buckets.get(label)) != null ? _b : [];
      bucket.push(parsed);
      buckets.set(label, bucket);
    }
    const result = [];
    for (const [label, values] of buckets.entries()) {
      let value = 0;
      if (aggregate === "count") value = values.length;
      else if (aggregate === "avg") value = values.reduce((a, b) => a + b, 0) / values.length;
      else if (aggregate === "min") value = Math.min(...values);
      else if (aggregate === "max") value = Math.max(...values);
      else if (aggregate === "sum") value = values.reduce((a, b) => a + b, 0);
      else throw new Error(`Unknown chart aggregate: ${aggregate}`);
      result.push({ label, value });
    }
    return result;
  }
  function resolvePieOrDonut(spec, rows) {
    var _a, _b, _c, _d, _e, _f, _g;
    const labelKey = (_a = spec.label_key) != null ? _a : "label";
    const valueKey = (_b = spec.value_key) != null ? _b : "value";
    const slices = [];
    if (spec.group_by) {
      const totals = /* @__PURE__ */ new Map();
      for (const row of rows) {
        const parsed = readNumber(row[valueKey]);
        const value = parsed === null ? 0 : parsed;
        if (value <= 0) continue;
        const label = String((_c = row[spec.group_by]) != null ? _c : "");
        totals.set(label, ((_d = totals.get(label)) != null ? _d : 0) + value);
      }
      for (const [label, value] of totals.entries()) {
        slices.push({ label, value, color: paletteColor(slices.length) });
      }
      return {
        chartType: spec.chart_type,
        categories: [],
        series: [],
        slices,
        overlay: (_e = spec.overlay) != null ? _e : null
      };
    }
    let sliceIndex = 0;
    for (const row of rows) {
      const parsed = readNumber(row[valueKey]);
      const value = parsed === null ? 0 : parsed;
      if (value <= 0) continue;
      const rawColor = row.color;
      const color = typeof rawColor === "string" && rawColor ? rawColor : paletteColor(sliceIndex);
      slices.push({ label: String((_f = row[labelKey]) != null ? _f : ""), value, color });
      sliceIndex += 1;
    }
    return {
      chartType: spec.chart_type,
      categories: [],
      series: [],
      slices,
      overlay: (_g = spec.overlay) != null ? _g : null
    };
  }
  function resolveSeriesChart(spec, rows) {
    var _a, _b, _c, _d, _e;
    const groupBy = spec.group_by;
    if (groupBy) {
      const groups = Array.from(new Set(rows.map((row) => {
        var _a2;
        return String((_a2 = row[groupBy]) != null ? _a2 : "");
      })));
      return {
        chartType: spec.chart_type,
        categories: groups,
        series: ((_a = spec.series) != null ? _a : []).map((seriesSpec) => {
          var _a2, _b2, _c2;
          const totals = new Map(
            aggregateGrouped(rows, groupBy, seriesSpec.key, (_a2 = spec.aggregate) != null ? _a2 : "sum").map((item) => [item.label, item.value])
          );
          return {
            name: (_b2 = seriesSpec.label) != null ? _b2 : seriesSpec.key,
            values: groups.map((group) => {
              var _a3;
              return (_a3 = totals.get(group)) != null ? _a3 : 0;
            }),
            color: (_c2 = seriesSpec.color) != null ? _c2 : null
          };
        }),
        slices: [],
        overlay: (_b = spec.overlay) != null ? _b : null
      };
    }
    const categoryKey = (_c = spec.x_key) != null ? _c : "label";
    const categories = rows.map((row) => {
      var _a2;
      return String((_a2 = row[categoryKey]) != null ? _a2 : "");
    });
    const series = ((_d = spec.series) != null ? _d : []).map((seriesSpec) => {
      var _a2, _b2;
      const values = rows.map((row) => {
        if (spec.tooltip_kind === "packages" && seriesSpec.key === "included" && row._loss_mode) {
          return 0;
        }
        const parsed = readNumber(row[seriesSpec.key]);
        return parsed === null ? 0 : parsed;
      });
      return {
        name: (_a2 = seriesSpec.label) != null ? _a2 : seriesSpec.key,
        values,
        color: (_b2 = seriesSpec.color) != null ? _b2 : null
      };
    });
    return {
      chartType: spec.chart_type,
      categories,
      series,
      slices: [],
      overlay: (_e = spec.overlay) != null ? _e : null
    };
  }
  function resolveGroupedChart(spec, rows) {
    var _a, _b, _c, _d;
    const groupBy = (_a = spec.group_by) != null ? _a : "label";
    const valueKey = (_b = spec.value_key) != null ? _b : "value";
    const aggregate = (_c = spec.aggregate) != null ? _c : "sum";
    const aggregated = aggregateGrouped(rows, groupBy, valueKey, aggregate);
    return {
      chartType: spec.chart_type,
      categories: aggregated.map((row) => row.label),
      series: [
        {
          name: valueKey,
          values: aggregated.map((row) => row.value),
          color: null
        }
      ],
      slices: [],
      overlay: (_d = spec.overlay) != null ? _d : null
    };
  }
  function resolveSimpleValueChart(spec, rows) {
    var _a, _b, _c;
    const categoryKey = (_a = spec.x_key) != null ? _a : "label";
    const valueKey = (_b = spec.value_key) != null ? _b : "value";
    const categories = rows.map((row) => {
      var _a2;
      return String((_a2 = row[categoryKey]) != null ? _a2 : "");
    });
    const values = rows.map((row) => {
      const parsed = readNumber(row[valueKey]);
      return parsed === null ? 0 : parsed;
    });
    return {
      chartType: spec.chart_type,
      categories,
      series: [{ name: valueKey, values, color: null }],
      slices: [],
      overlay: (_c = spec.overlay) != null ? _c : null
    };
  }
  function resolveChartData(spec, rows) {
    var _a;
    if (spec.chart_type === "pie" || spec.chart_type === "donut") {
      return resolvePieOrDonut(spec, rows);
    }
    if ((_a = spec.series) == null ? void 0 : _a.length) {
      return resolveSeriesChart(spec, rows);
    }
    if (spec.group_by) {
      return resolveGroupedChart(spec, rows);
    }
    return resolveSimpleValueChart(spec, rows);
  }
  function resolveChartDataFromRuntime(config2, rows) {
    var _a, _b, _c, _d, _e;
    const bind = (_a = config2.bind) != null ? _a : {};
    const spec = {
      id: (_b = config2.id) != null ? _b : "chart",
      chart_type: (_c = config2.chartType) != null ? _c : "bar",
      x_key: (_d = bind.xKey) != null ? _d : void 0,
      label_key: bind.labelKey,
      value_key: bind.valueKey,
      group_by: bind.groupBy,
      aggregate: bind.aggregate,
      stacked: bind.stacked,
      tooltip_kind: bind.tooltipKind,
      overlay: config2.overlay,
      series: ((_e = bind.series) != null ? _e : []).map((seriesDef) => {
        var _a2;
        return {
          key: (_a2 = seriesDef.key) != null ? _a2 : "",
          label: seriesDef.label,
          color: seriesDef.color,
          series_type: seriesDef.seriesType
        };
      })
    };
    return resolveChartData(spec, rows);
  }

  // src/grid-view/charts.ts
  var CHART_PALETTES = {
    light: {
      heading: "#14161a",
      text: "#272b33",
      muted: "#596273",
      surface: "#ffffff",
      border: "#dedbd2",
      grid: "#e8e5dd",
      success: "#157347",
      danger: "#b8323e",
      violet: "#6944b5"
    },
    dark: {
      heading: "#f3f5fa",
      text: "#e1e6f0",
      muted: "#a6b1c7",
      surface: "#252b39",
      border: "#394154",
      grid: "#2e3546",
      success: "#58cc99",
      danger: "#e67c84",
      violet: "#b69bec"
    }
  };
  var autoThemeCharts = /* @__PURE__ */ new WeakMap();
  var autoThemeObserver = null;
  function currentChartTheme(theme) {
    if (theme === "light") return "light";
    if ((theme != null ? theme : "auto") === "auto") {
      return isDarkTheme() ? "dark" : "light";
    }
    return "dark";
  }
  function observeAutomaticChartThemes() {
    if (autoThemeObserver || typeof document === "undefined" || typeof MutationObserver === "undefined") return;
    autoThemeObserver = new MutationObserver(() => {
      document.querySelectorAll("[data-cm-chart-root]").forEach((root) => {
        const entry = autoThemeCharts.get(root);
        if (!root._cmChartInstance || !entry) return;
        initChart(root, entry.config, entry.rows);
      });
    });
    autoThemeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "class"] });
  }
  function chartRowsHaveData(rows) {
    if (!Array.isArray(rows) || !rows.length) return false;
    return rows.some(function(row) {
      if (!row || typeof row !== "object") return false;
      return Object.keys(row).some(function(key) {
        if (key === "name" || key === "label" || key === "color") return false;
        var n = readNumber(row[key]);
        return n !== null && n !== 0;
      });
    });
  }
  function setChartEmptyState(wrap, isEmpty) {
    var _a, _b;
    if (!wrap) return;
    var plates = wrap.querySelectorAll("[data-cm-chart-empty]");
    var roots = wrap.querySelectorAll("[data-cm-chart-root]");
    if (!plates.length && ((_a = wrap.matches) == null ? void 0 : _a.call(wrap, "[data-cm-chart-empty]"))) {
      plates = [wrap];
    }
    if (!roots.length && ((_b = wrap.matches) == null ? void 0 : _b.call(wrap, "[data-cm-chart-root]"))) {
      roots = [wrap];
    }
    plates.forEach((plate) => {
      if (!plate.textContent.trim()) {
        plate.textContent = i18n.t("chart.empty", "Data not loaded");
      }
      plate.classList.toggle("is-hidden", !isEmpty);
      plate.hidden = !isEmpty;
      plate.style.display = isEmpty ? "" : "none";
    });
    roots.forEach((root) => {
      root.classList.toggle("is-hidden", isEmpty);
      root.hidden = isEmpty;
      root.style.visibility = isEmpty ? "hidden" : "";
    });
    if (isEmpty) {
      const firstRoot = roots[0];
      var inst = wrap._cmChartInstance || firstRoot && firstRoot._cmChartInstance;
      if (inst) {
        try {
          inst.dispose();
        } catch (e) {
        }
      }
      wrap._cmChartInstance = null;
      roots.forEach((root) => {
        root._cmChartInstance = null;
      });
      delete wrap.dataset.cmChartReady;
    }
  }
  function packagesTooltip(params, dataRows) {
    var _a, _b, _c, _d, _e, _f, _g, _h;
    const pkg = dataRows[(_b = (_a = params[0]) == null ? void 0 : _a.dataIndex) != null ? _b : -1];
    if (!pkg || !params[0]) return escapeHtml((_c = params[0]) == null ? void 0 : _c.name);
    const included = i18n.t("chart.packages.included", "Included");
    const rejected = i18n.t("chart.packages.rejected", "Rejected");
    const tariff = i18n.t("chart.packages.tariff", "Tariff");
    const lossLabel = i18n.t("chart.packages.loss", "Loss");
    let tip = "<b>" + escapeHtml(params[0].name) + "</b><br/>" + included + ': <span style="color:var(--cm-success);font-weight:700;">' + escapeHtml((_d = pkg.included) != null ? _d : 0) + "</span><br/>" + rejected + ': <span style="color:var(--cm-danger);font-weight:700;">' + escapeHtml((_e = pkg.rejected) != null ? _e : 0) + "</span><br/>" + tariff + ": " + escapeHtml((_g = (_f = pkg.tariff_fmt) != null ? _f : pkg.tariff) != null ? _g : 0);
    const loss = readNumber(pkg.rejected_tariff);
    if (loss !== null && loss > 0) {
      tip += "<br/>" + lossLabel + ': <span style="color:var(--cm-danger);font-weight:700;">\u2212' + escapeHtml((_h = pkg.rejected_tariff_fmt) != null ? _h : pkg.rejected_tariff) + "</span>";
    }
    return tip;
  }
  function buildPieOption(config2, resolved, bind, chartType, palette, isNarrow) {
    var _a;
    const data = resolved.slices.map((slice) => {
      const item = {
        name: slice.label,
        value: slice.value
      };
      if (slice.color) item.itemStyle = { color: slice.color };
      return item;
    });
    const total = data.reduce((sum, item) => sum + (item.value || 0), 0);
    const overlay = (_a = resolved.overlay) != null ? _a : config2.overlay;
    const textColor = palette.text;
    const mutedColor = palette.muted;
    const surfaceColor = palette.surface;
    const title = config2.title ? { text: config2.title, left: 12, top: 8, textStyle: { color: mutedColor, fontSize: 12, fontWeight: "600" } } : void 0;
    if (bind.pieVariant === "center-total") {
      const overlayColor = overlay ? overlay.tone === "purple" ? palette.violet : overlay.tone === "red" ? palette.danger : overlay.tone === "green" ? palette.success : palette.muted : palette.heading;
      const centerValue = overlay ? overlay.value : String(total);
      const centerLabel = overlay ? overlay.title : "";
      return {
        backgroundColor: "transparent",
        title,
        tooltip: {
          trigger: "item",
          backgroundColor: palette.surface,
          borderColor: palette.border,
          textStyle: { color: textColor, fontSize: 11 },
          confine: true,
          formatter: (params) => `${escapeHtml(params.name)}: ${escapeHtml(params.value)} (${params.percent.toFixed(1)}%)`
        },
        graphic: [
          ...centerLabel ? [{
            type: "text",
            left: "center",
            top: "42%",
            style: { text: centerLabel, fill: mutedColor, fontSize: 10, textAlign: "center" }
          }] : [],
          {
            type: "text",
            left: "center",
            top: centerLabel ? "50%" : "center",
            style: { text: centerValue, fill: overlayColor, fontSize: 19, fontWeight: "bold", textAlign: "center" }
          }
        ],
        series: [
          {
            type: "pie",
            radius: ["53%", "88%"],
            center: ["50%", "50%"],
            itemStyle: { borderColor: surfaceColor, borderWidth: 2 },
            data,
            label: {
              show: true,
              position: "inner",
              formatter: "{d}%",
              color: "#ffffff",
              fontSize: 11,
              fontWeight: "bold"
            },
            labelLine: { show: false },
            emphasis: { itemStyle: { shadowBlur: 6, shadowColor: "rgba(0,0,0,0.3)" } },
            animationType: "scale",
            animationEasing: "elasticOut"
          }
        ]
      };
    }
    const pieSeries = {
      type: "pie",
      radius: chartType === "donut" ? ["48%", "70%"] : "65%",
      center: ["50%", "48%"],
      avoidLabelOverlap: true,
      itemStyle: { borderRadius: 4, borderColor: surfaceColor, borderWidth: 2 },
      labelLine: { show: !isNarrow },
      data,
      label: {
        show: !isNarrow,
        position: "outside",
        formatter: "{b}",
        fontSize: 11,
        fontWeight: "normal",
        lineHeight: 14,
        color: textColor
      }
    };
    if (overlay) {
      const tone = overlay.tone === "green" ? palette.success : overlay.tone === "red" ? palette.danger : palette.muted;
      pieSeries.label = {
        show: true,
        position: "center",
        formatter: () => `${overlay.title}

${overlay.value}`,
        fontSize: 14,
        fontWeight: "bold",
        lineHeight: 18,
        color: tone
      };
    }
    return {
      backgroundColor: "transparent",
      title,
      tooltip: {
        trigger: "item",
        formatter: "{b}: <b>{c}</b> ({d}%)",
        backgroundColor: palette.surface,
        borderColor: palette.border,
        textStyle: { color: textColor }
      },
      legend: { bottom: "0%", left: "center", textStyle: { color: mutedColor, fontSize: 11 } },
      series: [pieSeries]
    };
  }
  function axisValueFormatter(format, symbol) {
    const fmt = format != null ? format : "number";
    const localized = (value) => value.toLocaleString(uiLocale());
    if (fmt === "percent") {
      return (value) => `${localized(value)}%`;
    }
    if (fmt === "symbol") {
      const tail = symbol != null ? symbol : "";
      return (value) => `${localized(value)}${tail}`;
    }
    return localized;
  }
  function buildBarOptionFromResolved(config2, resolved, bind, chartType, palette, dataRows) {
    var _a;
    const seriesDefs = (_a = bind.series) != null ? _a : [];
    const isArea = chartType === "area";
    const defaultType = chartType === "line" || isArea ? "line" : "bar";
    const horizontal = bind.orientation === "horizontal";
    const stacked = bind.stacked === true;
    const categories = resolved.categories;
    const title = config2.title ? { text: config2.title, left: 12, top: 8, textStyle: { color: palette.heading, fontSize: 12, fontWeight: "600" } } : void 0;
    const titleOffset = config2.title ? 24 : 0;
    const valueAxisLabel = {
      formatter: axisValueFormatter(bind.yAxisFormat, bind.yAxisSymbol),
      color: palette.muted,
      fontSize: 10
    };
    const series = resolved.series.map((point, idx) => {
      var _a2, _b, _c;
      const seriesDef = (_a2 = seriesDefs[idx]) != null ? _a2 : {};
      const type = (_b = seriesDef.seriesType) != null ? _b : defaultType;
      const color = (_c = point.color) != null ? _c : seriesDef.color;
      const payload = {
        name: point.name,
        type,
        data: point.values
      };
      if (stacked) payload.stack = "total";
      if (type === "bar") {
        const radius = horizontal ? [0, 3, 3, 0] : [2, 2, 0, 0];
        if (stacked && idx === resolved.series.length - 1) {
          payload.itemStyle = { color, borderRadius: radius };
        } else {
          payload.itemStyle = { color, borderRadius: stacked ? 0 : radius };
        }
      } else {
        payload.symbol = "circle";
        payload.symbolSize = 6;
        var themePrimary = (typeof getComputedStyle === "function" && typeof document !== "undefined" && document.documentElement)
          ? (getComputedStyle(document.documentElement).getPropertyValue("--cm-primary") || "").trim()
          : "";
        var resolvedColor = color != null ? color : (themePrimary || "#3b82f6");
        payload.lineStyle = { width: 2, color: resolvedColor };
        payload.itemStyle = { color: resolvedColor };
        if (isArea) payload.areaStyle = { opacity: 0.18 };
      }
      return payload;
    });
    const tooltip = { trigger: "axis", axisPointer: { type: "shadow" } };
    if (bind.tooltipKind === "packages") {
      tooltip.formatter = (params) => packagesTooltip(params, dataRows);
    }
    if (horizontal) {
      return {
        backgroundColor: "transparent",
        title,
        tooltip,
        legend: { top: titleOffset, textStyle: { color: palette.muted, fontSize: 11 } },
        grid: { left: 10, right: 30, top: 30 + titleOffset, bottom: 5, containLabel: true },
        xAxis: {
          type: "value",
          axisLabel: valueAxisLabel,
          splitLine: { lineStyle: { color: palette.grid } }
        },
        yAxis: {
          type: "category",
          data: categories,
          axisLabel: {
            color: palette.muted,
            fontSize: 10,
            width: 200,
            overflow: "truncate",
            ellipsis: "\u2026"
          },
          axisLine: { lineStyle: { color: palette.border } }
        },
        series
      };
    }
    return {
      backgroundColor: "transparent",
      title,
      tooltip,
      legend: { top: 8 + titleOffset, textStyle: { color: palette.muted, fontSize: 11 } },
      grid: { left: "2%", right: "2%", top: 36 + titleOffset, bottom: "15%", containLabel: true },
      xAxis: {
        type: "category",
        data: categories,
        axisLabel: {
          rotate: 30,
          fontSize: 10,
          color: palette.muted,
          interval: 0,
          width: 90,
          overflow: "truncate"
        },
        axisLine: { lineStyle: { color: palette.border } }
      },
      yAxis: {
        type: "value",
        axisLabel: valueAxisLabel,
        splitLine: { lineStyle: { color: palette.grid } }
      },
      series
    };
  }
  function buildEchartsOption(config2, rows, isNarrow = false) {
    var _a;
    const bind = (_a = config2.bind) != null ? _a : {};
    const chartType = config2.chartType;
    const theme = currentChartTheme(config2.echartsTheme);
    const palette = CHART_PALETTES[theme];
    const resolved = resolveChartDataFromRuntime(config2, rows);
    if (chartType === "pie" || chartType === "donut") {
      return buildPieOption(config2, resolved, bind, chartType, palette, isNarrow);
    }
    return buildBarOptionFromResolved(config2, resolved, bind, chartType, palette, rows);
  }
  function initChart(root, config2, rows) {
    var _a;
    if (!root) return null;
    var wrap = root.closest("[data-cm-chart-config], .cm-chart-wrap") || root.parentElement;
    var rowList = Array.isArray(rows) ? rows : [];
    if (!chartRowsHaveData(rowList)) {
      setChartEmptyState(wrap, true);
      return null;
    }
    setChartEmptyState(wrap, false);
    if (typeof window.echarts === "undefined") return null;
    const chartRoot = root;
    if (chartRoot._cmChartInstance) {
      try {
        chartRoot._cmChartInstance.dispose();
      } catch (e) {
      }
      chartRoot._cmChartInstance = null;
    }
    const theme = currentChartTheme(config2.echartsTheme);
    chartRoot._cmChartInstance = null;
    const isNarrow = chartRoot.clientWidth < 420;
    const themeName = (_a = config2.echartsTheme) != null ? _a : "auto";
    const initTheme = themeName === "auto" ? theme === "dark" ? "dark" : void 0 : themeName;
    const chart = window.echarts.init(root, initTheme);
    chart.setOption(buildEchartsOption(config2, rowList, isNarrow), true);
    chartRoot._cmChartInstance = chart;
    if (themeName === "auto") {
      autoThemeCharts.set(chartRoot, { config: config2, rows: rowList });
      observeAutomaticChartThemes();
    } else {
      autoThemeCharts.delete(chartRoot);
    }
    if (wrap) wrap._cmChartInstance = chart;
    return chart;
  }
  function refreshChartWrap(wrap, config2, rows) {
    var _a;
    if (!wrap) return null;
    if (!(wrap instanceof HTMLElement)) return null;
    const chartRoot = (_a = wrap.querySelector("[data-cm-chart-root]")) != null ? _a : wrap;
    const rowList = Array.isArray(rows) ? rows : [];
    wrap.dataset.cmChartRows = JSON.stringify(rowList);
    if (!chartRowsHaveData(rowList)) {
      setChartEmptyState(wrap, true);
      return null;
    }
    const runtimeConfig = Object.assign({}, config2, {
      bind: Object.assign({}, config2.bind || {}, { rows: rowList })
    });
    const instance = initChart(chartRoot, runtimeConfig, rowList);
    if (!instance) return null;
    wrap.dataset.cmChartReady = "1";
    wrap._cmChartInstance = instance;
    return instance;
  }
  function initAllCharts(scope) {
    const root = scope != null ? scope : document;
    root.querySelectorAll("[data-cm-chart-config]").forEach((node) => {
      var _a, _b, _c, _d, _e, _f;
      if (node.dataset.cmChartInteractive) return;
      if (node.dataset.cmChartReady && node._cmChartInstance) {
        (_a = node._cmChartInstance) == null ? void 0 : _a.resize();
        return;
      }
      if (node.dataset.cmChartReady) return;
      const config2 = JSON.parse((_b = node.dataset.cmChartConfig) != null ? _b : "{}");
      if (config2.dataSource === "grid_filtered") return;
      const rows = node.hasAttribute("data-cm-chart-rows") ? JSON.parse((_c = node.dataset.cmChartRows) != null ? _c : "[]") : (_e = (_d = config2.bind) == null ? void 0 : _d.rows) != null ? _e : [];
      const chartRoot = (_f = node.querySelector("[data-cm-chart-root]")) != null ? _f : node;
      const instance = initChart(chartRoot, config2, rows);
      if (!instance) return;
      node.dataset.cmChartReady = "1";
      node._cmChartInstance = instance;
      if (typeof ResizeObserver !== "undefined") {
        let narrow = chartRoot.clientWidth < 420;
        const ro = new ResizeObserver(() => {
          const activeInstance = chartRoot._cmChartInstance;
          activeInstance == null ? void 0 : activeInstance.resize();
          const nextNarrow = chartRoot.clientWidth < 420;
          if (nextNarrow !== narrow) {
            narrow = nextNarrow;
            activeInstance == null ? void 0 : activeInstance.setOption(buildEchartsOption(config2, rows, narrow), true);
          }
        });
        ro.observe(chartRoot);
      }
      if (!window.__cmChartResizeAttached) {
        window.__cmChartResizeAttached = true;
        window.addEventListener("resize", () => {
          document.querySelectorAll("[data-cm-chart-ready='1']").forEach((el) => {
            var _a2;
            (_a2 = el._cmChartInstance) == null ? void 0 : _a2.resize();
          });
        });
      }
    });
  }
  var Charts = {
    buildEchartsOption,
    initChart,
    refreshChartWrap,
    initAllCharts,
    resolveChartData: resolveChartDataFromRuntime
  };

  // src/grid-view/charts-bridge.ts
  var chartsApi = null;
  function applyToGridView(api) {
    const gv = window.GridView;
    if (!gv) return;
    gv.Charts = api;
    gv.initChart = api.initChart.bind(api);
    gv.refreshChartWrap = api.refreshChartWrap.bind(api);
    gv.initAllCharts = api.initAllCharts.bind(api);
    gv.buildEchartsOption = api.buildEchartsOption.bind(api);
    gv._chartsApiReady = true;
  }
  function installChartsApi(api) {
    chartsApi = api;
    applyToGridView(api);
  }

  // src/charts-boot.ts
  installChartsApi(Charts);
})();
