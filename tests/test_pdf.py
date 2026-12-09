import base64
import io
import json
import sys
import unittest
from unittest.mock import patch

from desk import storage, workflow
from sources.provider import verify_pdf_pages

DEPS = storage.ROOT / ".state/pdf-deps"


def packet(pages):
    """Build a short PDF page for each sequence of ASCII test lines."""
    with patch.object(sys, "path", [str(DEPS), *sys.path]):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    for width, lines in pages:
        page = writer.add_blank_page(width=width, height=300)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                 NameObject("/Subtype"): NameObject("/Type1"),
                                 NameObject("/BaseFont"): NameObject("/Helvetica")})
        page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
        content = DecodedStreamObject()
        statements = []
        for index, line in enumerate(lines):
            statements.append(f"BT /F1 12 Tf 20 {250 - 24 * index} Td ({line}) Tj ET")
        content.set_data("\n".join(statements).encode("ascii"))
        page[NameObject("/Contents")] = writer._add_object(content)
    buf = io.BytesIO()
    writer.write(buf)
    return base64.b64encode(buf.getvalue()).decode()


@unittest.skipUnless((DEPS / "tessdata/eng.traineddata").is_file(), "make pdf-reader for rendered PDF tests")
class RenderedPdfTests(unittest.TestCase):
    def test_multipage_filing_with_heading_and_unrelated_cover(self):
        amendment, = json.loads((storage.ROOT / "fixtures/infosys-amendments.json").read_text())
        challenge = workflow.validate("pdf", packet([
            (800, ["Financial statements", "Quarterly supplement"]),
            (800, ["Revenue", amendment["text"], "End of statement"]),
        ]))
        self.assertEqual(challenge["reviewed_pages"], 2)
        self.assertEqual(challenge["passages"][1]["visual_agreement"], "matched")
        self.assertEqual(verify_pdf_pages(challenge["passages"], [], "fixture"), [amendment])

    def test_clipped_print_layout_and_blank_page(self):
        amendment, = json.loads((storage.ROOT / "fixtures/infosys-amendments.json").read_text())
        # The printed page width truncates a line that is present in the text layer.
        challenge = workflow.validate("pdf", packet([(300, [amendment["text"]]), (800, [])]))
        self.assertEqual(challenge["passages"][0]["visual_agreement"], "text differs from rendering")
        self.assertEqual(challenge["passages"][1]["visual_agreement"], "no text layer")
        self.assertFalse(verify_pdf_pages(challenge["passages"], [], "fixture"))

    def test_unreviewed_pages_cannot_supply_evidence(self):
        challenge = workflow.validate("pdf", packet([(600, [])] * 3 + [(600, ["Fourth page"])]))
        self.assertEqual(challenge["page_count"], 4)
        self.assertEqual(challenge["reviewed_pages"], 3)
        self.assertFalse(any(p["page"] == 4 for p in challenge["passages"]))

    def test_busy_parser_slots(self):
        with workflow.pdf_readers, workflow.pdf_readers:
            with self.assertRaisesRegex(ValueError, "capacity_reached"):
                workflow.validate("pdf", packet([(800, [])]))
