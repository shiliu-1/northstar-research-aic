from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.platypus import Table

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.pdf_extraction import extract_pdf_rows


class GenericPdfTests(unittest.TestCase):
    def test_common_financial_header_aliases_are_supported(self) -> None:
        rows = [
            [
                "Fiscal Year",
                "Net sales",
                "Gross income",
                "Income from operations",
                "Net earnings",
                "Cash from operations",
                "Capital expenditures",
                "Debt",
                "Cash and equivalents",
                "Diluted weighted average shares",
            ],
            [
                "FY2025",
                "1,510",
                "920",
                "305",
                "220",
                "360",
                "125",
                "140",
                "510",
                "103",
            ],
        ]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "aliased-financials.pdf"
            pdf = canvas.Canvas(str(path), pagesize=letter)
            table = Table(rows)
            width, height = table.wrapOn(pdf, 740, 500)
            table.drawOn(pdf, 28, 740 - height)
            pdf.save()

            extracted = extract_pdf_rows(path)
            self.assertEqual(len(extracted["rows"]), 1)
            row = extracted["rows"][0]
            self.assertEqual(row["period"], "FY2025")
            self.assertEqual(row["revenue"], "1510")
            self.assertEqual(row["operating_cash_flow"], "360")
            self.assertTrue(row["source_id"].startswith("PDF-P1-TEXT-R1"))

    @unittest.skipUnless(
        importlib.util.find_spec("fitz") is not None
        and importlib.util.find_spec("rapidocr_onnxruntime") is not None,
        "optional OCR runtime is not installed",
    )
    def test_image_only_pdf_uses_ocr_with_provenance(self) -> None:
        import pymupdf as fitz

        source = ROOT / "data" / "raw" / "sample_aurora_source.pdf"
        with tempfile.TemporaryDirectory() as temporary:
            scan_path = Path(temporary) / "aurora-scanned.pdf"
            with fitz.open(source) as source_pdf:
                source_page = source_pdf[0]
                pixmap = source_page.get_pixmap(
                    dpi=240,
                    colorspace=fitz.csRGB,
                    alpha=False,
                )
                scanned = fitz.open()
                page = scanned.new_page(
                    width=source_page.rect.width,
                    height=source_page.rect.height,
                )
                page.insert_image(page.rect, stream=pixmap.tobytes("png"))
                scanned.save(scan_path)
                scanned.close()

            previous = os.environ.get("NORTHSTAR_OCR_MIN_CONFIDENCE")
            os.environ["NORTHSTAR_OCR_MIN_CONFIDENCE"] = "0.70"
            try:
                extracted = extract_pdf_rows(scan_path)
            finally:
                if previous is None:
                    os.environ.pop("NORTHSTAR_OCR_MIN_CONFIDENCE", None)
                else:
                    os.environ["NORTHSTAR_OCR_MIN_CONFIDENCE"] = previous

            self.assertEqual(len(extracted["rows"]), 4)
            self.assertEqual(extracted["rows"][0]["period"], "FY2022")
            self.assertEqual(extracted["extraction_log"][0]["mode"], "ocr_line_reconstruction")
            self.assertEqual(
                extracted["extraction_log"][0]["engine"],
                "rapidocr_onnxruntime",
            )
            self.assertGreater(
                extracted["extraction_log"][0]["mean_confidence"],
                0.70,
            )
            self.assertTrue(
                extracted["rows"][0]["source_id"].startswith("SYN-AURA-")
            )
            self.assertIn("ocr_evidence", extracted)


if __name__ == "__main__":
    unittest.main()
