"use strict";
const screen = document.querySelector("#screen");
const notice = document.querySelector("#notice");
const state = {
  run: null,
  parent: null,
  portfolio: null,
  filingWatch: null,
  runs: [],
  instruments: [{ symbol: "INFY", name: "Infosys", sector: "Information technology", fixture_available: true }],
  selectedSymbol: "INFY",
  busy: true,
  page: "research",
  pendingEvidence: null,
};
const companyFor = (symbol) =>
  state.instruments.find((row) => row.symbol === (symbol || "INFY")) ||
  { symbol, name: symbol };
const fmtTime = (value) => {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  return Number.isNaN(+date)
    ? String(value)
    : new Intl.DateTimeFormat("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
        timeZone: "Asia/Kolkata",
      }).format(date) + " IST";
};
const label = (value) => String(value ?? "").replaceAll("_", " ");
const modeLabel = { live: "Live research", fixture: "Synthetic demo", replay: "Comparison", hypothetical: "Scenario" };
const pct = (n) =>
  Number.isFinite(n)
    ? new Intl.NumberFormat("en-IN", {
        style: "percent",
        maximumFractionDigits: 1,
      }).format(n)
    : "Unavailable";
const inr = (n) =>
  Number.isFinite(n)
    ? new Intl.NumberFormat("en-IN", {
        style: "currency",
        currency: "INR",
        maximumFractionDigits: 2,
      }).format(n)
    : "Unavailable";
const filingAmount = (value, unit, readable = false) => {
  if (value == null || !Number.isFinite(Number(value))) return "Outside the scenario range";
  const n = Number(value);
  const format = (amount) => amount.toLocaleString("en-IN", { maximumFractionDigits: 2 });
  if (readable && unit === "INR" && Math.abs(n) >= 10_000_000) return `₹${format(n / 10_000_000)} crore`;
  if (readable && /^INR(?: |$)/.test(unit)) return `₹${format(n)}${unit.slice(3)}`;
  if (readable && unit === "USD" && Math.abs(n) >= 1_000_000) return `US$${format(n / 1_000_000)} million`;
  return `${format(n)} ${unit}`;
};
const arr = (x) => (Array.isArray(x) ? x : []);
function el(tag, cls, ...children) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  node.append(
    ...children.flat(Infinity).filter((x) => x !== null && x !== undefined),
  );
  return node;
}
const p = (text) => el("p", "", text);
const small = (text) => el("p", "small", text);
const tag = (text, warn = false) =>
  el("span", "tag" + (warn ? " warn" : ""), label(text));
const section = (title, extra) =>
  el("div", "section-title", el("h2", "", title), extra);
