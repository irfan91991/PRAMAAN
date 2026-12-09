"""Run the preregistered financial workflow cases against an isolated local HTTP service."""
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from urllib import error, request

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = "fixture-infy-revenue-2026-09-30"


def releases(directory):
    amendments = []
    for key, value, quarter, basis, available in (
        ("revised", "884.4", "2026-09-30", "consolidated", "2026-12-09"),
        ("increase", "1125", "2026-09-30", "consolidated", "2026-12-09"),
        ("other-quarter", "721", "2026-06-30", "consolidated", "2026-12-09"),
        ("standalone", "677", "2026-09-30", "standalone", "2026-12-09"),
        ("later", "813", "2026-09-30", "consolidated", "2026-12-10"),
    ):
        amendments.append(dict(
            id="review-" + key, fixture=True, kind="filing", shareable_with_model=True,
            title="Synthetic explanatory note " + key, basis=basis, version="amended",
            url="https://review-issuer.example/notice/" + key, locator="Review notice · paragraph 1",
            text=f"The review issuer revises {basis} revenue for the quarter ending {quarter} to INR {value} crore.",
            observed_at=available + "T11:25:00Z", period_end=quarter,
            period_start="2026-04-01" if key == "other-quarter" else "2026-07-01",
            supersedes=ORIGINAL, metric="revenue", value=value, unit="INR crore", currency="INR"))
    withdrawal = dict(amendments[0], id="review-withdrawn", version="retracted",
                      text="The review issuer withdraws the September consolidated revenue observation following reconciliation.",
                      url="https://review-issuer.example/notice/withdrawn")
    del withdrawal["value"]
    (directory / "infosys-amendments.json").write_text(json.dumps(amendments))
    (directory / "infosys-retractions.json").write_text(json.dumps([withdrawal]))
    return {**{row["id"]: row for row in amendments}, "withdrawal":withdrawal}


def client():
    return request.build_opener(request.HTTPCookieProcessor(CookieJar()))


