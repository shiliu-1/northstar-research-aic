from __future__ import annotations

import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import ValidationBlocked
from .state import utc_now


def _slug(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-")
    return cleaned or "change"


def _proposal_root(project_root: Path, proposal_id: str) -> Path:
    root = (project_root / "output" / "evolution" / proposal_id).resolve()
    expected = (project_root / "output" / "evolution").resolve()
    if expected not in root.parents:
        raise ValidationBlocked("Unsafe evolution proposal path.")
    return root


def load_proposal(project_root: Path, proposal_id: str) -> dict[str, Any]:
    path = _proposal_root(project_root, proposal_id) / "proposal.json"
    if not path.is_file():
        raise FileNotFoundError(f"Evolution proposal not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def propose(
    project_root: Path,
    run_id: str,
    feedback: str,
) -> dict[str, Any]:
    feedback = feedback.strip()
    if len(feedback) < 10:
        raise ValidationBlocked(
            "Evolution feedback must describe a concrete observable issue."
        )
    run_root = project_root / "output" / "runs" / run_id
    state_path = project_root / ".state" / "runs" / run_id / "state.json"
    if not state_path.is_file():
        raise FileNotFoundError(f"Run state not found: {state_path}")
    state = json.loads(state_path.read_text(encoding="utf-8"))
    review_path = run_root / "audit" / "review.json"
    approval_path = run_root / "audit" / "approval.json"
    review = (
        json.loads(review_path.read_text(encoding="utf-8"))
        if review_path.is_file()
        else {}
    )
    approval = (
        json.loads(approval_path.read_text(encoding="utf-8"))
        if approval_path.is_file()
        else {}
    )

    proposal_id = (
        datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:6]
    )
    root = _proposal_root(project_root, proposal_id)
    root.mkdir(parents=True, exist_ok=False)
    lowered = feedback.lower()
    if any(
        word in lowered
        for word in ("界面", "页面", "json", "审批", "critic", "进度", "ui")
    ):
        target = "frontend/index.html + src/demo_server.py + tests/test_agents.py"
        change = (
            "Replace raw data readouts with a task-centered interface showing readable "
            "Agent progress, checked metrics, critic status, approval, and a numeric-"
            "equivalence regression test."
        )
    elif any(word in lowered for word in ("model", "provider", "agent", "llm")):
        target = "src/northstar/provider.py + delivery manifest"
        change = (
            "Expose provider/model/runtime status in the delivery manifest and keep a "
            "deterministic fallback warning whenever a live model call cannot run."
        )
    elif any(word in lowered for word in ("citation", "source", "evidence")):
        target = "prompts/report_agent.md + src/northstar/agents.py"
        change = (
            "Strengthen source-citation checks and add a regression case for unsupported "
            "quantitative claims."
        )
    else:
        target = "skills/earnings-brief/SKILL.md + tests"
        change = (
            "Add one concrete acceptance rule and a regression test for the reported "
            "behaviour while preserving current deterministic gates."
        )

    proposal = {
        "proposal_id": proposal_id,
        "created_at": utc_now(),
        "run_id": run_id,
        "feedback": feedback,
        "linked_evidence": {
            "run_status": state.get("status"),
            "review_verdict": review.get("verdict"),
            "review_findings": review.get("findings", []),
            "approved_by": approval.get("approved_by"),
        },
        "candidate_change": change,
        "affected_components": [part.strip() for part in target.split("+")],
        "evaluation": {
            "command": "python -m unittest discover -s tests -v",
            "status": "not_run",
            "returncode": None,
            "log": None,
        },
        "adoption": {
            "status": "not_adopted",
            "approved_by": None,
            "approved_at": None,
            "rollback": "Keep the current committed version and do not merge the proposal.",
        },
        "status": "candidate",
    }
    (root / "proposal.json").write_text(
        json.dumps(proposal, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return proposal


def evaluate(project_root: Path, proposal_id: str) -> dict[str, Any]:
    proposal = load_proposal(project_root, proposal_id)
    root = _proposal_root(project_root, proposal_id)
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    completed = subprocess.run(
        command,
        cwd=project_root,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )
    log_path = root / "evaluation.log"
    log_path.write_text(
        completed.stdout + "\n" + completed.stderr, encoding="utf-8"
    )
    proposal["evaluation"] = {
        "command": "python -m unittest discover -s tests -v",
        "status": "supported" if completed.returncode == 0 else "unsupported",
        "returncode": completed.returncode,
        "log": str(log_path.relative_to(project_root)),
        "evaluated_at": utc_now(),
    }
    proposal["status"] = (
        "evaluated_supported"
        if completed.returncode == 0
        else "evaluated_unsupported"
    )
    (root / "proposal.json").write_text(
        json.dumps(proposal, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return proposal


def adopt(
    project_root: Path,
    proposal_id: str,
    approved_by: str,
) -> dict[str, Any]:
    if not approved_by.strip():
        raise ValidationBlocked("Human approver is required for adoption.")
    proposal = load_proposal(project_root, proposal_id)
    if proposal["evaluation"].get("status") != "supported":
        raise ValidationBlocked(
            "Proposal cannot be adopted until its evaluation is supported."
        )
    proposal["adoption"] = {
        "status": "adopted",
        "approved_by": approved_by.strip(),
        "approved_at": utc_now(),
        "rollback": "Revert the candidate commit and keep the prior active version.",
    }
    proposal["status"] = "adopted"
    root = _proposal_root(project_root, proposal_id)
    (root / "proposal.json").write_text(
        json.dumps(proposal, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    registry_path = project_root / "docs" / "notes" / "evolution-adoptions.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry = []
    if registry_path.is_file():
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry.append(
        {
            "proposal_id": proposal_id,
            "run_id": proposal["run_id"],
            "candidate_change": proposal["candidate_change"],
            "evaluation": proposal["evaluation"],
            "adoption": proposal["adoption"],
        }
    )
    registry_path.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return proposal
