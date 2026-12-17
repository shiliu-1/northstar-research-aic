from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .agents import AnalysisAgent, CriticAgent, EvidenceAgent, ReportAgent, write_json
from .models import STAGES, SimulatedInterruption, ValidationBlocked, WorkflowRequest
from .provider import ModelProvider, ReplayProvider, build_provider
from .reporting import (
    create_metrics_chart,
    render_html,
    render_pdf,
    write_delivery_manifest,
)
from .state import StateStore, request_hash, utc_now
from .team import handoff_payload, team_contract_payload


def create_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{stamp}-{uuid.uuid4().hex[:6]}"


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-")
    return cleaned or "run"


class Workflow:
    def __init__(
        self,
        request: WorkflowRequest,
        project_root: Path,
        provider: ModelProvider | None = None,
        output_root: Path | None = None,
        state_root: Path | None = None,
    ) -> None:
        self.request = request
        self.project_root = project_root.resolve()
        self.output_root = (
            output_root.resolve()
            if output_root
            else self.project_root / "output" / "runs" / request.run_id
        )
        self.state_project_root = state_root.resolve() if state_root else self.project_root
        self.store = StateStore(self.state_project_root, request.run_id)
        if provider is None and request.provider_mode == "replay":
            self.provider = ReplayProvider(
                self.project_root, request.replay_source_run
            )
        else:
            self.provider = provider or build_provider(request.provider_mode)
        self.evidence_agent = EvidenceAgent()
        self.analysis_agent = AnalysisAgent()
        self.report_agent = ReportAgent(
            self.provider, self.project_root / "prompts" / "report_agent.md"
        )
        self.critic_agent = CriticAgent(
            self.provider, self.project_root / "prompts" / "critic_agent.md"
        )

    @property
    def audit_dir(self) -> Path:
        return self.output_root / "audit"

    def run(self, fail_after: str | None = None, resume: bool | None = None) -> dict[str, Any]:
        resume = self.request.resume if resume is None else resume
        request_payload = self._request_payload()
        if resume:
            self.store.load()
            assert self.store.state is not None
            if self.store.state["request_hash"] != request_hash(request_payload):
                raise ValidationBlocked(
                    "Resume request does not match the original company, ticker, or inputs."
                )
        else:
            self.store.create(request_payload)

        self.output_root.mkdir(parents=True, exist_ok=True)
        self.audit_dir.mkdir(parents=True, exist_ok=True)

        cursor = 0
        while cursor < len(STAGES):
            stage = STAGES[cursor]
            if self.store.is_complete(stage):
                cursor += 1
                continue
            if stage == "human_approval":
                approval_path = self.audit_dir / "approval.json"
                if not approval_path.is_file():
                    self.store.await_human_approval()
                    return self._result("awaiting_approval")
                self.store.checkpoint(
                    stage,
                    "Human Owner",
                    [self._relative(approval_path)],
                )
                self._sync_handoff_ledger()
                cursor += 1
                continue
            try:
                artifacts = self._run_stage(stage)
                actor = {
                    "validate_request": "Orchestrator",
                    "collect_evidence": "Evidence Agent",
                    "compute_metrics": "Analysis Agent",
                    "draft_report": "Report Agent",
                    "critic_review": "Critic Agent",
                    "render_delivery": "Renderer Agent",
                    "verify_delivery": "Orchestrator",
                    "finalize_delivery": "Orchestrator",
                }[stage]
                self.store.checkpoint(stage, actor, artifacts)
                self._sync_handoff_ledger()

                if stage == "critic_review":
                    review = json.loads((self.audit_dir / "review.json").read_text(encoding="utf-8"))
                    if review["verdict"] != "pass":
                        assert self.store.state is not None
                        if self.store.state["repair_rounds"] >= 2:
                            self.store.block(stage, "Critic findings remain after two repair rounds.")
                            raise ValidationBlocked("Critic review blocked delivery after two repairs.")
                        self.store.set_repair(review["findings"])
                        self.store.invalidate_from("draft_report")
                        cursor = STAGES.index("draft_report")
                        continue
                    self.store.clear_repair()

                if fail_after == stage:
                    next_index = min(cursor + 1, len(STAGES) - 1)
                    self.store.interrupt(stage, STAGES[next_index])
                    raise SimulatedInterruption(
                        f"Recovery demonstration stopped after stage '{stage}'."
                    )
                cursor += 1
            except SimulatedInterruption:
                raise
            except Exception as exc:
                self.store.block(stage, str(exc))
                raise

        self.store.mark_delivered()
        manifest_path = self.output_root / "delivery-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["status"] = "delivered"
        manifest["state_file"] = str(
            self.store.state_path.resolve().relative_to(
                self.state_project_root.resolve()
            )
        )
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        self._sync_handoff_ledger()
        return self._result("delivered")

    def _run_stage(self, stage: str) -> list[str]:
        if stage == "validate_request":
            if not self.request.company.strip() or not self.request.ticker.strip():
                raise ValidationBlocked("Company and ticker are required.")
            for path in (self.request.input_path, self.request.meta_path):
                if not path.is_file():
                    raise ValidationBlocked(f"Input file does not exist: {path}")
            payload = {
                "company": self.request.company,
                "ticker": self.request.ticker,
                "task_definition": self.request.task_definition,
                "input": self._portable_reference(self.request.input_path),
                "metadata": self._portable_reference(self.request.meta_path),
                "checks": ["input_files_present", "identity_present"],
            }
            path = self.audit_dir / "request.json"
            write_json(path, payload)
            contract_path = self.audit_dir / "team-contract.json"
            write_json(contract_path, team_contract_payload())
            return [self._relative(path), self._relative(contract_path)]

        if stage == "collect_evidence":
            evidence = self.evidence_agent.collect(
                self.request.input_path,
                self.request.meta_path,
                self.request.company,
                self.request.ticker,
            )
            evidence["task_definition"] = self.request.task_definition
            path = self.audit_dir / "evidence.json"
            write_json(path, evidence)
            checks_path = self.audit_dir / "check-results.json"
            write_json(checks_path, {"checks": evidence["checks"]})
            return [self._relative(path), self._relative(checks_path)]

        if stage == "compute_metrics":
            evidence = self._load_artifact("evidence.json")
            metrics = self.analysis_agent.analyze(evidence)
            path = self.audit_dir / "metrics.json"
            write_json(path, metrics)
            return [self._relative(path)]

        if stage == "draft_report":
            evidence = self._load_artifact("evidence.json")
            metrics = self._load_artifact("metrics.json")
            assert self.store.state is not None
            findings = self.store.state.get("repair_findings", [])
            draft = self.report_agent.draft(
                evidence,
                metrics,
                findings,
                simulate_critic_failure=(
                    self.request.repair_demo
                    and self.store.state.get("repair_rounds", 0) == 0
                ),
            )
            path = self.audit_dir / "draft.json"
            write_json(path, draft)
            return [self._relative(path)]

        if stage == "critic_review":
            evidence = self._load_artifact("evidence.json")
            metrics = self._load_artifact("metrics.json")
            draft = self._load_artifact("draft.json")
            review = self.critic_agent.review(draft, evidence, metrics)
            path = self.audit_dir / "review.json"
            write_json(path, review)
            return [self._relative(path)]

        if stage == "render_delivery":
            evidence = self._load_artifact("evidence.json")
            metrics = self._load_artifact("metrics.json")
            draft = self._load_artifact("draft.json")
            review = self._load_artifact("review.json")
            chart_path = self.output_root / "metrics-chart.png"
            create_metrics_chart(metrics, chart_path)
            html_path = self.output_root / "brief.html"
            pdf_path = self.output_root / "brief.pdf"
            render_html(metrics, draft, review, evidence, chart_path, html_path)
            render_pdf(metrics, draft, review, evidence, chart_path, pdf_path)
            return [
                self._relative(chart_path),
                self._relative(html_path),
                self._relative(pdf_path),
            ]

        if stage == "verify_delivery":
            html_path = self.output_root / "brief.html"
            pdf_path = self.output_root / "brief.pdf"
            chart_path = self.output_root / "metrics-chart.png"
            errors: list[str] = []
            if not html_path.is_file() or html_path.stat().st_size < 1000:
                errors.append("HTML brief missing or too small")
            if not pdf_path.is_file() or pdf_path.stat().st_size < 1000:
                errors.append("PDF brief missing or too small")
            elif pdf_path.read_bytes()[:5] != b"%PDF-":
                errors.append("PDF header is invalid")
            if not chart_path.is_file() or chart_path.stat().st_size < 1000:
                errors.append("Metrics chart missing or too small")
            review = self._load_artifact("review.json")
            draft = self._load_artifact("draft.json")
            if review["verdict"] != "pass":
                errors.append("Critic review did not pass")
            if errors:
                raise ValidationBlocked("; ".join(errors))
            check_results = {
                "html_readable": True,
                "pdf_header_valid": True,
                "chart_present": True,
                "critic_passed": True,
                "human_approval_required": True,
            }
            path = self.output_root / "delivery-manifest.json"
            write_delivery_manifest(
                path,
                self.request.run_id,
                {
                    "html": html_path,
                    "pdf": pdf_path,
                    "chart": chart_path,
                    "evidence": self.audit_dir / "evidence.json",
                    "metrics": self.audit_dir / "metrics.json",
                    "draft": self.audit_dir / "draft.json",
                    "review": self.audit_dir / "review.json",
                },
                [
                    {"name": name, "ok": value}
                    for name, value in check_results.items()
                ],
                status="awaiting_approval",
                model_runtime=[
                    draft.get("model_audit", {}),
                    review.get("model_audit", {}),
                ],
                project_root=self.project_root,
            )
            return [self._relative(path)]

        if stage == "finalize_delivery":
            approval = self._load_artifact("approval.json")
            evidence = self._load_artifact("evidence.json")
            metrics = self._load_artifact("metrics.json")
            draft = self._load_artifact("draft.json")
            review = self._load_artifact("review.json")
            chart_path = self.output_root / "metrics-chart.png"
            html_path = self.output_root / "brief.html"
            pdf_path = self.output_root / "brief.pdf"
            render_html(
                metrics,
                draft,
                review,
                evidence,
                chart_path,
                html_path,
                approval=approval,
            )
            render_pdf(
                metrics,
                draft,
                review,
                evidence,
                chart_path,
                pdf_path,
                approval=approval,
            )
            if pdf_path.read_bytes()[:5] != b"%PDF-":
                raise ValidationBlocked(
                    "Approved PDF delivery failed final header verification."
                )
            manifest_path = self.output_root / "delivery-manifest.json"
            write_delivery_manifest(
                manifest_path,
                self.request.run_id,
                {
                    "html": html_path,
                    "pdf": pdf_path,
                    "chart": chart_path,
                    "evidence": self.audit_dir / "evidence.json",
                    "metrics": self.audit_dir / "metrics.json",
                    "draft": self.audit_dir / "draft.json",
                    "review": self.audit_dir / "review.json",
                    "approval": self.audit_dir / "approval.json",
                },
                [
                    {"name": "html_readable", "ok": True},
                    {"name": "pdf_header_valid", "ok": True},
                    {"name": "chart_present", "ok": True},
                    {"name": "critic_passed", "ok": review["verdict"] == "pass"},
                    {"name": "human_approval_required", "ok": True},
                    {"name": "human_approval_recorded", "ok": True},
                ],
                status="delivered",
                approval=approval,
                model_runtime=[
                    draft.get("model_audit", {}),
                    review.get("model_audit", {}),
                ],
                project_root=self.project_root,
            )
            self.store.checkpoint(
                "render_delivery",
                "Renderer Agent",
                [
                    self._relative(chart_path),
                    self._relative(html_path),
                    self._relative(pdf_path),
                ],
            )
            self.store.checkpoint(
                "verify_delivery",
                "Orchestrator",
                [self._relative(manifest_path)],
            )
            return [self._relative(manifest_path)]

        raise ValueError(f"Unknown stage: {stage}")

    def _load_artifact(self, name: str) -> dict[str, Any]:
        return json.loads((self.audit_dir / name).read_text(encoding="utf-8"))

    def _sync_handoff_ledger(self) -> None:
        assert self.store.state is not None
        path = self.audit_dir / "handoff-ledger.json"
        write_json(path, handoff_payload(self.store.state))

    def _relative(self, path: Path) -> str:
        return str(path.resolve().relative_to(self.state_project_root.resolve()))

    def _portable_reference(self, path: Path) -> str:
        resolved = path.resolve()
        try:
            return resolved.relative_to(self.project_root.resolve()).as_posix()
        except ValueError as exc:
            raise ValidationBlocked(
                f"Input must be inside the project folder for portable state: {path.name}"
            ) from exc

    def _request_payload(self) -> dict[str, Any]:
        payload = self.request.as_dict()
        payload["input_path"] = self._portable_reference(self.request.input_path)
        payload["meta_path"] = self._portable_reference(self.request.meta_path)
        return payload

    def _result(self, status: str) -> dict[str, Any]:
        return {
            "run_id": self.request.run_id,
            "status": status,
            "output_dir": str(self.output_root),
            "html": str(self.output_root / "brief.html"),
            "pdf": str(self.output_root / "brief.pdf"),
            "manifest": str(self.output_root / "delivery-manifest.json"),
        }


