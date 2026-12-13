from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.evolution import adopt, evaluate, propose


class EvolutionTests(unittest.TestCase):
    def test_feedback_proposal_evaluation_and_adoption(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            run_root = project / "output" / "runs" / "feedback-run"
            audit = run_root / "audit"
            audit.mkdir(parents=True)
            (audit / "review.json").write_text(
                json.dumps({"verdict": "pass", "findings": []}),
                encoding="utf-8",
            )
            (audit / "approval.json").write_text(
                json.dumps({"approved_by": "Test Owner"}),
                encoding="utf-8",
            )
            state_dir = project / ".state" / "runs" / "feedback-run"
            state_dir.mkdir(parents=True)
            (state_dir / "state.json").write_text(
                json.dumps({"status": "delivered"}),
                encoding="utf-8",
            )
            tests_dir = project / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_smoke.py").write_text(
                "import unittest\n"
                "class Smoke(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        self.assertTrue(True)\n",
                encoding="utf-8",
            )

            proposal = propose(
                project,
                "feedback-run",
                "Please make the model provider status visible in the delivery manifest.",
            )
            evaluated = evaluate(project, proposal["proposal_id"])
            self.assertEqual(evaluated["evaluation"]["status"], "supported")
            adopted = adopt(project, proposal["proposal_id"], "Test Owner")
            self.assertEqual(adopted["adoption"]["status"], "adopted")


if __name__ == "__main__":
    unittest.main()