const panel = (...nodes) => el("article", "panel", ...nodes);
function button(title, fn, primary = false) {
  const b = el("button", primary ? "primary" : "", title);
  b.type = "button";
  b.disabled = state.busy;
  b.addEventListener("click", fn);
  return b;
}
function link(title, href, cls = "") {
  const a = el("a", cls, title);
  a.href = href;
  return a;
}
function noticeText(text) {
  notice.replaceChildren(...(text ? [el("div", "notice-text", text)] : []));
}
const requestErrors = {
  unsupported_instrument: "This server does not support that company in the selected mode. Choose another company or refresh the page.",
  baseline_unavailable: "Open a completed research report before comparing evidence.",
  unknown_evidence_id: "Choose an evidence record from the saved report.",
  session_required: "Your workspace session ended. Reload to open the desk again.",
  not_found: "This report is no longer in your workspace. Open another saved report.",
  invalid_pdf: "Choose a PDF file under 1 MiB and try again.",
  input_too_large: "Shorten the text or choose a smaller file.",
  public_https_url_required: "Enter a public HTTPS source URL.",
  ip_literal_prohibited: "Enter a public publisher URL with a domain name.",
  capacity_reached: "The desk is handling other runs. Wait a moment and try again.",
  daily_run_limit: "This workspace has reached its daily run limit.",
  invalid_input: "Check the input and try again.",
};
async function request(path, body, background = false) {
  const options = {
    headers: { Accept: "application/json" },
    credentials: "same-origin",
  };
  if (body)
    Object.assign(options, {
      method: "POST",
      headers: { ...options.headers, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  if (background) options.headers.Prefer = "respond-async";
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("The desk could not be reached. Check the connection and try again.");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const message = Object.hasOwn(requestErrors, data?.error) ? requestErrors[data.error] :
      "The desk could not finish that request. Try again in a moment.";
    const error = new Error(message);
    error.status = res.status;
    throw error;
  }
  if (!data || typeof data !== "object")
    throw new Error("The desk returned an unreadable response.");
  return data;
}
async function busy(message, fn, resultSelector) {
  if (state.busy) return;
  state.busy = true;
  screen
    .querySelectorAll("button, select, input, textarea")
    .forEach((n) => (n.disabled = true));
  noticeText(message);
  notice.dataset.working = "";
  screen.setAttribute("aria-busy", "true");
  let completed = false;
  try {
    await fn();
    if (state.page === "portfolio" && !state.portfolio && !state.filingWatch) await fetchPortfolio();
    completed = true;
    noticeText("");
  } catch (e) {
    noticeText(e.message || "Request failed.");
  } finally {
    const active = document.activeElement;
    const needsFocus = active === document.body || screen.contains(active) || notice.contains(active);
    state.busy = false;
    delete notice.dataset.working;
    screen.removeAttribute("aria-busy");
    render();
    if (needsFocus) {
      const target = completed && resultSelector && screen.querySelector(resultSelector);
      (target || (!completed && notice) || workspace).focus();
    }
  }
}
function viewLink(title, page, primary = false) {
  return link(title, "#" + page, "button" + (primary ? " primary" : ""));
}
async function loadRun(run) {
  if (!run?.id)
    throw new Error("The desk returned a run without an identifier.");
  sessionStorage.setItem("pramaan.run", run.id);
  if (["queued", "running"].includes(run.status)) {
    const path = "/api/runs/" + encodeURIComponent(run.id);
    const status = el("span");
    const cancel = el("button", "", "Cancel run");
    cancel.type = "button";
    cancel.onclick = async () => {
      cancel.disabled = true;
      try {
        await request(path + "/cancel", {});
      } catch (error) {
        status.textContent = error.message;
        cancel.disabled = false;
      }
    };
    notice.replaceChildren(el("div", "notice-text", status, " ", cancel));
    while (["queued", "running"].includes(run.status)) {
      const stage = arr(run.stages).at(-1)?.stage;
      const message = stage === "snapshot_frozen" ? "Analyzing the saved evidence…"
        : run.status === "running" ? "Collecting evidence…" : "Waiting for the research worker…";
      if (status.textContent !== message) status.textContent = message;
      await new Promise(resolve => setTimeout(resolve, 700));
      run = await request(path);
    }
    noticeText("");
  }
  state.run = run;
  state.selectedSymbol = run.symbol || "INFY";
  state.parent = null;
  state.portfolio = null;
  state.filingWatch = null;
  state.runs = [run, ...state.runs.filter((x) => x.id !== run.id)].slice(0, 25);
  const [forecasts, parent] = await Promise.allSettled([
    run.result?.forecast?.event_id ? request("/api/forecasts?event=" + encodeURIComponent(run.result.forecast.event_id)) : null,
    run.parent_id ? request("/api/runs/" + encodeURIComponent(run.parent_id)) : null,
  ]);
  state.forecasts = forecasts.status === "fulfilled" ? forecasts.value : null;
  state.parent = parent.status === "fulfilled" ? parent.value : null;
}
function startRun(mode) {
  if (mode === "fixture" && companyFor(state.selectedSymbol).fixture_available === false) return;
  busy(
    "Collecting " +
      (mode === "live" ? "live sources" : "the fixture snapshot") +
      " and running the desk…",
    async () => {
      await loadRun(await request("/api/runs", { mode, symbol: state.selectedSymbol }, true));
      location.hash = "research";
    },
  );
}
function runTag() {
  const r = state.run;
  if (!r) return null;
  const mode = modeLabel[r.mode] || label(r.mode);
  return tag(r.origin_mode === "fixture" && r.mode !== "fixture" ? `${mode} from demo` : mode, r.mode !== "live");
}
function heading(name, sub, actions) {
  return el(
    "div",
    "title-row",
    el("div", "page-title", el("h1", "", name), sub),
    actions,
  );
}
function runMeta() {
  const r = state.run;
  return r
    ? el(
        "div",
        "meta",
        runTag(),
        r.status !== "succeeded" ? el("span", "", r.status === "degraded"
          ? (r.result?.filing_outlook ? "Filing research ready" : "Partial coverage") : label(r.status)) : null,
        r.knowledge_cutoff
          ? el("span", "", (r.parent_id ? "Baseline cutoff " : "Evidence cutoff ") + fmtTime(r.knowledge_cutoff))
          : null,
        r.delta_cutoff ? el("span", "", "New evidence through " + fmtTime(r.delta_cutoff)) : null,
      )
    : null;
}
function evidenceLinks(ids) {
  const links = el("div", "links");
  for (const id of arr(ids)) {
    const item = arr(state.run?.items).find((x) => x.id === id);
    if (!item) continue;
    links.append(
      button(item.period_end && item.metric ? `${label(item.metric)} · ${item.period_end}` : item.title || id, () => {
        if (state.page === "research") {
          showEvidence(id);
        } else {
          state.pendingEvidence = id;
          location.hash = "research";
        }
      }),
    );
  }
  return links;
}
function showEvidence(id) {
  const node = Array.from(screen.querySelectorAll(".evidence")).find(
    (n) => n.dataset.itemId === id,
  );
  if (node) {
    node.open = true;
    node.scrollIntoView({ block: "center", behavior: window.matchMedia?.("(prefers-reduced-motion: no-preference)").matches ? "smooth" : "instant" });
    node.querySelector("summary").focus({ preventScroll: true });
  }
}
function evidenceItem(item) {
  const node = el("details", "evidence");
  node.dataset.itemId = item.id;
  const detail = el(
    "div",
    "detail",
    el(
      "div",
      "meta",
      tag(item.kind),
      item.fixture ? tag("synthetic fixture", true) : null,
      fmtTime(item.observed_at),
    ),
    el("blockquote", "", item.text || "No passage available."),
    small(item.locator || "Locator unavailable."),
    item.source_excerpt
      ? audit(
          "Original source record",
          el("blockquote", "", item.source_excerpt),
        )
      : null,
    item.published_at
      ? small("First published · " + fmtTime(item.published_at))
      : null,
    item.retrieved_at
      ? small("Retrieved · " + fmtTime(item.retrieved_at))
      : null,
    item.attribution
      ? small((item.publisher ? item.publisher + " · " : "") + item.attribution)
      : null,
    item.coverage ? small(item.coverage) : null,
    item.distribution_locator ? small(item.distribution_locator) : null,
  );
  for (const [title, href] of [["Open source", item.url], ["Retrieved data", item.distribution_url],
                               ["Source licence", item.licence_url]]) {
    try {
      const url = new URL(href);
      if (["https:", "http:"].includes(url.protocol)) {
        const a = link(title, url.href);
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.setAttribute("aria-label", `${title} for ${item.title || "evidence record"} (opens in a new tab)`);
        detail.append(a);
      }
    } catch {}
  }
  node.append(el("summary", "", el("span", "", item.title || "Evidence record"),
    item.period_end ? el("span", "source-date", item.period_end) : null), detail);
  return node;
}
function audit(title, ...nodes) {
  return el(
    "details",
    "audit",
    el("summary", "", title),
    el("div", "detail", ...nodes),
  );
}
function valueNode(v) {
  if (v === null || v === undefined) return "Unavailable";
  if (Array.isArray(v))
    return v.length
      ? el(
          "ul",
          "",
          v.map((x) => el("li", "", valueNode(x))),
        )
      : "None recorded";
  if (typeof v === "object") {
    const d = el("dl", "kv");
    for (const [k, x] of Object.entries(v))
      d.append(el("dt", "", label(k)), el("dd", "", valueNode(x)));
    return d;
  }
  return String(v);
}
function historySelect() {
  if (!state.runs.length) return null;
  const sel = el("select");
  sel.setAttribute("aria-label", "Open a saved run");
  const prompt = el("option", "", "Saved runs");
  prompt.value = "";
  sel.append(prompt);
  for (const r of state.runs) {
    const op = el(
      "option",
      "",
      `${r.symbol || "INFY"} — ${modeLabel[r.mode] || label(r.mode)}, ${fmtTime(r.created_at)}`,
    );
    op.value = r.id;
    sel.append(op);
  }
  sel.onchange = () => {
    if (sel.value)
      busy("Opening saved run…", async () =>
        loadRun(await request("/api/runs/" + encodeURIComponent(sel.value))),
      );
  };
  return sel;
}
function companyDirectory() {
  const search = el("input", "company-search");
  search.type = "search";
  search.placeholder = "Name, symbol or sector";
  search.setAttribute("aria-label", "Search companies");
  const list = el("ul", "company-list");
  const count = el("p", "small directory-count");
  count.setAttribute("role", "status");
  function filter() {
    const query = search.value.toLowerCase().trim();
    const matches = state.instruments.filter((item) =>
      [item.name, item.symbol, item.sector].some((field) => field?.toLowerCase().includes(query)));
    count.textContent = `${matches.length} ${matches.length === 1 ? "company" : "companies"}`;
    list.replaceChildren(...matches.map((item) => {
      const entry = button("", () => {
        state.selectedSymbol = item.symbol;
        startRun("live");
      });
      entry.className = "company-entry";
      entry.append(el("span", "ticker", item.symbol), el("strong", "", item.name),
        el("span", "company-sector", item.sector), el("span", "company-coverage", item.coverage?.[0] || ""));
      return el("li", "", entry);
    }));
  }
  search.addEventListener("input", filter);
  filter();
  return el("section", "directory", el("div", "section-title", el("h2", "", "Browse companies"), search), list, count);
}
function annualChart(rows, formatValue, formatAxis, axisUnit, onSelect) {
  const extent = Math.max(...rows.map(row => Math.abs(row.value)), 1);
  const order = 10 ** Math.floor(Math.log10(extent / 5));
  const step = [1, 2, 2.5, 5, 10].find(size => size * order >= extent / 5) * order;
  const min = Math.floor(Math.min(0, ...rows.map(row => row.value)) / step) * step;
  const max = Math.ceil(Math.max(step, ...rows.map(row => row.value)) / step) * step;
  const y = value => (max - value) * 100 / (max - min);
  const tickCount = Math.round((max - min) / step) + 1;
  const ticks = Array.from({length: tickCount}, (_, ix) => max - ix * step);
  const selectedYear = el("span", "chart-caption");
  const selectedValue = el("strong");
  const selection = el("div", "chart-selection", selectedYear, selectedValue);
  selection.setAttribute("aria-live", "polite");
  const columns = rows.map(row => {
    const tick = el("span", "chart-period", row.label);
    const bar = el("span", "chart-bar");
    const target = el("button", "chart-column");
    target.type = "button";
    target.disabled = state.busy;
    target.setAttribute("aria-label", row.label + ", " + formatValue(row.value) +
      (row.estimate ? ", estimate" : ", reported"));
    const top = Math.min(y(row.value), y(0));
    bar.style.setProperty("--bar-top", top + "%");
    bar.style.setProperty("--bar-height", Math.abs(y(row.value) - y(0)) + "%");
    if (row.estimate) target.classList.add("chart-estimate");
    target.append(el("span", "chart-area", bar), tick);
    return target;
  });
  function select(index) {
    const row = rows[index];
    selectedYear.textContent = row.label + (row.estimate ? " · Estimate" : " · Reported");
    selectedValue.textContent = formatValue(row.value);
    columns.forEach((target, ix) => target.setAttribute("aria-pressed", String(ix === index)));
    onSelect?.(row, index);
  }
  columns.forEach((target, index) => {
    target.addEventListener("click", () => select(index));
    target.addEventListener("focus", () => select(index));
    target.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse" && !target.disabled) select(index);
    });
  });
  select(rows.length - 1);
  const axis = el("div", "chart-axis", ticks.map(value => {
    const tick = el("span", value === 0 ? "zero" : "", formatAxis(value));
    tick.style.setProperty("--tick-y", y(value) + "%");
    return tick;
  }));
  axis.setAttribute("aria-hidden", "true");
  const plot = el("div", "chart-plot", axis, el("div", "chart-columns", columns));
  const figure = el("figure", "annual-chart", selection, el("figcaption", "chart-unit", axisUnit), plot);
  return figure;
}

