from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.agents import CriticAgent
from northstar.checks import calculate_metrics, load_evidence
from northstar.provider import DeterministicProvider, ReplayProvider


class AgentTests(unittest.TestCase):
    def test_critic_compares_numbers_not_number_formatting(self) -> None:
        evidence = load_evidence(
            ROOT / "data/raw/sample_aurora.csv",
            ROOT / "data/raw/sample_aurora_meta.json",
            "Aurora Semiconductor",
            "AURA",
        )
        metrics = calculate_metrics(evidence)
        critic = CriticAgent(
            DeterministicProvider(),
            ROOT / "prompts/critic_agent.md",
        )
        draft = {
            "paragraphs": [
                "Synthetic data: revenue was 1510.0 in FY2025 and grew 14.39% "
                "(SYN-AURA-FY2025).",
                "Operating margin was 20.20% and free cash flow was 235.0.",
                "This is not a valuation and human approval is required.",
            ]
        }
        review = critic.review(draft, evidence, metrics)
        missing = [
            finding
            for finding in review["findings"]
            if finding["code"].startswith("missing_metric_")
        ]
        self.assertEqual(missing, [])

    def test_replay_provider_returns_recorded_model_text(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            audit = project / "output/runs/source/audit"
            audit.mkdir(parents=True)
            (audit / "draft.json").write_text(
                '{"model_commentary":"recorded report",'
                '"model_audit":{"model":"demo-model"}}',
                encoding="utf-8",
            )
            (audit / "review.json").write_text(
                '{"model_commentary":"recorded critic",'
                '"model_audit":{"model":"demo-model"}}',
                encoding="utf-8",
            )
            provider = ReplayProvider(project, "source")
            report = provider.complete("report", "system", {})
            critic = provider.complete("critic", "system", {})
            self.assertEqual(report.text, "recorded report")
            self.assertEqual(critic.text, "recorded critic")
            self.assertEqual(report.model, "demo-model")


if __name__ == "__main__":
    unittest.main()
