"""Regression coverage for provider provenance and issuer routing."""
import json
import unittest
from unittest.mock import patch

from sources import company_filings as filings, provider


class IssuerCoverageTests(unittest.TestCase):
    def test_scope_and_vintage_for_selected_company(self):
        with patch.object(provider, "_news", side_effect=provider.SourceUnavailable("no qualifying news")) as news:
            rows, gaps = provider.collect_detailed("live", "MARUTI")
            self.assertEqual({r["symbol"] for r in rows}, {"MARUTI"})
            self.assertEqual({r["period_end"] for r in rows}, {"2025-03-31", "2026-03-31"})
            self.assertTrue(all(r["retrieval_mode"] == "pinned published observation" for r in rows))
            self.assertTrue(all("restated" in r["coverage"] for r in rows))
            self.assertTrue(any("no qualifying news" in gap for gap in gaps))
            news.assert_called_once_with("MARUTI")
        fixture = provider.collect("fixture", "MARUTI")
        self.assertTrue(all(row["fixture"] for row in fixture))
        self.assertEqual(next(row for row in fixture if row["kind"] == "price")["symbol"], "MARUTI")
        with self.assertRaisesRegex(ValueError, "Unsupported company"):
            provider.collect_detailed("live", "UNKNOWN")
        self.assertFalse(provider.verify_delta("url", filings.COMPANIES["WIPRO"]["filing_url"], [], "live", "MARUTI"))

    def test_sec_companies_validate_exact_row_identity_and_period(self):
        profile = filings.COMPANIES["HDFCBANK"]
        metric = next(m for m in filings.SEC_ROWS["HDFCBANK"] if m[1]=="total_assets")
        tag, _, _, _, start = metric
        rows = []
        for index, year in enumerate((2025,2026)):
            fact = dict(adsh=profile["accession"], cik=profile["cik"], ticker="HDB", form="20-F",
                        taxonomy="us-gaap", tag=tag, period_end=f"{year}-03-31", fiscal_year="2026",
                        fiscal_period="FY", uom="INR", duration_quarters=0, accepted_utc="2026-07-29T10:06:00Z",
                        value=123400+index)
            rows.append(dict(row_idx=start+index, truncated_cells=[], row=fact))
        def read(url):
            self.assertEqual(url, filings.archive_url(start))
            return json.dumps({"rows":rows}).encode()
        pair = filings._sec_pair(profile,metric,read)
        self.assertEqual(pair[0]["observed_at"], "2026-07-29T10:07:00Z")
        self.assertEqual(pair[0]["period_type"], "instant")
        self.assertNotIn("period_start",pair[0])
        self.assertEqual(pair[1]["cik"], "1144967")
        for value in ({"cik":"1123799"}, {"ticker":"IBN"}, {"adsh":"different"}, {"tag":"Revenue"},
                      {"duration_quarters":4}, {"uom":"USD"}, {"period_end":"2025-09-30"}):
            with self.subTest(value=value), patch.dict(rows[0]["row"], value), self.assertRaises(ValueError):
                filings._sec_pair(profile,metric,read)

    def test_pinned_rows_preserve_original_identity_time_and_link_after_outage(self):
        with patch.object(provider, "_read", side_effect=OSError("archive HTTP 429")):
            for symbol, expected in (("WIPRO",6), ("HDFCBANK",4), ("DRREDDY",6)):
                with self.subTest(symbol=symbol):
                    rows, gaps = provider.collect_detailed("live", symbol)
                    self.assertEqual(len(rows), expected)
                    self.assertTrue(any("CC0" in gap and "429" in gap for gap in gaps))
                    for row in rows:
                        self.assertEqual(row["retrieval_mode"], "pinned CC0 archive snapshot")
                        self.assertEqual(row["distribution_revision"], filings.ARCHIVE_REVISION)
                        self.assertEqual(row["symbol"], symbol)
                        self.assertEqual(row["accession"], filings.COMPANIES[symbol]["accession"])
                        self.assertTrue(row["retrieved_at"].startswith("2026-12-09T19:08:"))
                        self.assertIn("facts/train row",row["distribution_locator"])
                        self.assertEqual(json.loads(row["source_excerpt"])["cik"],row["cik"])
                        self.assertEqual(len(row["source_sha256"]),64)
        with patch.object(provider, "_read", side_effect=provider.SourceUnavailable("Revision mismatch")):
            rows, _ = provider.collect_detailed("live","WIPRO")
            self.assertEqual(rows,[])

    def test_survey_requires_identical_reviewed_document(self):
        with self.assertRaisesRegex(ValueError,"document changed"):
            filings.collect("IOC",lambda url:b"%PDF changed accounting columns")

    def test_news_cannot_attach_another_issuers_passage(self):
        path = "/government/news/scientific-collaboration"
        article = dict(title="Technology and business",base_path=path,first_published_at=provider.stamp(provider.now()),
                       public_updated_at=provider.stamp(provider.now()),document_type="news_story",
                       details={"body":"<p>Infosys discussed regional hiring.</p><p>Wipro announced a workshop.</p>"})
        with patch.object(provider,"_read",return_value=json.dumps(article).encode()):
            peers = provider._news_page(path, "WIPRO")
            original = provider._news_page(path, "INFY")
            self.assertEqual([i["text"] for i in peers],["Wipro announced a workshop."])
            self.assertEqual(peers[0]["symbol"],"WIPRO")
            self.assertIn("Wipro",provider._tone(peers)["text"])
            with self.assertRaisesRegex(provider.SourceUnavailable,"single issuer"):
                provider._tone(peers+original)
