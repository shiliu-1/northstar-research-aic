from __future__ import annotations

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


if __name__ == "__main__":
    unittest.main()
