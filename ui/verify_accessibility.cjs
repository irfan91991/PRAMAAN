// Offline semantic and keyboard checks. Requires jsdom@23.0.1 and axe-core@4.10.3.
// For computed layout and contrast, use verify_browser.py --axe /path/to/axe.min.js.
"use strict";
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { JSDOM, VirtualConsole } = require("jsdom");

const fixture = JSON.parse(execFileSync(process.env.PYTHON || "python3", ["-c", `
import json, os, tempfile
from desk import workflow, storage, paper, outcomes
with tempfile.TemporaryDirectory() as temp:
    os.environ["DESK_DB"] = os.path.join(temp, "audit.sqlite")
    storage.migrate()
    workspace = storage.session(None)
    run = storage.create(workspace, "fixture")
    workflow.execute(workspace, run)
    base = storage.get(workspace, run["id"])
    premise = workflow.validate("hypothetical", "stock return -5 percentage points")
    child = storage.create(workspace, "hypothetical", base["id"], premise)
    workflow.execute(workspace, child)
    print(json.dumps(dict(base=base, child=storage.get(workspace, child["id"]),
        account=paper.snapshot(workspace, base["id"]), branch=paper.snapshot(workspace, child["id"]),
        forecasts=outcomes.review(workspace))))
`], { cwd: path.resolve(__dirname, ".."), encoding: "utf8" }));
const { base, child, account, branch, forecasts } = fixture;
assert.equal(base.status, "succeeded");
assert.equal(child.parent_id, base.id);

const dom = new JSDOM(readFileSync(path.join(__dirname, "index.html"), "utf8"), {
  url: "https://desk.example/", runScripts: "outside-only", virtualConsole: new VirtualConsole(),
});
const { window } = dom;
const document = window.document;
const responses = new Map([
  ["/api/status", { runs: [] }], ["/api/runs", base], ["/api/runs/" + base.id, base],
  ["/api/runs/" + base.id + "/challenge", child],
  ["/api/portfolio?run_id=" + base.id, account], ["/api/portfolio?run_id=" + child.id, branch],
]);
window.fetch = async (url) => {
  const payload = url.startsWith("/api/forecasts?") ? forecasts : responses.get(url);
  assert.ok(payload, "Unexpected offline API request " + url);
  return { ok: true, json: async () => payload };
};
window.scrollTo = () => {};
window.HTMLElement.prototype.scrollIntoView = () => {};
window.eval(readFileSync(path.join(__dirname, "app.js"), "utf8"));
window.eval(readFileSync(require.resolve("axe-core/axe.min.js"), "utf8"));

const rules = ["document-title", "html-has-lang", "html-lang-valid", "landmark-one-main",
  "page-has-heading-one", "heading-order", "button-name", "select-name", "label", "link-name",
  "aria-valid-attr", "aria-valid-attr-value", "duplicate-id-aria", "definition-list", "list",
  "listitem", "th-has-data-cells", "td-headers-attr"];

async function waitFor(predicate, description) {
  for (let attempt = 0; attempt < 100; attempt++) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve, 10));
  }
  throw new Error("Timed out waiting for " + description);
}
async function audit(name) {
  assert.equal(document.querySelectorAll("main").length, 1);
  assert.equal(document.querySelectorAll("main h1").length, 1);
  assert.equal(document.querySelectorAll("nav [aria-current=page]").length, 1);
  const results = await window.axe.run(document, { runOnly: { type: "rule", values: rules } });
  console.log(name, JSON.stringify({
    passed: results.passes.length, inapplicable: results.inapplicable.length,
    incomplete: results.incomplete.map(rule => rule.id),
    violations: results.violations.map(rule => ({ id: rule.id, targets: rule.nodes.map(n => n.target) })),
  }));
  assert.equal(results.violations.length, 0, name);
}
async function main() {
  await waitFor(() => document.querySelector('[aria-label^="Run synthetic demo"]:enabled'), "company actions");
  assert.equal(document.querySelector("main h1").textContent, "Company research");
  await audit("Research entry");
  document.querySelector('[aria-label^="Run synthetic demo"]').click();
  await waitFor(() => document.querySelector(".links button:enabled"), "fixture research");
  assert.match(document.querySelector(".forecast").textContent, /Assumption sensitivity/);
  assert.match(document.querySelector(".title-row .meta").textContent, /Evidence cutoff/);
  await audit("Research");
  document.querySelector(".links button").click();
  assert.ok(document.activeElement.matches("details.evidence[open] > summary"));

  window.location.hash = "portfolio";
  await waitFor(() => document.querySelector("caption")?.textContent === "Holdings", "fixture holdings");
  await audit("Paper portfolio");
  document.querySelector(".skip").click();
  assert.equal(document.activeElement.id, "workspace");
  assert.equal(window.location.hash, "#portfolio");

  window.location.hash = "challenge";
  await waitFor(() => document.querySelector("form select"), "challenge form");
  await audit("Challenge");
  const method = document.querySelector("form select");
  method.value = "hypothetical";
  method.dispatchEvent(new window.Event("change"));
  const input = document.querySelector("textarea");
  input.value = child.challenge.text;
  input.dispatchEvent(new window.Event("input"));
  document.querySelector("button[type=submit]").focus();
  document.querySelector("form").requestSubmit();
  await waitFor(() => document.activeElement.id === "change-report-heading", "completed comparison focus");
  await audit("Completed comparison");

  window.location.hash = "portfolio";
  await waitFor(() => document.querySelector("#screen").textContent.includes("has no funded account"), "proposal-only portfolio");
  await audit("Comparison portfolio");
}
main().catch(error => { console.error(error); process.exitCode = 1; }).finally(() => dom.window.close());
