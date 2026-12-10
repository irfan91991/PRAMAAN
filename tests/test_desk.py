import base64
from concurrent.futures import ThreadPoolExecutor
import json
import io
import os
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch
from threading import Barrier, Thread

from desk import paper, service, storage, workflow
from research.evaluation import scoreboard


class DeskCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"DESK_DB": tmp.name + "/test.sqlite"})
        env.start()
        self.addCleanup(env.stop)
        storage.migrate()
        self.workspace = storage.session(None)

    def test_health_and_readiness_support_head_without_a_body(self):
        with service.ThreadingHTTPServer(("127.0.0.1", 0), service.Handler) as server:
            def request(method, path):
                with socket.create_connection(server.server_address, timeout=5) as client:
                    client.sendall(f"{method} {path} HTTP/1.0\r\n\r\n".encode())
                    with client.makefile("rb") as response:
                        return response.read().split(b"\r\n\r\n", 1)

            def check(path, status):
                with self.subTest(path=path, status=status):
                    get_headers, get_body = request("GET", path)
                    head_headers, head_body = request("HEAD", path)
                    self.assertEqual(head_headers.splitlines()[0].split()[1], str(status).encode())
                    self.assertEqual(head_headers.splitlines()[0], get_headers.splitlines()[0])
                    self.assertIn(f"Content-Length: {len(get_body)}".encode(), head_headers.splitlines())
                    self.assertEqual(head_body, b"")

            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                with patch.object(service, "live_dependencies", return_value={}):
                    check("/health", 200)
                    check("/ready", 200)
                    with patch.object(storage, "database", side_effect=OSError):
                        check("/ready", 503)
            finally:
                server.shutdown()
                worker.join()

    def run_fixture(self, symbol="INFY"):
        run = storage.create(self.workspace,"fixture",symbol=symbol)
        workflow.execute(self.workspace,run)
        return storage.get(self.workspace,run["id"])

    def fork(self, parent, kind, text):
        challenge = workflow.validate(kind,text)
        run = storage.create(self.workspace,"hypothetical" if kind == "hypothetical" else "replay",parent["id"],challenge)
        workflow.execute(self.workspace,run)
        return storage.get(self.workspace,run["id"])

    def test_frozen_reuse_and_isolation(self):
        base = self.run_fixture()
        self.assertEqual(base["status"],"succeeded")
        rejected = self.fork(base,"evidence","A visitor alleges the business has ceased operating.")
        self.assertTrue(rejected["reused_decision"])
        self.assertEqual(rejected["result"]["forecast"],
                         dict(base["result"]["forecast"], mode="replay", performance_eligible=False))
        self.assertEqual(rejected["changes"],{})
        branch = self.fork(base,"hypothetical","stock return -5 percentage points")
        self.assertNotEqual(branch["result"]["forecast"]["p_outperform"], base["result"]["forecast"]["p_outperform"])
        self.assertEqual(storage.get(self.workspace,base["id"])["result"],base["result"])
        self.assertEqual(storage.portfolio(self.workspace)["cash_inr"],1_000_000)
        other = storage.session(None)
        with self.assertRaises(KeyError):
            paper.snapshot(other,base["id"])
        self.assertEqual(len(paper.snapshot(self.workspace,base["id"])["ledger"]),1)

    def test_corroborated_amendment(self):
        base = self.run_fixture()
        revised = self.fork(base,"url","https://issuer.example/infosys/amendment-1")
        self.assertEqual(revised["challenge"]["decision"],"corroborated")
        self.assertEqual(revised["result"]["risk"]["action"],"NO_ACTION")
        self.assertIn("forecast",revised["changes"])
        self.assertEqual(revised["knowledge_cutoff"],base["knowledge_cutoff"])
        self.assertGreater(revised["delta_cutoff"],base["knowledge_cutoff"])

    def test_filing_watch_compares_only_later_matching_live_reports(self):
        from desk import filing_watch
        from sources.issuer_disclosures import collect

        rows = collect("TCS")
        with patch.object(storage, "now", return_value="2026-12-10T00:00:00+00:00"), \
             patch("sources.provider.collect_detailed", return_value=(rows, [])), \
             patch.dict(os.environ, {"GROQ_API_KEY": "", "GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}):
            live = storage.create(self.workspace,"live",symbol="TCS")
            workflow.execute(self.workspace,live)
        before = filing_watch.review(self.workspace)
        self.assertEqual(len(before["watching"]),1)
        self.assertEqual(filing_watch.review(storage.session(None)), {"watching": [], "resolved": []})
        pointer = before["watching"][0]
        source = next(row for row in rows if row["id"] == pointer["evidence_ids"][-1])
        later = dict(source, id="outcome", value="275000", period_start=pointer["target_start"],
                     period_end=pointer["target_end"], observed_at="2027-04-25T00:00:00Z")
        with patch.object(storage,"now",return_value="2027-04-26T00:00:00+00:00"):
            checked = storage.create(self.workspace,"live",symbol="TCS")
            checked["items"] = [dict(later, unit="USD")]
            storage.save(checked,"succeeded","finished")
            self.assertEqual(filing_watch.review(self.workspace),before)
            actual = storage.create(self.workspace,"live",symbol="TCS")
            actual["items"] = [later]
            storage.save(actual,"succeeded","finished")
            after = filing_watch.review(self.workspace)
        self.assertEqual(after["watching"],[])
        self.assertEqual(after["resolved"][0]["actual_value"], "275000")
        self.assertEqual(after["resolved"][0]["outcome_run_id"],actual["id"])

    def test_all_company_demos_isolate_forecasts_fills_and_amendments(self):
        from sources.company_filings import COMPANIES
        live = storage.portfolio(self.workspace)
        for symbol in COMPANIES:
            with self.subTest(symbol=symbol):
                base = self.run_fixture(symbol)
                forecast = base["result"]["forecast"]
                self.assertEqual(base["status"], "succeeded")
                self.assertEqual(forecast["reference"]["company"], symbol)
                self.assertFalse(forecast["performance_eligible"])
                account = paper.snapshot(self.workspace, base["id"])
                self.assertEqual([fill["symbol"] for fill in account["ledger"]], [symbol])
                url = f"https://issuer.example/{'infosys' if symbol == 'INFY' else symbol.lower()}/amendment-1"
                branch = self.fork(base, "url", url)
                self.assertEqual(branch["challenge"]["decision"], "corroborated")
                self.assertLess(branch["result"]["forecast"]["p_outperform"], forecast["p_outperform"])
                self.assertEqual(paper.snapshot(self.workspace, base["id"]), account)
                self.assertIsNone(paper.snapshot(self.workspace, branch["id"])["cash_inr"])
        self.assertEqual(storage.portfolio(self.workspace), live)

    def test_live_revision_reuse_and_recomputation_are_excluded(self):
        # Construct a prospective baseline without contacting the model or a data vendor.
        run = storage.create(self.workspace, "live")
        forecast = dict(mode="live", status="pending", revision_id="original", event_id="event",
                        performance_eligible=True)
        result = dict(status="succeeded", forecast=forecast, scoreboard=scoreboard([forecast]))
        run.update(knowledge_cutoff=storage.now(), result=result)
        storage.save(run, "succeeded", "finished")
        with patch("sources.provider.verify_delta", return_value=[]):
            child = self.fork(run, "evidence", "Unconfirmed report")
        with patch("research.engine.analyze", return_value=dict(result, forecast=dict(forecast, revision_id="new"))):
            revised = self.fork(run, "hypothetical", "Lower demand")
        for branch, revision in ((child, "original"), (revised, "new")):
            projected = branch["result"]["forecast"]
            self.assertEqual(branch["baseline_revision_id"], "original")
            self.assertEqual(projected["revision_id"], revision)
            self.assertEqual(projected["mode"], branch["mode"])
            self.assertFalse(projected["performance_eligible"])
            self.assertEqual(branch["result"]["scoreboard"]["issued"], 0)
            self.assertEqual(branch["result"]["scoreboard"]["pending"], 0)
        self.assertEqual(storage.get(self.workspace, run["id"])["result"], result)
        self.assertEqual(child["changes"], {})
        # Existing snapshots must also render correctly after upgrading.
        child["result"] = result
        with storage.database() as db:
            db.execute("UPDATE runs SET payload=? WHERE id=?", (json.dumps(child), child["id"]))
        self.assertFalse(storage.get(self.workspace, child["id"])["result"]["forecast"]["performance_eligible"])

    def test_terminal_orders_and_startup_recovery(self):
        def pending():
            run = storage.create(self.workspace, "fixture")
            with storage.database() as db:
                db.execute("INSERT INTO sim_accounts VALUES(?,?,0,0,?,0,0)",
                           (run["id"], paper.DEPOSIT, paper.DEPOSIT))
            order = paper.propose(run["id"], "one", "buy", 1, 10000, 100000,
                                  "2026-12-10T10:00:00+05:30", "2026-12-10T15:30:00+05:30")
            return run, order

        survivor, _ = pending()
        for status in ("cancelled", "failed", "timed_out", "degraded"):
            run, order = pending()
            self.assertEqual(storage.save(run, status, "terminal"), 1)
            self.assertEqual(storage.save(run, "running", "retry"), 0)
            snapshot = paper.snapshot(self.workspace, run["id"])
            self.assertEqual(snapshot["orders"][0]["status"], "cancelled")
            self.assertEqual(snapshot["ledger"], [])
            self.assertEqual(paper.fill(order, 0, 0, "", "", "", ""), "cancelled")
            self.assertEqual(paper.snapshot(self.workspace, survivor["id"])["orders"][0]["status"], "pending")
        with patch("desk.service.ThreadingHTTPServer"), patch("builtins.print"):
            service.serve()
            service.serve()
        self.assertEqual(storage.get(self.workspace, survivor["id"])["status"], "failed")
        self.assertEqual(paper.snapshot(self.workspace, survivor["id"])["orders"][0]["status"], "cancelled")

    def test_concurrent_session_admission_at_capacity(self):
        with storage.database() as db:
            db.executemany("INSERT INTO sessions VALUES (?,?)", ((str(i), "seed") for i in range(4998)))
        barrier = Barrier(8)
        def admit(_):
            barrier.wait()
            try:
                return storage.session(None)
            except ValueError as exc:
                self.assertEqual(str(exc), "capacity_reached")
        with ThreadPoolExecutor(8) as pool:
            admitted = [key for key in pool.map(admit, range(8)) if key]
        self.assertEqual(len(admitted), 1)
        self.assertEqual(storage.session(admitted[0]), admitted[0])
        with storage.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 5000)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM accounts").fetchone()[0], 2)

    def test_input_limits_and_channels(self):
        for value in ("file:///tmp/example","http://example.org","https://127.0.0.1/", "https://localhost/"):
            with self.assertRaises(ValueError):
                workflow.validate("url",value)
        with self.assertRaises(ValueError):
            workflow.validate("evidence","a"*12001)
        with self.assertRaises(ValueError):
            workflow.validate("pdf",base64.b64encode(b"hello").decode())

    @unittest.skipUnless((storage.ROOT / ".state/pdf-deps/pypdf").is_dir(), "make pdf-reader to exercise extraction")
    def test_pdf_passage_corroboration_through_reader(self):
        with patch.object(sys, "path", [str(storage.ROOT / ".state/pdf-deps"), *sys.path]):
            from pypdf import PdfWriter
            from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        def document(line):
            writer = PdfWriter()
            page = writer.add_blank_page(width=800, height=300)
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                     NameObject("/BaseFont"): NameObject("/Helvetica")})
            page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
            content = DecodedStreamObject()
            content.set_data(f"BT /F1 10 Tf 20 250 Td ({line}) Tj ET".encode())
            page[NameObject("/Contents")] = writer._add_object(content)
            output = io.BytesIO()
            writer.write(output)
            return base64.b64encode(output.getvalue()).decode()

        base = self.run_fixture()
        amendment, = json.loads((storage.ROOT / "fixtures/infosys-amendments.json").read_text())
        for line, expected in ((amendment["text"], "corroborated"), ("A visitor expects stronger demand.", "unverified")):
            child = self.fork(base, "pdf", document(line))
            self.assertEqual(child["challenge"]["decision"], expected)
            self.assertEqual(child["challenge"]["passages"][0]["excerpt"], line)
            self.assertEqual(child["reused_decision"], expected == "unverified")
        self.assertEqual(storage.get(self.workspace, base["id"])["result"], base["result"])

    def test_fill_timing_concurrency_and_retry(self):
        run = storage.create(self.workspace,"fixture")
        aid=run["id"]
        with storage.database() as db:
            db.execute("INSERT INTO sim_accounts VALUES(?,?,0,0,?,0,0)",(aid,paper.DEPOSIT,paper.DEPOSIT))
        opening,creation,obs,close = ["2026-12-10T"+t+"+05:30" for t in ("09:15:00","10:00:00","10:01:00","15:30:00")]
        def proposal(key,qty=80):
            return paper.propose(aid,key,"buy",qty,100000,100000,creation,close)
        rejected=proposal("oversized",500)
        with ThreadPoolExecutor(2) as pool:
            ids=list(pool.map(proposal,["one","two"]))
        with storage.database() as db:
            orders = {row["id"]:row["status"] for row in db.execute("SELECT * FROM sim_orders")}
        self.assertEqual(orders[rejected],"rejected")
        pending, = [order for order in ids if orders[order]=="pending"]
        self.assertEqual(paper.fill(pending,100000,100000,opening,opening,opening,close),"pending")
        def complete(_):
            return paper.fill(pending,100000,100000,obs,obs,opening,close)
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(complete,range(2))),["filled","filled"])
        account = paper.snapshot(self.workspace,aid)
        self.assertEqual(len(account["ledger"]),1)
        self.assertEqual(account["positions"][0]["quantity"],80)
        self.assertAlmostEqual(account["cash_inr"],1_000_000+account["ledger"][0]["cash_delta"]/100)