const filingNumber = new Intl.NumberFormat("en-US", {maximumFractionDigits: 2});
// Infosys FY2026 Form 20-F. Figures shown as comparative, consolidated USD millions.
const featuredFiling = {
  url: "https://www.sec.gov/Archives/edgar/data/1067491/000119312526270520/infy-20260331.htm",
  metrics: [
    {name: "Revenue", values: [18562, 19277, 20158]},
    {name: "Operating cash flow", values: [3148, 4351, 4039]},
  ],
};

function featuredChart() {
  const plot = el("div", "featured-plot");
  const form = el("div", "chart-controls");
  form.setAttribute("role", "group");
  form.setAttribute("aria-label", "Filing metric");
  const delta = el("span", "chart-delta");
  function show(selected) {
    const {values} = featuredFiling.metrics[selected];
    const rows = values.map((value, ix) => ({label: "FY" + (2024 + ix), value}));
    Array.from(form.children).forEach((control, ix) =>
      control.setAttribute("aria-pressed", String(ix === selected)));
    plot.replaceChildren(annualChart(rows, value => "US$" + filingNumber.format(value) + "m",
      value => filingNumber.format(value / 1000), "US$ billions", (_, ix) => {
        const change = ix ? values[ix] / values[ix - 1] - 1 : null;
        delta.textContent = change === null ? "First year shown" :
          (change >= 0 ? "+" : "−") + pct(Math.abs(change)) + " year over year";
      }));
  }
  form.append(...featuredFiling.metrics.map(({name}, ix) => button(name, () => show(ix))));
  const source = link("FY2026 Form 20-F ↗", featuredFiling.url);
  source.target = "_blank";
  source.rel = "noopener noreferrer";
  source.setAttribute("aria-label", "Infosys FY2026 Form 20-F (opens in a new tab)");
  show(0);
  return el("section", "featured-filing",
    el("div", "featured-heading", el("h2", "", "Infosys financials"), el("span", "featured-ticker", "NSE · INFY")),
    form, plot, el("div", "chart-foot", delta, source));
}

