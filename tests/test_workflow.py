from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import SimulatedInterruption, WorkflowRequest
from northstar.workflow import Workflow, approve_run


class WorkflowTests(unittest.TestCase):
    def request(self, run_id: str, resume: bool = False) -> WorkflowRequest:
        return WorkflowRequest(
            company="Aurora Semiconductor",
            ticker="AURA",
            input_path=ROOT / "data" / "raw" / "sample_aurora.csv",
            meta_path=ROOT / "data" / "raw" / "sample_aurora_meta.json",
            run_id=run_id,
            resume=resume,
        )

    def test_end_to_end_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workflow = Workflow(
                self.request("test-delivery"),
                ROOT,
                output_root=root / "output",
                state_root=root,
            )
            result = workflow.run()
            self.assertEqual(result["status"], "awaiting_approval")
            result = approve_run(
                ROOT,
                "test-delivery",
                "Test Owner",
                "Approve for automated verification.",
                output_root=root / "output",
                state_root=root,
            )
            self.assertEqual(result["status"], "delivered")
            html_path = Path(result["html"])
            pdf_path = Path(result["pdf"])
            self.assertIn("Aurora Semiconductor", html_path.read_text(encoding="utf-8"))
            self.assertEqual(pdf_path.read_bytes()[:5], b"%PDF-")
            review = json.loads((root / "output" / "audit" / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(review["verdict"], "pass")
            self.assertEqual(review["critical_count"], 0)

    def test_interrupted_run_resumes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = Workflow(
                self.request("test-recovery"),
                ROOT,
                output_root=root / "output",
                state_root=root,
            )
            with self.assertRaises(SimulatedInterruption):
                first.run(fail_after="collect_evidence")

            resumed = Workflow(
                self.request("test-recovery", resume=True),
                ROOT,
                output_root=root / "output",
                state_root=root,
            )
            result = resumed.run()
            self.assertEqual(result["status"], "awaiting_approval")
            result = approve_run(
                ROOT,
                "test-recovery",
                "Test Owner",
                "Approve after recovery.",
                output_root=root / "output",
                state_root=root,
            )
            self.assertEqual(result["status"], "delivered")
            state = json.loads(
                (root / ".state" / "runs" / "test-recovery" / "state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(state["status"], "delivered")
            self.assertIn("run_interrupted", [event["event"] for event in state["events"]])
            self.assertIn("state_loaded", [event["event"] for event in state["events"]])
            self.assertIn(
                "awaiting_human_approval",
                [event["event"] for event in state["events"]],
            )

    def test_critic_repair_loop(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            request = WorkflowRequest(
                company="Aurora Semiconductor",
                ticker="AURA",
                input_path=ROOT / "data" / "raw" / "sample_aurora.csv",
                meta_path=ROOT / "data" / "raw" / "sample_aurora_meta.json",
                run_id="test-repair",
                repair_demo=True,
            )
            workflow = Workflow(
                request,
                ROOT,
                output_root=root / "output",
                state_root=root,
            )
            result = workflow.run()
            self.assertEqual(result["status"], "awaiting_approval")
            state = json.loads(
                (root / ".state" / "runs" / "test-repair" / "state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(state["repair_rounds"], 1)
            events = [event["event"] for event in state["events"]]
            self.assertIn("repair_requested", events)
            review = json.loads(
                (root / "output" / "audit" / "review.json").read_text(encoding="utf-8")
            )
            self.assertEqual(review["verdict"], "pass")


if __name__ == "__main__":
    unittest.main()
