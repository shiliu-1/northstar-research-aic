from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import SimulatedInterruption, WorkflowRequest
from northstar.workflow import (
    Workflow,
    approve_run,
    request_changes,
    resume_after_changes,
)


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
            team = json.loads(
                (root / "output" / "audit" / "team-contract.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertGreaterEqual(len(team["roles"]), 8)
            self.assertEqual(
                len({role["mission"] for role in team["roles"]}),
                len(team["roles"]),
            )
            ledger = json.loads(
                (root / "output" / "audit" / "handoff-ledger.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(ledger["status"], "delivered")
            self.assertEqual(
                [entry["stage"] for entry in ledger["handoffs"]],
                [
                    "validate_request",
                    "collect_evidence",
                    "compute_metrics",
                    "draft_report",
                    "critic_review",
                    "render_delivery",
                    "verify_delivery",
                    "human_approval",
                    "finalize_delivery",
                ],
            )
            self.assertTrue(
                all(entry["artifact_hashes"] for entry in ledger["handoffs"])
            )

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

    def test_human_change_request_reopens_report_and_rechecks_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workflow = Workflow(
                self.request("test-human-changes"),
                ROOT,
                output_root=root / "output",
                state_root=root,
            )
            result = workflow.run()
            self.assertEqual(result["status"], "awaiting_approval")

            rejected = request_changes(
                ROOT,
                "test-human-changes",
                "Test Owner",
                "Add explicit explanation of the net cash position and its limits.",
                output_root=root / "output",
                state_root=root,
            )
            self.assertEqual(rejected["status"], "changes_requested")
            rejection = json.loads(
                (root / "output" / "audit" / "rejection.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(rejection["decision"], "changes_requested")
            self.assertIn("net cash position", rejection["notes"])
            state = json.loads(
                (root / ".state" / "runs" / "test-human-changes" / "state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(state["status"], "changes_requested")
            self.assertEqual(state["human_change_rounds"], 1)
            self.assertNotIn("draft_report", state["completed"])
            self.assertIn(
                "changes_requested",
                [event["event"] for event in state["events"]],
            )

            resumed = resume_after_changes(
                ROOT,
                "test-human-changes",
                output_root=root / "output",
                state_root=root,
            )
            self.assertEqual(resumed["status"], "awaiting_approval")
            draft = json.loads(
                (root / "output" / "audit" / "draft.json").read_text(encoding="utf-8")
            )
            self.assertTrue(
                any(
                    "net cash position" in paragraph
                    for paragraph in draft["paragraphs"]
                )
            )
            review = json.loads(
                (root / "output" / "audit" / "review.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(review["verdict"], "pass")
            state = json.loads(
                (root / ".state" / "runs" / "test-human-changes" / "state.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(state["status"], "awaiting_approval")


if __name__ == "__main__":
    unittest.main()