def call(browser, url, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    req = request.Request(url, data=body, headers={"Content-Type":"application/json"})
    try:
        with browser.open(req, timeout=20) as response:
            return json.load(response)
    except error.HTTPError as exc:
        return {"http_status":exc.code, "error_body":json.load(exc)}


def growth(run):
    return [float(c["calculation"]["value"]) for c in run["result"]["claims"]
            if c.get("calculation", {}).get("formula") == "100 × (current − prior) / prior"]


def check(server, docs, client_factory=client, call=call):
    primary, other = client_factory(), client_factory()
    api = server + "/api"
    for visitor in (primary, other):
        call(visitor, api + "/status")
    started = time.monotonic()
    base = call(primary, api + "/runs", {"mode":"fixture"})
    latencies = [1000*(time.monotonic()-started)]
    path = api + "/runs/" + base["id"]
    # GET returns the persisted view against which to compare every later read.
    base = call(primary, path)
    account_url = api + "/portfolio?run_id=" + base["id"]
    paper = call(primary, account_url)
    live = call(primary, api + "/portfolio")
    ids = {row["id"] for row in base["items"]}
    claims = base["result"]["claims"]
    source_by_id = {row["id"]:row for row in base["items"]}
    supported = 0
    for claim in claims:
        refs = claim.get("evidence_ids") or [claim.get("evidence_id")]
        if not refs or not all(ref in ids for ref in refs):
            continue
        if claim.get("calculation"):
            evidence = [source_by_id[ref] for ref in refs]
            values = {r.get("value") for r in evidence}
            if not {"1050","1000"} <= values or growth(base) != [5.0]:
                continue
        else:
            cited = source_by_id[refs[0]]
            if claim["text"] != cited["text"] or claim["locator"] != cited["locator"]:
                continue
        supported += 1
    passed = [base["status"]=="succeeded" and supported == len(claims) and growth(base)==[5.0]
              and base["result"]["forecast"]["p_outperform"]==.55 and bool(paper["ledger"])]
    details = ["root"]
    submitted = docs["review-revised"]["text"]
    children = {}
    frozen = []
    for case, parent_case, kind, payload, expected in (
        (2, 1, "evidence", submitted, "corroborated"),
        (3, 1, "url", docs["review-increase"]["url"], "corroborated"),
        (4, 1, "evidence", submitted.replace("crore","lakh"), "unverified"),
        (5, 1, "evidence", docs["review-other-quarter"]["text"], "excluded"),
        (6, 1, "evidence", docs["review-standalone"]["text"], "excluded"),
        (7, 1, "evidence", docs["review-later"]["text"], "excluded"),
        (8, 1, "evidence", docs["withdrawal"]["text"], "issuer_retraction"),
        (9, 1, "evidence", "One procurement contact expects a renewal to slip to next March.", "unverified"),
        (10,1, "evidence", "मुझे लगता है कि इस तिमाही में कंपनी का मुनाफा आधा रह गया है।", "unverified"),
        (11,1, "evidence", submitted + " Operating cash flow also fell to INR 29 crore.", "unverified"),
        (12,2, "evidence", submitted, "already_in_snapshot"),
        (13,1, "hypothetical", "stock return +1.25 percentage points", "scenario_premise"),
        (14,1, "remove", "fixture-infy-benchmark", "removed_from_comparison"),
    ):
        parent = base if parent_case == 1 else children[parent_case]
        started = time.monotonic()
        child = call(primary, api + "/runs/" + parent["id"] + "/challenge", {"kind":kind,"text":payload})
        latencies.append(1000*(time.monotonic()-started))
        children[case] = child
        decision = child["challenge"]["decision"]
        forecast = child["result"]["forecast"]
        child_ids = {r["id"] for r in child["items"]}
        invariant = (call(primary, path)==base and call(primary, account_url)==paper
                     and call(primary, api + "/portfolio")==live
                     and call(primary, api + "/forecasts")["scoreboard"]["issued"]==0
                     and not forecast.get("performance_eligible"))
        frozen.append(invariant)
        ok = decision == expected
        if expected == "excluded":
            ok = decision=="unverified" and bool(child["challenge"].get("excluded"))
        if expected in {"unverified", "excluded", "already_in_snapshot"}:
            ok = ok and child.get("reused_decision") and not child["changes"] and child_ids == {r["id"] for r in parent["items"]}
            ok = ok and forecast.get("revision_id")==parent["result"]["forecast"].get("revision_id")
            ok = ok and child["result"]["claims"]==parent["result"]["claims"] and growth(child)==growth(parent)
        elif case in (2,3):
            ok = ok and ORIGINAL not in child_ids and growth(child)==([-11.56] if case==2 else [12.5])
        elif case == 8:
            ok = ok and ORIGINAL not in child_ids and not growth(child)
        elif case == 13:
            ok = ok and forecast["p_outperform"]==.70
        elif case == 14:
            ok = ok and forecast["status"]=="withheld" and child["result"]["risk"]["action"]=="NO_ACTION"
        passed.append(bool(ok and invariant))
        details.append(decision)
    started = time.monotonic()
    denial = call(other, path)
    latencies.append(1000*(time.monotonic()-started))
    passed.append(denial.get("http_status")==404)
    details.append(str(denial.get("http_status")))
    return dict(cases=[dict(case=f"H{i:02}", passed=p, result=d, ms=round(ms,1))
                       for i,(p,d,ms) in enumerate(zip(passed,details,latencies),1)],
                supported_claims=supported, total_claims=len(claims),
                isolated_comparisons=sum(frozen), total_comparisons=len(frozen),
                median_ms=round(statistics.median(latencies),1), nearest_rank_p95_ms=round(max(latencies),1))


def check_handlers(docs):
    """Exercise request parsing, sessions and worker processes with an in-memory transport."""
    from http.client import HTTPMessage
    from http.cookies import SimpleCookie
    from io import BytesIO
    from urllib.parse import urlsplit
    from desk import service, storage

    storage.migrate()

    def invoke(jar, url, payload=None):
        handler = object.__new__(service.Handler)
        parts = urlsplit(url)
        handler.path = parts.path + ("?" + parts.query if parts.query else "")
        handler.headers = HTTPMessage()
        handler.headers["Host"] = "review.invalid"
        handler.headers["Cookie"] = jar.output(header="", sep=";").strip()
        body = json.dumps(payload).encode() if payload is not None else b""
        handler.headers["Content-Length"] = str(len(body))
        handler.headers["Content-Type"] = "application/json"
        handler.rfile = BytesIO(body)
        # Only HTTP transport is replaced. Use the production response writer,
        # including its Set-Cookie handling and JSON serialization.
        handler.wfile = BytesIO()
        handler.request_version = "HTTP/1.1"
        handler.requestline = handler.path
        handler.command = "POST" if payload is not None else "GET"
        handler.handle_method(payload is not None)
        headers, raw = handler.wfile.getvalue().split(b"\r\n\r\n", 1)
        lines = headers.decode("latin-1").splitlines()
        status = int(lines[0].split()[1])
        for line in lines[1:]:
            if line.lower().startswith("set-cookie:"):
                jar.load(line.partition(":")[2])
        data = json.loads(raw)
        return {"http_status": status, "error_body": data} if status >= 400 else data

    report = check("http://review.invalid", docs, SimpleCookie, invoke)
    report["transport"] = "in-memory HTTP handler, isolated SQLite and spawned workers"
    return report


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in-process", action="store_true", help="Use in-memory HTTP handlers in a disposable checkout")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="pramaan-holdout-") as temp:
        root = Path(temp)
        for name in ("desk", "research", "fixtures", "migrations", "sources"):
            shutil.copytree(ROOT/name, root/name, ignore=shutil.ignore_patterns("__pycache__"))
        docs = releases(root/"fixtures")
        env = {"PATH":os.environ["PATH"], "DESK_DB":str(root/"test.sqlite"), "DESK_HOST":"127.0.0.1","PORT":"0"}
        if args.in_process:
            shutil.copytree(ROOT/"scripts", root/"scripts", ignore=shutil.ignore_patterns("__pycache__"))
            # A fresh interpreter resolves fixture files relative to the isolated checkout.
            code = ("import json; from pathlib import Path; from scripts.evaluate_holdout import check_handlers; "
                    "print(json.dumps(check_handlers(json.loads(Path('cases.json').read_text()))))")
            (root/"cases.json").write_text(json.dumps(docs))
            raw = subprocess.check_output([sys.executable, "-c", code], cwd=root, env=env, timeout=120)
            report = json.loads(raw)
        else:
            proc = subprocess.Popen([sys.executable,"-m","desk","serve"],cwd=root,env=env,
                                    stdout=subprocess.PIPE,text=True)
            try:
                address = proc.stdout.readline().strip().removeprefix("PRAMAAN listening on ")
                if not address.startswith("http://127.0.0.1:"):
                    raise RuntimeError("Local review server did not start")
                report = check(address, docs)
            finally:
                proc.terminate()
                proc.wait(timeout=5)
    print(json.dumps(report,indent=2))
    return int(not all(c["passed"] for c in report["cases"]))


if __name__ == "__main__":
    raise SystemExit(main())
