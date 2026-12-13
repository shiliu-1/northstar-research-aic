from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.checks import calculate_metrics, load_evidence, validate_evidence


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.input_path = ROOT / "data" / "raw" / "sample_aurora.csv"
        self.meta_path = ROOT / "data" / "raw" / "sample_aurora_meta.json"
        self.evidence = load_evidence(
            self.input_path, self.meta_path, "Aurora Semiconductor", "AURA"
        )

    def test_valid_dataset_passes(self) -> None:
        checks = validate_evidence(
            self.evidence["rows"], self.evidence["metadata"]
        )
        self.assertTrue(all(check.ok for check in checks))

    def test_gross_profit_cannot_exceed_revenue(self) -> None:
        rows = copy.deepcopy(self.evidence["rows"])
        rows[0]["gross_profit"] = rows[0]["revenue"] + 1
        checks = validate_evidence(rows, self.evidence["metadata"])
        self.assertTrue(any(not check.ok for check in checks))

    def test_metrics_reconcile(self) -> None:
        metrics = calculate_metrics(self.evidence)
        self.assertAlmostEqual(
            metrics["latest"]["revenue_growth"],
            metrics["series"]["revenue"][-1] / metrics["series"]["revenue"][-2] - 1,
        )
        self.assertAlmostEqual(
            metrics["latest"]["free_cash_flow"],
            self.evidence["rows"][-1]["operating_cash_flow"]
            - self.evidence["rows"][-1]["capex"],
        )
        self.assertEqual(metrics["latest_source_id"], "SYN-AURA-FY2025")

    def test_pdf_source_table_is_extracted(self) -> None:
        pdf_path = ROOT / "data" / "raw" / "sample_aurora_source.pdf"
        evidence = load_evidence(
            pdf_path,
            self.meta_path,
            "Aurora Semiconductor",
            "AURA",
        )
        self.assertEqual(evidence["input_format"], "pdf")
        self.assertEqual(len(evidence["rows"]), 4)
        self.assertEqual(evidence["rows"][-1]["source_id"], "SYN-AURA-FY2025")
        self.assertEqual(
            evidence["extraction"]["method"], "pdfplumber_table_extraction"
        )


if __name__ == "__main__":
    unittest.main()
