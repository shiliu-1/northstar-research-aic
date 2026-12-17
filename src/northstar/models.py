from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


REQUIRED_COLUMNS = (
    "period",
    "revenue",
    "gross_profit",
    "operating_income",
    "net_income",
    "operating_cash_flow",
    "capex",
    "total_debt",
    "cash",
    "diluted_shares",
    "source_id",
)

NUMERIC_COLUMNS = REQUIRED_COLUMNS[1:-1]

STAGES = (
    "validate_request",
    "collect_evidence",
    "compute_metrics",
    "draft_report",
    "critic_review",
    "render_delivery",
    "verify_delivery",
    "human_approval",
    "finalize_delivery",
)


@dataclass(frozen=True)
class WorkflowRequest:
    company: str
    ticker: str
    input_path: Path
    meta_path: Path
    run_id: str
    resume: bool = False
    provider_mode: str = "deterministic"
    repair_demo: bool = False
    task_definition: str = (
        "Assess the revenue-growth, profitability, cash-flow, leverage, and diluted-EPS "
        "trajectory using only the supplied financial evidence. Do not fetch market data."
    )
    replay_source_run: str = "data/recorded_model_transcript.json"

    def as_dict(self) -> dict[str, Any]:
        return {
            "company": self.company,
            "ticker": self.ticker,
            "input_path": str(self.input_path),
            "meta_path": str(self.meta_path),
            "run_id": self.run_id,
            "provider_mode": self.provider_mode,
            "repair_demo": self.repair_demo,
            "task_definition": self.task_definition,
            "replay_source_run": self.replay_source_run,
        }


@dataclass
class CheckResult:
    name: str
    ok: bool
    severity: str
    message: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "ok": self.ok,
            "severity": self.severity,
            "message": self.message,
            "evidence": self.evidence,
        }


class WorkflowError(RuntimeError):
    """Base workflow failure."""


class ValidationBlocked(WorkflowError):
    """Raised when a deterministic or critic gate blocks delivery."""


class SimulatedInterruption(WorkflowError):
    """Raised by the CLI's recovery demonstration switch."""
