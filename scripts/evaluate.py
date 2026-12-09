"""Development cases with expected outcomes specified before execution."""
import hashlib
import json
from pathlib import Path
import os
import statistics
import tempfile
import time

from desk import storage, workflow


def cases():
    amendment = json.loads((storage.ROOT/"fixtures/infosys-amendments.json").read_text())[0]
    yield "adverse filing URL","url",amendment["url"],"corroborated"
    yield "adverse filing passage","evidence",amendment["text"],"corroborated"
    for i in range(20):
        yield f"wrong amount {i}","evidence",amendment["text"].replace("950",str(400+i)),"unverified"
    for i in range(10):
        yield f"wrong issuer {i}","evidence",f"Company {i} "+amendment["text"],"unverified"
    for i in range(10):
        yield f"unrelated URL {i}","url",f"https://example.org/bulletin/{i}","unverified"
    for i in range(1,11):
        yield f"hypothetical {i}","hypothetical",f"stock return -{i} percentage points","scenario_premise"
    for i in range(10):
        yield f"unverified forecast {i}","evidence",f"A visitor expects next quarter sales to grow {i} percent.","unverified"


def main():
    report = {"suite":"development-v1","scope":"Authored synthetic desk inputs; templates share structure.", "results":[]}
    with tempfile.TemporaryDirectory() as directory:
        os.environ["DESK_DB"] = str(Path(directory)/"test.sqlite")
        storage.migrate()
        session = storage.session(None)
        base = storage.create(session,"fixture")
        workflow.execute(session,base)
        base = storage.get(session,base["id"])
        before = storage.portfolio(session)
        for name,kind,text,decision in cases():
            started = time.perf_counter()
            c = workflow.validate(kind,text)
            run = storage.create(session,"hypothetical" if kind=="hypothetical" else "replay",base["id"],c)
            workflow.execute(session,run)
            row = storage.get(session,run["id"])
            actual = row["challenge"]["decision"]
            passed = actual == decision and storage.portfolio(session) == before
            if decision == "unverified":
                expected = {**base["result"], "forecast": dict(base["result"]["forecast"],
                                                                mode="replay", performance_eligible=False)}
                passed &= row["result"] == expected and row["reused_decision"] and row["changes"] == {}
            if decision == "corroborated":
                passed &= row["result"]["risk"]["action"] == "NO_ACTION" and "claims" in row["changes"]
            if decision == "scenario_premise":
                passed &= row["result"]["forecast"]["status"] == "pending" and row["forecast_context"]["performance_eligible"] is False
            report["results"].append(dict(name=name, expected=decision, actual=actual, passed=passed,
                                          elapsed_ms=round((time.perf_counter()-started)*1000,3)))
    rows=report["results"]
    elapsed=sorted(r["elapsed_ms"] for r in rows)
    report.update(passed=sum(r["passed"] for r in rows), total=len(rows), recorded_at=storage.now(),
                  median_ms=statistics.median(elapsed),p95_ms=elapsed[(95*len(rows)+99)//100-1])
    output = storage.ROOT/"docs/evaluation.json"
    output.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{report['passed']}/{len(rows)} development cases passed")
    return int(report["passed"] != len(rows))


if __name__=="__main__":
    raise SystemExit(main())
