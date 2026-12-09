import json
import unittest
from unittest.mock import patch

from sources import provider


class ProviderTests(unittest.TestCase):
    def test_live_pdf_requires_full_independently_retrieved_passage(self):
        source = {"text": "An attributed official announcement.", "id": "bulletin"}
        page = {"excerpt": source["text"], "truncated": False}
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

    def test_declared_currency_basis_and_period(self):
        fact = {"val": 1000, "accn":"0001067491-25-000001", "start":"2024-04-01", "end":"2025-03-31",
                "filed":"2025-06-01", "form":"20-F"}
        facts = {"taxonomy":"ifrs-full", "cik":1067491, "tag":"Revenue", "units":{"USD":[fact]}}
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

    def test_publication_preserves_visible_provider_passage(self):
        path = "/government/news/example"
        item = dict(title="Published bulletin", base_path=path, first_published_at=provider.stamp(provider.now()),
                    public_updated_at=provider.stamp(provider.now()), document_type="press_release",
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
