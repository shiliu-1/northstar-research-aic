from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .models import STAGES


@dataclass(frozen=True)
class RoleContract:
    name: str
    group: str
    mission: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    tools: tuple[str, ...]
    skills: tuple[str, ...]
    knowledge_sources: tuple[str, ...]
    permissions: tuple[str, ...]
    decision_scope: str
    failure_policy: str


@dataclass(frozen=True)
class StageContract:
    stage: str
    producer: str
    consumer: str
    acceptance_gate: str
    required_artifacts: tuple[str, ...]
    failure_policy: str


ROLE_CONTRACTS: tuple[RoleContract, ...] = (
    RoleContract(
        name="Human Owner",
        group="Ownership",
        mission="Define the task, approve model use, and retain release authority.",
        inputs=("customer_need", "risk_boundaries", "approval_or_change_request"),
        outputs=("task_definition", "approval.json", "rejection.json"),
        tools=("browser_workbench", "approve_run.py", "request_changes.py"),
        skills=("financial_judgment", "product_ownership"),
        knowledge_sources=("customer_requirements", "limitations", "audit_trail"),
        permissions=("set_scope", "approve_release", "request_changes"),
        decision_scope="Business intent, acceptable evidence boundaries, and final use.",
        failure_policy="Withhold approval and require revision; never auto-publish.",
    ),
    RoleContract(
        name="Orchestrator",
        group="Control",
        mission="Compile the stage plan, route agents, enforce budgets, and own state.",
        inputs=("request.json", "state.json", "checkpoint_hashes"),
        outputs=("team-contract.json", "handoff-ledger.json", "workflow state"),
        tools=("workflow.py", "state.py", "team.py"),
        skills=("workflow_control", "recovery", "budget_enforcement"),
        knowledge_sources=("stage contracts", "role contracts", "acceptance criteria"),
        permissions=("route_stages", "retry_within_budget", "block_or_resume"),
        decision_scope="Control-flow decisions only; cannot invent financial facts.",
        failure_policy="Checkpoint, block, or resume from verified state.",
    ),
    RoleContract(
        name="Evidence Agent",
        group="Evidence",
        mission="Convert CSV or PDF evidence into normalized rows with provenance.",
        inputs=("source_file", "metadata", "task_definition"),
        outputs=("evidence.json", "check-results.json", "source_id map"),
        tools=("csv parser", "pdfplumber", "OCR adapter", "provenance rules"),
        skills=("table_normalization", "header_alias_matching", "ocr_fallback"),
        knowledge_sources=("raw inputs", "metadata", "source schema"),
        permissions=("read_source_files", "write_evidence_artifacts"),
        decision_scope="Extraction strategy selection and provenance assignment.",
        failure_policy="Reject unreadable evidence instead of inventing rows.",
    ),
    RoleContract(
        name="Analysis Agent",
        group="Analysis",
        mission="Compute authoritative metrics from evidence that already passed Gate 1.",
        inputs=("evidence.json", "formula_policy"),
        outputs=("metrics.json", "formula_notes", "trajectory_checks"),
        tools=("checks.py", "Python arithmetic"),
        skills=("financial_statement_analysis", "deterministic_calculation"),
        knowledge_sources=("checked evidence", "explicit accounting identities"),
        permissions=("calculate_metrics", "write_metrics_artifact"),
        decision_scope="Formula implementation and derived metric presentation.",
        failure_policy="Stop when inputs or accounting identities are invalid.",
    ),
    RoleContract(
        name="Report Agent",
        group="Generation",
        mission="Write a bounded evidence-grounded earnings brief.",
        inputs=("metrics.json", "evidence.json", "repair_findings"),
        outputs=("draft.json", "key_figures", "model_audit"),
        tools=("report provider", "report_agent prompt", "earnings-brief skill"),
        skills=("financial_narrative", "source_citation", "revision_following"),
        knowledge_sources=("checked metrics", "source IDs", "task contract"),
        permissions=("write_draft_only",),
        decision_scope="Narrative structure, interpretation, and wording within scope.",
        failure_policy="Use recorded fallback or stop; never alter authoritative metrics.",
    ),
    RoleContract(
        name="Critic Agent",
        group="Assurance",
        mission="Independently challenge the draft and block unsupported output.",
        inputs=("draft.json", "evidence.json", "metrics.json"),
        outputs=("review.json", "severity_findings", "pass_or_repair_verdict"),
        tools=("critic provider", "critic_agent prompt", "numeric tolerance checker"),
        skills=("adversarial_review", "numeric_reconciliation", "scope_checking"),
        knowledge_sources=("acceptance rubric", "checked evidence", "source map"),
        permissions=("block_delivery", "request_repair"),
        decision_scope="Identify defects and severity; cannot rewrite the draft.",
        failure_policy="Return repair findings; after two failed rounds, block.",
    ),
    RoleContract(
        name="Renderer Agent",
        group="Delivery",
        mission="Turn the accepted draft into deterministic institutional artifacts.",
        inputs=("draft.json", "metrics.json", "evidence.json", "review.json"),
        outputs=("brief.html", "brief.pdf", "metrics-chart.png"),
        tools=("ReportLab", "Pillow", "reporting.py"),
        skills=("document_rendering", "charting", "release_badging"),
        knowledge_sources=("accepted artifacts", "report template", "approval record"),
        permissions=("write_run_outputs",),
        decision_scope="Presentation and layout only; cannot change facts or verdicts.",
        failure_policy="Fail validation when an artifact is missing or malformed.",
    ),
    RoleContract(
        name="Verification Gate",
        group="Assurance",
        mission="Independently verify artifacts, hashes, and release prerequisites.",
        inputs=("output artifacts", "review.json", "delivery-manifest.json"),
        outputs=("manifest checks", "awaiting_approval state", "delivery hashes"),
        tools=("workflow.py", "checks.py", "state.py"),
        skills=("artifact_verification", "hash_validation", "acceptance_testing"),
        knowledge_sources=("acceptance criteria", "critic verdict", "artifact hashes"),
        permissions=("block_delivery", "await_human_approval"),
        decision_scope="Technical acceptance only; cannot create human approval.",
        failure_policy="Block delivery and preserve diagnostic evidence.",
    ),
)