def _workflow_from_run_state(
    project_root: Path,
    run_id: str,
    output_root: Path | None = None,
    state_root: Path | None = None,
) -> tuple[dict[str, Any], Workflow]:
    project_root = project_root.resolve()
    state_base = state_root.resolve() if state_root else project_root
    state_path = state_base / ".state" / "runs" / run_id / "state.json"
    if not state_path.is_file():
        raise FileNotFoundError(f"Run state not found: {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    request_data = state["request"]
    input_path = Path(request_data["input_path"])
    meta_path = Path(request_data["meta_path"])
    if not input_path.is_absolute():
        input_path = project_root / input_path
    if not meta_path.is_absolute():
        meta_path = project_root / meta_path
    request = WorkflowRequest(
        company=request_data["company"],
        ticker=request_data["ticker"],
        input_path=input_path,
        meta_path=meta_path,
        run_id=run_id,
        resume=True,
        provider_mode=request_data.get("provider_mode", "deterministic"),
        repair_demo=bool(request_data.get("repair_demo", False)),
        replay_source_run=request_data.get(
            "replay_source_run", "data/recorded_model_transcript.json"
        ),
        task_definition=request_data.get(
            "task_definition",
            "Assess the supplied financial evidence without fetching market data.",
        ),
    )
    workflow = Workflow(
        request,
        project_root,
        provider=build_provider(request.provider_mode),
        output_root=output_root,
        state_root=state_base,
    )
    return state, workflow


def approve_run(
    project_root: Path,
    run_id: str,
    approved_by: str,
    notes: str = "",
    output_root: Path | None = None,
    state_root: Path | None = None,
) -> dict[str, Any]:
    """Record explicit human approval and complete the delivery gate."""
    state, workflow = _workflow_from_run_state(
        project_root,
        run_id,
        output_root=output_root,
        state_root=state_root,
    )
    if state.get("status") not in {"awaiting_approval", "running", "delivered"}:
        raise ValidationBlocked(
            f"Run cannot be approved from status '{state.get('status')}'."
        )
    if not approved_by.strip():
        raise ValidationBlocked("Human approver name is required.")

    approval = {
        "run_id": run_id,
        "approved_by": approved_by.strip(),
        "approved_at": utc_now(),
        "notes": notes.strip(),
        "decision": "approved_for_delivery",
        "scope": "Research prototype output only; not investment advice.",
    }
    write_json(workflow.audit_dir / "approval.json", approval)
    return workflow.run(resume=True)


def request_changes(
    project_root: Path,
    run_id: str,
    rejected_by: str,
    notes: str,
    output_root: Path | None = None,
    state_root: Path | None = None,
) -> dict[str, Any]:
    """Record a Human Owner rejection and reopen the draft stage."""
    if not rejected_by.strip():
        raise ValidationBlocked("Human reviewer name is required.")
    if not notes.strip():
        raise ValidationBlocked("A concrete change request is required.")
    state, workflow = _workflow_from_run_state(
        project_root,
        run_id,
        output_root=output_root,
        state_root=state_root,
    )
    if state.get("status") != "awaiting_approval":
        raise ValidationBlocked(
            f"Changes cannot be requested from status '{state.get('status')}'."
        )
    finding = {
        "severity": "critical",
        "code": "human_change_requested",
        "message": notes.strip(),
        "evidence": {"source": "Human Owner", "reviewer": rejected_by.strip()},
    }
    rejection = {
        "run_id": run_id,
        "rejected_by": rejected_by.strip(),
        "rejected_at": utc_now(),
        "notes": notes.strip(),
        "decision": "changes_requested",
        "return_to_stage": "draft_report",
        "findings": [finding],
    }
    write_json(workflow.audit_dir / "rejection.json", rejection)
    workflow.store.load()
    try:
        workflow.store.request_changes(rejected_by.strip(), notes.strip(), [finding])
    except ValueError as error:
        raise ValidationBlocked(str(error)) from error
    return workflow._result("changes_requested")


def resume_after_changes(
    project_root: Path,
    run_id: str,
    output_root: Path | None = None,
    state_root: Path | None = None,
) -> dict[str, Any]:
    """Re-run report, critic, render, and verification after a change request."""
    state, workflow = _workflow_from_run_state(
        project_root,
        run_id,
        output_root=output_root,
        state_root=state_root,
    )
    if state.get("status") != "changes_requested":
        raise ValidationBlocked(
            f"Run cannot be revised from status '{state.get('status')}'."
        )
    return workflow.run(resume=True)