function filingPlot(outlook) {
  const rows = [
    {date: outlook.prior_end, value: outlook.prior_value},
    {date: outlook.reference_end, value: outlook.latest_value},
    {date: outlook.target_end, value: outlook.projected_value, estimate: true},
  ].filter(row => row.date && row.value != null && Number.isFinite(Number(row.value)))
    .map(row => ({...row, value: Number(row.value), label: "FY" + row.date.slice(0, 4) + (row.estimate ? " est." : "")}));
  if (!rows.length) return null;
  const peak = Math.max(...rows.map(row => Math.abs(row.value)));
  const unit = outlook.unit;
  const scale = ["USD", "INR"].includes(unit) &&
    [[1e9, "billions"], [1e6, "millions"], [1e3, "thousands"]].find(([factor]) => peak >= factor);
  const compact = new Intl.NumberFormat("en-IN", {notation: "compact", maximumFractionDigits: 2});
  return annualChart(rows, n => filingAmount(n, unit, true),
    n => scale ? filingNumber.format(n / scale[0]) : compact.format(n),
    scale ? unit + " " + scale[1] : unit);
}
function outlookCard(outlook, canOpenWatchlist) {
  if (!outlook) return el("article", "forecast filing-outlook",
    el("h2", "", "Annual filing outlook"), p("This report needs two comparable annual figures. Refresh research to check the latest statements."));
  const past = outlook.historical_check;
  return el("article", "forecast filing-outlook",
    el("h2", "", "Annual filing outlook"),
    el("p", "outlook-metric", outlook.metric_label),
    el("div", "prob", filingAmount(outlook.projected_value, outlook.unit, true)),
    small(`Estimate for the year ending ${outlook.target_end}`),
    filingPlot(outlook),
    small(outlook.scenario_applied ? `Scenario assumes ${pct(outlook.applied_growth)} annual growth.` :
      `Assumes the last annual change of ${pct(outlook.historical_growth)} repeats.`),
    outlook.years > 1 ? small(`The latest covered filing is ${outlook.years} fiscal years before the target.`) : null,
    evidenceLinks(outlook.evidence_ids),
    audit("Reproduce filing outlook", valueNode({
      reporting_basis: outlook.basis, prior_filing: outlook.prior_end,
      prior_amount: filingAmount(outlook.prior_value, outlook.unit),
      latest_amount: filingAmount(outlook.latest_value, outlook.unit),
      formula: "Latest amount × (1 + annual growth rate) ^ years to target",
      annual_growth: pct(outlook.applied_growth), years_to_target: outlook.years,
      projected_amount: filingAmount(outlook.projected_value, outlook.unit),
    })),
    past ? audit("Check against a past filing",
      p(`The same calculation estimates ${filingAmount(past.projected_value, outlook.unit, true)} for the year ended ${past.period_end}. The reported figure was ${filingAmount(past.reported_value, outlook.unit, true)}.`),
      small(past.error === 0 ? "The estimate matched the report." : `The estimate was ${pct(Math.abs(past.error))} ${past.error > 0 ? "above" : "below"} the report. This uses published historical figures.`),
      evidenceLinks(past.evidence_ids)) : null,
    canOpenWatchlist ? viewLink("Open filing watchlist", "portfolio") : null);
}
function research() {
  const r = state.run;
  const company = companyFor(r?.symbol || state.selectedSymbol);
  const selectCompany = el("select");
  selectCompany.setAttribute("aria-label", "Company to research");
  const groups = new Map();
  for (const instrument of state.instruments) {
    const option = el("option", "", `${instrument.name} (${instrument.symbol})`);
    option.value = instrument.symbol;
    const sector = instrument.sector || "Companies";
    if (!groups.has(sector)) {
      const group = el("optgroup");
      group.label = sector;
      groups.set(sector, group);
      selectCompany.append(group);
    }
    groups.get(sector).append(option);
  }
  selectCompany.value = state.selectedSymbol;
  selectCompany.disabled = state.busy;
  const demo = button("Run synthetic demo", () => startRun("fixture"));
  const refresh = button(r ? "Refresh research" : "Start research", () => startRun("live"), true);
  const labelActions = () => {
    const instrument = companyFor(state.selectedSymbol);
    const name = instrument.name;
    demo.hidden = instrument.fixture_available === false;
    demo.disabled = state.busy || demo.hidden;
    demo.setAttribute("aria-label", `Run synthetic demo for ${name}`);
    refresh.setAttribute("aria-label", `Refresh live research for ${name}`);
  };
  selectCompany.onchange = () => {
    state.selectedSymbol = selectCompany.value;
    labelActions();
  };
  labelActions();
  demo.classList.add("quiet-button");
  const controls = el("div", "actions research-actions",
    el("label", "company-select", el("span", "field-label", "Company"), selectCompany),
    refresh,
    historySelect(),
    demo,
  );
  if (!r) {
    return [el("section", "research-entry",
      el("div", "entry-content", el("h1", "", "Company research"), controls),
      featuredChart()),
      companyDirectory()];
  }
  const head = [heading(company.name, el("div", "company-context",
    el("div", "issuer-meta", el("span", "ticker", company.symbol), company.sector ? el("span", "small", company.sector) : null),
    runMeta())), controls];
  const res = r.result || {},
    j = res.judge || {},
    f = res.forecast || {},
    risk = res.risk || {};
  const synthetic = r.mode === "fixture" || r.origin_mode === "fixture";
  if (["cancelled", "failed", "timed_out"].includes(r.status)) {
    const message = r.status === "cancelled" ? "Research was cancelled. You can start a new run when ready." :
      "Research stopped before the report was ready. Refresh live research to try again.";
    return [head, panel(p(message))];
  }
  const prob = Number.isFinite(f.p_outperform)
    ? pct(f.p_outperform)
    : "Withheld";
  const track = el("div", "track");
  if (Number.isFinite(f.p_outperform)) {
    const fill = el("span");
    fill.style.width = Math.max(0, Math.min(1, f.p_outperform)) * 100 + "%";
    track.append(fill);
  }
  const forecast = el(
    "article",
    "forecast",
    el("h2", "", synthetic ? "Simulated outlook" : "Market outlook"),
    el("div", "prob", prob),
    p("Chance of outperforming the NIFTY 50"),
    Number.isFinite(f.p_outperform)
      ? small("This estimates how often " + company.name + " would finish ahead of the index across the modeled outcomes. Both prices could fall.")
      : null,
    track,
    small(f.reason || "The forecast is unavailable."),
    synthetic ? small("The demo uses the same invented financials and market assumptions for every company.") : null,
    f.method ? small(label(f.method) + " over 20 sessions") : null,
    Number.isFinite(f.weight_sensitivity?.low) && Number.isFinite(f.weight_sensitivity.high)
      && Number.isFinite(f.weight_sensitivity.max_weight_shift)
      ? small("Assumption sensitivity · Moving up to " +
          new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 }).format(100 * f.weight_sensitivity.max_weight_shift) +
          " percentage points of weight between modeled outcomes gives an outperformance probability of " +
          pct(f.weight_sensitivity.low) + " to " + pct(f.weight_sensitivity.high) + ".")
      : null,
    f.expected_maturity
      ? small("Resolves " + f.expected_maturity + " · " + label(f.validation))
      : null,
  );
  const claims = arr(res.claims).map((c) =>
    el(
      "li",
      "record",
      tag(c.type),
      p(c.text),
      c.calculation
        ? audit("Reproduce calculation", valueNode(c.calculation))
        : null,
      evidenceLinks(c.evidence_ids || [c.evidence_id]),
    ),
  );
  const supported = arr(res.claims);
  const findRecent = (kind) =>
    arr(r.items)
      .filter((i) => i.kind === kind)
      .sort((a, b) => b.observed_at.localeCompare(a.observed_at) ||
        (b.period_end || "").localeCompare(a.period_end || ""))[0];
  const keyClaims = [
    supported.find((c) => c.calculation),
    supported.filter(c => c.calculation?.operating_cash_flow).at(-1),
    supported.filter(c => c.calculation?.current_assets).at(-1),
    ...["filing", "price"].map((kind) =>
      supported.find((c) => c.evidence_id && c.evidence_id === findRecent(kind)?.id),
    ),
  ].filter((claim, i, all) => claim && all.indexOf(claim) === i && !j.thesis?.includes(claim.text)).slice(0, 2);
  const distinctRisk = j.objection && !j.thesis?.includes(j.objection);
  const analysts = arr(res.analysts).map((a) =>
    el("li", "analysis-entry",
      el("h3", "", a.role),
      p(a.position),
      small(a.objection),
      evidenceLinks(a.evidence_ids),
    ),
  );
  const dossier = arr(res.dossier).map((d) =>
    el(
      "li",
      "record",
      el("strong", "", label(d.topic)),
      el("div", "meta", tag(d.status)),
      evidenceLinks(d.evidence_ids),
    ),
  );
  return [
    head,
    res.scenario_premise
      ? el(
          "div",
          "notice-text",
          el("strong", "", "Scenario "), res.scenario_premise,
        )
      : null,
    el(
      "div",
      "split report-lead",
      el("div", "report-stack",
        el("article", "research-summary",
          el("h2", "", "Research summary"),
          el("p", "thesis-text", j.thesis || "A thesis is unavailable for this run."),
          el("dl", "thesis-notes",
            distinctRisk ? [el("dt", "", "Main risk"), el("dd", "", j.objection)] : null,
            el("dt", "", "What to watch"), el("dd", "", j.change_condition || "No change condition recorded."),
            el("dt", "", "Portfolio"), el("dd", "", risk.action === "PROPOSE" ? el("strong", "", "Paper proposal. ") : null,
              risk.reason || "No proposal recorded.")),
          viewLink("Challenge this thesis", "challenge")),
        keyClaims.length ? el("section", "summary-evidence", el("h2", "", "Key evidence"),
          el("ul", "analysis-list", keyClaims.map((c) => el("li", "analysis-entry", p(c.text),
            evidenceLinks(c.evidence_ids || [c.evidence_id]))))) : null,
      ),
      synthetic ? forecast : outlookCard(res.filing_outlook, r.mode === "live"),
    ),
    el("div", "split report-details",
      el("section", "", section("Evidence notebook", el("span", "small", `${arr(r.items).length} source records`)),
        arr(r.items).length ? arr(r.items).map(evidenceItem) : el("div", "empty", "No source records in this run.")),
      el("section", "", section("Analyst perspectives"), analysts.length
        ? el("ul", "analysis-list", analysts)
        : small("Refresh research to retry the analyst debate."))),
    section("Research audit"),
    arr(r.source_issues).length ? audit("Source coverage", el("ul", "", r.source_issues.map(issue => el("li", "", issue)))) : null,
    audit(
      "Published claims",
      claims.length
        ? el("ul", "item-list", claims)
        : small("No published claims."),
    ),
    audit(
      "Dossier coverage",
      dossier.length
        ? el("ul", "item-list", dossier)
        : small("Coverage unavailable."),
    ),
    audit(
      "Cross-examination",
      arr(res.cross_examination).map((a) =>
        el(
          "div",
          "record",
          el("strong", "", a.role),
          p(a.response),
          evidenceLinks(a.evidence_ids),
        ),
      ),
    ),
    !synthetic && Number.isFinite(f.p_outperform) ? forecast : null,
    synthetic || Number.isFinite(f.p_outperform) ? audit("Market forecast assumptions and contract", valueNode(f)) : null,
    res.scoreboard
      ? audit("Forecast eligibility in this run", valueNode(res.scoreboard))
      : null,
    state.forecasts ? audit("Workspace forward results", valueNode(state.forecasts)) : null,
    audit(
      "Run details and limitations",
      valueNode({
        run_id: r.id,
        mode: r.mode,
        status: r.status,
        created_at: r.created_at,
        model_status: res.model_status,
        knowledge_cutoff: r.knowledge_cutoff,
        stages: r.stages,
        ...(res.model_usage && !r.reused_decision ? { model_usage: res.model_usage } : {}),
        model_calls: r.reused_decision ? "Decision reused from saved run" : res.model_calls,
        error: r.error,
        limitations: res.limitations,
      }),
    ),
  ];
}
function ledgerTable(title, columns, rows, fallback) {
  if (!rows.length) return el("div", "empty", fallback);
  const heading = el(
    "tr",
    "",
    columns.map((col) => {
      const header = el("th", "", col);
      header.scope = "col";
      return header;
    }),
  );
  return el(
    "div",
    "table-box",
    el(
      "table",
      "",
      el("caption", "visually-hidden", title),
      el("thead", "", heading),
      el(
        "tbody",
        "",
        rows.map((row) =>
          el(
            "tr",
            "",
            row.map((value) => el("td", "", value)),
          ),
        ),
      ),
    ),
  );
}
function usesFilingWatch() {
  const run = state.run;
  return !run || (run.mode === "live" && ((run.symbol || "INFY") !== "INFY" || !run.result?.forecast?.reference));
}
function portfolio() {
  const a = state.portfolio;
  const fallbackWatch = usesFilingWatch();
  const head = heading(
    fallbackWatch ? "Filing watchlist" : "Paper portfolio",
    fallbackWatch ? small("Estimates and reported outcomes from your saved research.") :
      el("div", "meta", tag(state.run?.mode === "fixture" ? "Synthetic account" : state.run?.parent_id ?
        "Comparison only" : "Live paper account", state.run?.mode !== "live")),
    button(fallbackWatch ? "Refresh watchlist" : "Refresh account", () =>
      busy(fallbackWatch ? "Reading your filing watchlist…" : "Reading the paper account…", fetchPortfolio),
    ),
  );
  if (fallbackWatch) {
    const watch = state.filingWatch;
    const open = (id) => button("Open report", () => busy("Opening the saved filing report…", async () => {
      await loadRun(await request("/api/runs/" + encodeURIComponent(id)));
      location.hash = "research";
    }));
    const waiting = arr(watch?.watching), resolved = arr(watch?.resolved);
    return [head,
      state.busy && !watch ? small("Opening your watchlist…") : null,
      !state.busy && !watch ? panel(p("The watchlist could not be loaded. Refresh to try again.")) : null,
      watch ? ledgerTable("Filing watchlist", ["Company", "Annual measure", "Year ending", "Trend estimate", "Research"],
        waiting.map(item => [companyFor(item.symbol).name, item.metric_label, item.target_end,
          filingAmount(item.projected_value, item.unit, true), open(item.run_id)]),
        "Run live research to add a company to your watchlist.") : null,
      resolved.length ? section("Reported outcomes") : null,
      resolved.length ? ledgerTable("Reported outcomes", ["Company", "Annual measure", "Year ending", "Trend estimate", "Reported", "Filing"],
        resolved.map(item => [companyFor(item.symbol).name, item.metric_label, item.target_end,
          filingAmount(item.projected_value, item.unit, true), filingAmount(item.actual_value, item.unit, true), open(item.outcome_run_id)]), "") : null,
      !waiting.length && !resolved.length ? viewLink("Open company research", "research") : null,
    ];
  }
  if (!a)
    return [
      head,
      el(
        "div",
        "empty",
        state.busy
          ? "Opening the paper account…"
          : "Account data is unavailable.",
      ),
    ];
  if (state.run?.parent_id && a.cash_inr == null)
    return [
      head,
      section("Proposed portfolio consequence", runTag()),
      panel(
        el("strong", "", label(state.run.result?.risk?.action || "Unavailable")),
        p(state.run.result?.risk?.reason || "No proposal recorded."),
        small("This comparison has no funded account. Holdings, cash and fills belong to the original account."),
        viewLink("Inspect the change report", "challenge"),
      ),
    ];
  const orders = arr(a.orders),
    positions = arr(a.positions);
  return [
    head,
    el("dl", "account-summary", [
      ["Available cash", inr(a.cash_inr)], ["Open positions", String(positions.length)],
      ["Recorded orders", String(orders.length)],
      ...(a.nav_inr != null ? [["Portfolio value", inr(a.nav_inr)], ["Drawdown", pct(a.drawdown)]] : []),
    ].map(([title, value]) => el("div", "", el("dt", "", title), el("dd", "", value)))),
    a.halt_reason ? el("p", "account-notice", a.halt_reason) : null,
    a.nav_inr != null ? el("div", "meta account-note", el("span", "", a.status), el("span", "", `Peak value ${inr(a.peak_inr)}`)) : null,
    section("Holdings"),
    ledgerTable(
      "Holdings",
      ["Instrument", "Sector", "Shares", "Marked price", "Market value"],
      positions.map((position) => [
        position.symbol,
        position.sector || "Unspecified",
        position.quantity,
        inr(position.price_inr),
        inr(position.quantity * position.price_inr),
      ]),
      "The account currently holds no positions.",
    ),
    a.sector_value_inr && Object.keys(a.sector_value_inr).length
      ? audit("Exposure by sector", ledgerTable("Exposure by sector", ["Sector", "Market value"],
          Object.entries(a.sector_value_inr).map(([sector, amount]) => [sector, inr(amount)]), "")) : null,
    section("Order ledger"),
    ledgerTable(
      "Order ledger",
      ["Order", "Shares", "Status", "Created"],
      orders.map((order) => [
        label(order.side) + " · " + order.symbol,
        order.quantity,
        tag(order.status),
        fmtTime(order.created),
      ]),
      "No paper orders recorded.",
    ),
    orders.map((order) =>
      audit("Order checks · " + order.id, valueNode({
        approval_policy: order.approval_policy,
        ...(order.approval_checks ? { approval_checks: order.approval_checks } : {}),
        ...(order.approval_risk_inputs ? { approval_risk_inputs: order.approval_risk_inputs } : {}),
        execution_policy: order.execution_policy,
        ...(order.execution_risk_inputs ? { execution_risk_inputs: order.execution_risk_inputs } : {}),
        checks: order.checks,
      })),
    ),
    arr(a.events).length ? audit("Account events", valueNode(a.events)) : null,
    a.ledger
      ? [
          section("Paper fills"),
          ledgerTable("Paper fills", ["Instrument", "Shares", "Price", "Fee", "Net cash change", "Observed"],
            arr(a.ledger).map((entry) => [entry.symbol || "INFY", entry.quantity_delta,
              inr(entry.price / 100), inr(entry.fee / 100), inr(entry.cash_delta / 100), fmtTime(entry.observed)]),
            "No fills recorded.",
          ),
          arr(a.ledger).length ? audit("Fill references", valueNode(arr(a.ledger).map(entry => ({
            instrument: entry.symbol || "INFY", observed: fmtTime(entry.observed), order_id: entry.order_id,
          })))) : null,
        ]
      : null,
    a.stress_loss_inr
      ? [
          section(
            "Modeled stress loss",
            tag(a.status || "Risk state unavailable"),
          ),
          panel(
            valueNode(
              Object.fromEntries(
                Object.entries(a.stress_loss_inr).map(([name, v]) => [
                  name,
                  inr(v),
                ]),
              ),
            ),
          ),
        ]
      : null,
    a.checks ? [section("Risk checks"), panel(valueNode(a.checks))] : null,
    state.run
      ? [
          section("Selected run proposal", runTag()),
          panel(
            el("strong", "", label(state.run.result?.risk?.action || "Unavailable")),
            p(state.run.result?.risk?.reason || "No proposal recorded."),
            viewLink("Open research", "research"),
          ),
        ]
      : null,
  ];
}
const methods = {
  evidence: "Add evidence text",
  url: "Check a source URL",
  pdf: "Upload a PDF",
  hypothetical: "Run a hypothetical scenario",
  remove: "Compare without a source",
};
const decisions = {
  already_in_snapshot: "Already in the saved report",
  conflicting_evidence: "Sources disagree",
  corroborated: "Evidence corroborated",
  different_issuer: "Source is for a different company",
  duplicate_bulletin: "Bulletin already reviewed",
  incomplete_verification: "Review incomplete",
  issuer_retraction: "Issuer retraction",
  publisher_withdrawal: "Publisher withdrawal",
  removed_from_comparison: "Source excluded from this comparison",
  scenario_premise: "Assumption tested",
  unverified: "Unverified",
  verification_unavailable: "Source verification unavailable",
};
const draft = { kind: "evidence", text: "", file: null };
function changeView() {
  const r = state.run,
    parent = state.parent;
  if (!r?.parent_id) return null;
  const diff = r.changes;
  const comparison = (title, base, current) =>
    el("div", "comparison-line",
      el("div", "comparison-title", el("h3", "", title), base === current ? el("span", "small", "No change") : null),
      base === current ? el("p", "comparison-result", base ?? "Unavailable") : el(
        "div",
        "compare",
        [
          ["Before", base],
          ["After", current],
        ].map(([t, v]) => el("div", "", small(t), p(v ?? "Unavailable"))),
      ),
    );
  const forecastSummary = (forecast) => forecast?.status === "withheld"
    ? "Withheld · " + (forecast.reason || "Forecast inputs unavailable")
    : pct(forecast?.p_outperform);
  const isSynthetic = (r.origin_mode || parent?.origin_mode || parent?.mode) === "fixture";
  const projectedFiling = (run) => {
    const outlook = run?.result?.filing_outlook;
    return outlook ? `${filingAmount(outlook.projected_value, outlook.unit, true)} · ${outlook.target_end}` : "No comparable annual outlook";
  };
  const changeHeading = section("Change report", runTag());
  const title = changeHeading.querySelector("h2");
  title.id = "change-report-heading";
  title.tabIndex = -1;
  return [
    changeHeading,
    r.challenge
      ? el("article", "decision-note",
          el("h3", "", decisions[r.challenge.decision] || label(r.challenge.decision)),
          el("p", "submitted-evidence", r.challenge.text),
          r.challenge.kind === "pdf" ? small(r.challenge.completeness) : null,
          r.challenge.delta_timing ? small(r.challenge.delta_timing === "after_baseline" ? "Published after the original report" : "Already public when the original report ran") : null,
          arr(r.result?.judge?.applied_development_ids).length && !r.reused_decision
            ? el("div", "record", small("Filing developments used in synthesis"), evidenceLinks(r.result.judge.applied_development_ids))
            : null,
          arr(r.source_notices).length ? audit("Publisher and issuer notices", r.source_notices.map(evidenceItem)) : null,
          arr(r.challenge.excluded).length ? audit("Excluded evidence", valueNode(r.challenge.excluded)) : null,
          arr(r.challenge.superseded).length ? audit("Retired evidence IDs", valueNode(r.challenge.superseded)) : null,
        )
      : null,
    r.method_changes && Object.keys(r.method_changes).length
      ? audit("Research method changed", valueNode(r.method_changes)) : null,
    r.reused_decision
      ? small(
          "The item added no admitted evidence. The saved decision was reused.",
        )
      : null,
    diff
      ? audit(
          "Recorded differences",
          Object.keys(diff).length
            ? valueNode(diff)
            : small(
                "Claims, thesis, forecast and paper decision were unchanged.",
              ),
        )
      : null,
    parent
      ? el(
          "div",
          "comparison-sheet",
          comparison(
            isSynthetic ? "Probability" : "Annual filing outlook",
            isSynthetic ? forecastSummary(parent.result?.forecast) : projectedFiling(parent),
            isSynthetic ? forecastSummary(r.result?.forecast) : projectedFiling(r),
          ),
          comparison("Research summary", parent.result?.judge?.thesis, r.result?.judge?.thesis),
          comparison(
            isSynthetic ? "Paper decision" : "Watchlist decision",
            parent.result?.risk?.reason,
            r.result?.risk?.reason,
          ),
        )
      : null,
    !parent ? small("The saved baseline could not be opened. Reload to try again.") : null,
    viewLink("Inspect resulting research →", "research"),
  ];
}
function challenge() {
  const r = state.run;
  const head = heading(
    "Challenge this thesis",
    runMeta(),
    viewLink("Open research", "research"),
  );
  if (!r)
    return [
      head,
      el("div", "empty", "Open a research run to create a comparison."),
    ];
  if (!["succeeded", "degraded"].includes(r.status) || !r.result?.judge)
    return [head, el("div", "empty", "Open a completed research report to create a comparison.")];
  const form = el("form", "challenge-form");
  const method = el("select");
  for (const [k, v] of Object.entries(methods)) {
    const op = el("option", "", v);
    op.value = k;
    method.append(op);
  }
  method.value = draft.kind;
  const fields = el("div");
  let getInput;
  const inputField = (title, input) =>
    el("label", "field", el("span", "", title), input);
  function fieldsFor() {
    fields.replaceChildren();
    const k = method.value;
    if (k === "remove") {
      const input = el("select");
      input.required = true;
      const placeholder = el("option", "", "Choose an evidence record");
      placeholder.value = "";
      input.append(placeholder);
      for (const i of arr(r.items)) {
        const when = i.period_end || i.session || fmtTime(i.observed_at);
        const details = [when, i.metric && label(i.metric), i.title, i.kind === "news" && i.locator];
        const op = el("option", "", details.filter(Boolean).join(" · "));
        op.value = i.id;
        input.append(op);
      }
      getInput = async () => input.value;
      fields.append(inputField("Source to exclude", input));
    } else if (k === "pdf") {
      const input = el("input");
      input.type = "file";
      input.accept = "application/pdf";
      input.required = !draft.file;
      input.onchange = () => {
        draft.file = input.files[0];
      };
      getInput = async () => {
        const file = draft.file;
        if (!file) throw new Error("Choose a PDF.");
        if (file.size > 1024 * 1024)
          throw new Error("Choose a PDF under 1 MiB.");
        return new Promise((resolve, reject) => {
          const fr = new FileReader();
          fr.onload = () => resolve(String(fr.result).split(",")[1]);
          fr.onerror = () => reject(new Error("Could not read the PDF."));
          fr.readAsDataURL(file);
        });
      };
      fields.append(inputField("PDF document (up to 1 MiB)", input));
      if (draft.file) fields.append(small(draft.file.name));
    } else {
      const input = el(k === "url" ? "input" : "textarea");
      if (k === "url") {
        input.type = "url";
        input.pattern = "https://.+";
        input.title = "Enter a public HTTPS source URL.";
      }
      input.required = true;
      input.maxLength = 12000;
      input.value = draft.text;
      input.oninput = () => {
        draft.text = input.value;
      };
      getInput = async () => input.value.trim();
      fields.append(
        inputField(
          k === "url"
            ? "Public HTTPS source URL"
            : k === "hypothetical"
              ? "Assumption to test"
              : "Evidence to verify",
          input,
        ),
      );
      if (
        k === "hypothetical" &&
        (r.mode === "fixture" || r.origin_mode === "fixture")
      )
        fields.append(
          small(
            "For a numeric fixture comparison, enter a shift such as “stock return -5 percentage points”.",
          ),
        );
      else if (k === "hypothetical" && r.result?.filing_outlook)
        fields.append(small("To change the filing estimate, enter an annual growth shift such as “growth -5 percentage points”."));
    }
  }
  method.onchange = () => {
    draft.kind = method.value;
    draft.text = "";
    draft.file = null;
    fieldsFor();
  };
  fieldsFor();
  const submit = el("button", "primary", "Compare with saved run");
  submit.type = "submit";
  submit.disabled = state.busy;
  form.append(inputField("Comparison type", method), fields, submit);
  form.onsubmit = (e) => {
    e.preventDefault();
    busy("Checking the input and recalculating the comparison…", async () => {
      const text = await getInput();
      if (!text) throw new Error("Provide an item to compare.");
      await loadRun(
        await request("/api/runs/" + encodeURIComponent(r.id) + "/challenge", {
          kind: method.value,
          text,
        }, true),
      );
      draft.text = "";
      draft.file = null;
    }, "#change-report-heading");
  };
  return [
    head,
    el(
      "div",
      "split challenge-layout",
      form,
      el("article", "saved-baseline",
        el("h2", "", "Report under review"),
        el("strong", "", companyFor(r.symbol).name),
        p(r.result?.judge?.thesis || "Thesis unavailable"),
        small("The original report stays in Saved runs."),
      ),
    ),
    changeView(),
  ];
}
let presentedView;
let viewAnimation;
function render() {
  state.page = ["research", "challenge", "portfolio"].includes(
    location.hash.slice(1),
  )
    ? location.hash.slice(1)
    : "research";
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + state.page) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const titles = {research: state.run ? companyFor(state.run.symbol).name + " research" : "Company research",
    challenge: "Challenge this thesis", portfolio: usesFilingWatch() ? "Filing watchlist" : "Paper portfolio"};
  document.title = titles[state.page] + " · PRAMAAN";
  screen.replaceChildren(
    ...{ research, challenge, portfolio }
      [state.page]()
      .flat(Infinity)
      .filter(Boolean),
  );
  const view = `${state.page}/${state.run?.id || "entry"}`;
  if (presentedView !== undefined && view !== presentedView) {
    viewAnimation?.cancel();
    if (window.matchMedia?.("(prefers-reduced-motion: no-preference)").matches && screen.animate) {
      viewAnimation = screen.animate([{ transform: "translateY(5px)" }, { transform: "translateY(0)" }],
        { duration: 180, easing: "cubic-bezier(.2,.65,.3,1)" });
    }
  }
  presentedView = view;
}
async function fetchPortfolio() {
  if (usesFilingWatch()) {
    try {
      state.filingWatch = await request("/api/filing-watch");
    } catch {
      state.filingWatch = null;
    }
    return;
  }
  const query =
    state.run && (state.run.mode !== "live" || (state.run.symbol || "INFY") !== "INFY")
      ? "?run_id=" + encodeURIComponent(state.run.id)
      : "";
  state.portfolio = await request("/api/portfolio" + query);
}
const workspace = document.getElementById("workspace");
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  workspace.focus();
});
window.addEventListener("hashchange", () => {
  render();
  workspace.focus({ preventScroll: true });
  window.scrollTo(0, 0);
  if (state.page === "research" && state.pendingEvidence) {
    showEvidence(state.pendingEvidence);
  }
  state.pendingEvidence = null;
  if (state.page === "portfolio" && !state.portfolio && !state.filingWatch && !state.busy)
    busy("Opening the paper account…", fetchPortfolio);
});
async function init() {
  render();
  try {
    const status = await request("/api/status");
    state.runs = arr(status.runs);
    if (arr(status.instruments).length) state.instruments = status.instruments;
    const id = sessionStorage.getItem("pramaan.run");
    if (id) {
      try {
        await loadRun(await request("/api/runs/" + encodeURIComponent(id)));
      } catch (error) {
        if (error.status !== 404) {
          throw new Error("Could not reopen the saved run. Reload this page to retry. " + error.message);
        }
        sessionStorage.removeItem("pramaan.run");
      }
    }
    if (location.hash === "#portfolio") await fetchPortfolio();
  } catch (e) {
    noticeText(e.message);
  } finally {
    state.busy = false;
    render();
  }
}
init();
