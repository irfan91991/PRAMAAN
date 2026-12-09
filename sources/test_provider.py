import json
import unittest
from unittest.mock import patch

from sources import provider


class ProviderTests(unittest.TestCase):
    def test_live_pdf_requires_full_independently_retrieved_passage(self):
        source = {"text": "An attributed official announcement.", "id": "bulletin", "kind": "news"}
        page = {"excerpt": source["text"], "truncated": False, "visual_agreement": "matched"}
        with patch.object(provider, "collect_detailed", return_value=([source], [])) as collect:
            self.assertEqual(provider.verify_pdf_pages([dict(page, truncated=True)], [], "live"), [])
            collect.assert_not_called()
            self.assertEqual(provider.verify_pdf_pages([page, page], [], "live"), [source])
            collect.assert_called_once_with("live")
            self.assertFalse(provider.verify_pdf_pages([page], [source], "live"))

    def test_fixture_and_amendment_are_separate(self):
        base = provider.collect("fixture")
        updated = provider.verify_delta("url", "https://issuer.example/infosys/amendment-1", base, "fixture")
        self.assertEqual(len(updated), 1)
        delta = updated[0]
        original = next(r for r in base if r["id"] == delta["supersedes"])
        self.assertEqual(original["period_end"], delta["period_end"])
        self.assertGreater(delta["observed_at"], original["observed_at"])
        self.assertEqual(provider.verify_delta("evidence", delta["text"], base, "fixture"), updated)
        self.assertFalse(provider.verify_delta("evidence", delta["text"] + " It also closed.", base, "fixture"))
        self.assertFalse(provider.verify_delta("url", delta["url"], base + updated, "fixture"))
        self.assertFalse(provider.verify_delta("url", delta["url"], [], "live"))

    def test_wipro_quarter_requires_the_reviewed_issuer_and_visible_disclosure(self):
        announcement = "<p>October 15, 2026: Wipro (NSE: WIPRO) released (IFRS) results for the quarter ended September 30, 2026.</p>"
        highlight = "<li>Net income for the quarter was at ₹32.0 billion, decrease of 4.7% QoQ and 1.9% YoY.</li>"
        with patch.object(provider, "_read", return_value=(announcement + highlight).encode()) as read:
            result, = provider.verify_delta("url", provider.WIPRO_QUARTER, [], "live", "WIPRO")
            self.assertEqual((result["value"], result["period_end"], result["symbol"]), ("32.0", "2026-09-30", "WIPRO"))
            self.assertEqual(provider.verify_delta("url", provider.WIPRO_QUARTER, [], "live", "INFY"), [])
            read.assert_called_once_with(provider.WIPRO_QUARTER)
        hidden = announcement + "<div hidden>" + highlight + "</div>"
        with patch.object(provider, "_read", return_value=hidden.encode()), self.assertRaises(provider.SourceUnavailable):
            provider._wipro_quarter()

    def test_declared_currency_basis_and_period(self):
        fact = {"val": 1000, "accn":"0001067491-25-000001", "start":"2024-04-01", "end":"2025-03-31",
                "filed":"2025-06-01", "form":"20-F"}
        facts = {"taxonomy":"ifrs-full", "cik":1067491, "tag":provider.REVENUE_TAG, "units":{"USD":[fact]}}
        with patch.object(provider, "_read", return_value=json.dumps(facts).encode()):
            item, = provider._filings()
        self.assertEqual(item["source_excerpt"], json.dumps(fact, sort_keys=True, separators=(",", ":")))
        self.assertEqual((item["locator"], item["value"], item["unit"]), ("/units/USD/0", "1000", "USD"))
        del fact["val"]
        with patch.object(provider, "_read", return_value=json.dumps(facts).encode()):
            with self.assertRaises(KeyError):
                provider._filings()

    def test_url_scope(self):
        with patch.object(provider.socket, "getaddrinfo") as dns:
            for url in ("file:///app/.env", "https://localhost/", "http://www.gov.uk/example",
                        "https://www.gov.uk:443.example.com/test"):
                with self.assertRaises(provider.SourceUnavailable):
                    provider._read(url)
            dns.assert_not_called()
        with patch.object(provider.socket, "getaddrinfo", return_value=[(0,0,0,"",("127.0.0.1",443))]):
            with self.assertRaises(provider.SourceUnavailable):
                provider._read(provider.SEC)

    def test_reviewed_archive_rows_and_outage_fallback(self):
        row = dict(adsh="0001193125-26-270520", cik="1067491", ticker="INFY", form="20-F",
                   taxonomy="ifrs", tag=provider.REVENUE_TAG, fiscal_year="2026", fiscal_period="FY",
                   duration_quarters=4, uom="USD", value=200)
        rows = [dict(row_idx=provider.ARCHIVE_OFFSET + n, truncated_cells=[],
                     row=dict(row, period_end=f"{year}-03-31", value=100 + n * 6))
                for n, year in enumerate((2025, 2026))]
        def read(url):
            if url == provider.ARCHIVE_URL:
                return json.dumps({"rows":rows}).encode()
            raise OSError("upstream unavailable")
        with patch.object(provider, "_read", side_effect=read):
            admitted, issues = provider.collect_detailed("live")
            self.assertEqual(len(admitted), 2)
            self.assertEqual([r["value"] for r in admitted], ["100", "106"])
            self.assertTrue(all(r["url"] == provider.ANNUAL_REPORT and r["fixture"] is False for r in admitted))
            self.assertEqual(len({r["id"] for r in admitted}), 2)
            self.assertIn("separately retrieved", issues[0])
            for field, wrong in (("cik", "1"), ("form", "6-K"), ("uom", "INR"), ("duration_quarters", 1),
                                 ("period_end", "2025-09-30"), ("value", "NaN")):
                with self.subTest(field=field), patch.dict(rows[0]["row"], {field:wrong}):
                    self.assertEqual(provider.collect_detailed("live")[0], [])

    def test_cash_and_balance_sheet_observations_use_their_statement_periods(self):
        responses = {}
        for metric, (offset, tag, _, _, _, quarters) in provider.ANNUAL_METRICS.items():
            rows = []
            for idx, year in enumerate((2025, 2026)):
                fact = dict(adsh=provider.ANNUAL_ACCESSION, cik="1067491", ticker="INFY", form="20-F",
                            taxonomy="ifrs", tag=tag, fiscal_year="2026", fiscal_period="FY",
                            duration_quarters=quarters, period_end=f"{year}-03-31", uom="USD",
                            value=-100 if metric == "operating_cash_flow" else 200)
                rows.append(dict(row_idx=offset+idx, truncated_cells=[], row=fact))
            responses[provider._archive_url(offset)] = {"rows": rows}

        with patch.object(provider, "_read", side_effect=lambda url: json.dumps(responses[url]).encode()):
            facts = provider._archived_financials()
            self.assertEqual(len(facts), 8)
            for item in facts:
                index = 0 if item["period_end"].startswith("2025") else 1
                entry = responses[item["distribution_url"]]["rows"][index]
                self.assertEqual(json.loads(item["source_excerpt"]), entry["row"])
                self.assertIn(str(entry["row_idx"]), item["distribution_locator"])
                self.assertEqual(item["distribution_revision"], provider.ARCHIVE_REVISION)
                if item["metric"] in {"current_assets", "current_liabilities"}:
                    self.assertEqual(item["period_type"], "instant")
                    self.assertNotIn("period_start", item)
                else:
                    self.assertEqual(item["period_type"], "duration")
                    self.assertTrue(item["period_start"].endswith("-04-01"))
            cash = next(item for item in facts if item["metric"] == "operating_cash_flow")
            self.assertEqual((cash["kind"], cash["value"]), ("cashflow", "-100"))
            source = responses[cash["distribution_url"]]["rows"][0]
            for changed in ({"uom":"INR"}, {"tag":"ProfitLoss"}, {"duration_quarters":0},
                            {"period_end":"2026-03-31"}, {"adsh":"wrong accession"}):
                with self.subTest(changed=changed), patch.dict(source["row"], changed):
                    with self.assertRaises(provider.SourceUnavailable):
                        provider._archived_financials()

    def test_publication_preserves_visible_provider_passage(self):
        path = "/government/news/example"
        item = dict(title="Published bulletin", base_path=path, first_published_at=provider.stamp(provider.now()),
                    public_updated_at=provider.stamp(provider.now()), document_type="press_release",
                    withdrawn_notice={},
                    details={"body":"<p>Infosys announced a trial.</p><blockquote><p>Infosys comment</p></blockquote><p hidden>Infosys note</p>"})
        with patch.object(provider, "_read", return_value=json.dumps(item).encode()):
            news, = provider._news_page(path)
        self.assertEqual(news["text"], "Infosys announced a trial.")
        self.assertEqual(provider._tone([news])["source_ids"], news["id"])

    def test_source_outage_does_not_supply_synthetic_fallback(self):
        with patch.object(provider, "_read", side_effect=OSError("offline")):
            rows, errors = provider.collect_detailed("live")
            self.assertEqual(rows, [])
            self.assertEqual(len(errors), 3)
            with self.assertRaises(provider.SourceUnavailable):
                provider.collect("live")