STAGE_CONTRACTS: tuple[StageContract, ...] = (
    StageContract(
        stage="validate_request",
        producer="Orchestrator",
        consumer="Evidence Agent",
        acceptance_gate="company, ticker, task contract, and input paths are present",
        required_artifacts=("audit/request.json", "audit/team-contract.json"),
        failure_policy="block before any evidence is parsed",
    ),
    StageContract(
        stage="collect_evidence",
        producer="Evidence Agent",
        consumer="Verification Gate",
        acceptance_gate="schema, numeric fields, periods, and source IDs pass",
        required_artifacts=("audit/evidence.json", "audit/check-results.json"),
        failure_policy="reject the dataset without drafting prose",
    ),
    StageContract(
        stage="compute_metrics",
        producer="Analysis Agent",
        consumer="Report Agent and Critic Agent",
        acceptance_gate="metrics reconcile to evidence and accounting identities",
        required_artifacts=("audit/metrics.json",),
        failure_policy="block and retain failed checks",
    ),
    StageContract(
        stage="draft_report",
        producer="Report Agent",
        consumer="Critic Agent",
        acceptance_gate="bounded draft with required figures, citations, and limits",
        required_artifacts=("audit/draft.json",),
        failure_policy="redraft with findings or block after budget exhaustion",
    ),
    StageContract(
        stage="critic_review",
        producer="Critic Agent",
        consumer="Orchestrator",
        acceptance_gate="independent critic returns pass with zero critical findings",
        required_artifacts=("audit/review.json",),
        failure_policy="repair up to two rounds, then block",
    ),
    StageContract(
        stage="render_delivery",
        producer="Renderer Agent",
        consumer="Verification Gate",
        acceptance_gate="HTML, PDF, and chart are generated deterministically",
        required_artifacts=("brief.html", "brief.pdf", "metrics-chart.png"),
        failure_policy="rendering error blocks delivery",
    ),
    StageContract(
        stage="verify_delivery",
        producer="Verification Gate",
        consumer="Human Owner",
        acceptance_gate="artifact checks, critic verdict, and manifest hashes pass",
        required_artifacts=("delivery-manifest.json", "audit/review.json"),
        failure_policy="set awaiting_approval or block without public release",
    ),
    StageContract(
        stage="human_approval",
        producer="Human Owner",
        consumer="Orchestrator",
        acceptance_gate="explicit approval or documented change request",
        required_artifacts=("audit/approval.json",),
        failure_policy="remain unapproved and require revision when rejected",
    ),
    StageContract(
        stage="finalize_delivery",
        producer="Orchestrator",
        consumer="Customer",
        acceptance_gate="approved artifacts, hashes, and release manifest are complete",
        required_artifacts=("delivery-manifest.json", "audit/approval.json"),
        failure_policy="keep release locked",
    ),
)


def _role_by_name(name: str) -> RoleContract:
    return next(role for role in ROLE_CONTRACTS if role.name == name)


def _contract_for_stage(stage: str) -> StageContract:
    return next(contract for contract in STAGE_CONTRACTS if contract.stage == stage)


def team_contract_payload() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "roles": [asdict(role) for role in ROLE_CONTRACTS],
        "stages": [
            {
                **asdict(contract),
                "permissions": list(
                    _role_by_name(contract.producer).permissions
                ),
                "decision_scope": _role_by_name(contract.producer).decision_scope,
            }
            for contract in STAGE_CONTRACTS
        ],
    }


def handoff_payload(state: dict[str, Any]) -> dict[str, Any]:
    completed = state.get("completed", {})
    entries: list[dict[str, Any]] = []
    for index, stage in enumerate(STAGES, start=1):
        record = completed.get(stage)
        if not record:
            continue
        contract = _contract_for_stage(stage)
        entries.append(
            {
                "sequence": index,
                "stage": stage,
                "producer": record.get("actor", contract.producer),
                "consumer": contract.consumer,
                "acceptance_gate": contract.acceptance_gate,
                "failure_policy": contract.failure_policy,
                "artifact_hashes": record.get("artifacts", {}),
                "completed_at": record.get("completed_at"),
                "status": "accepted",
            }
        )
    next_stage = next(
        (
            contract.stage
            for contract in STAGE_CONTRACTS
            if contract.stage not in completed
        ),
        None,
    )
    return {
        "schema_version": 1,
        "run_id": state.get("run_id"),
        "status": state.get("status"),
        "current_step": state.get("current_step"),
        "next_stage": next_stage,
        "handoffs": entries,
    }
