from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .checks import sha256_file
from .models import STAGES


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def request_hash(request: dict[str, Any]) -> str:
    payload = json.dumps(request, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class StateStore:
    def __init__(self, project_root: Path, run_id: str) -> None:
        self.project_root = project_root
        self.run_id = run_id
        self.state_dir = project_root / ".state" / "runs" / run_id
        self.state_path = self.state_dir / "state.json"
        self.log_path = project_root / ".logs" / f"{run_id}.jsonl"
        self.state: dict[str, Any] | None = None

    def create(self, request: dict[str, Any]) -> None:
        if self.state_path.exists():
            raise FileExistsError(
                f"Run state already exists: {self.state_path}. Use --resume."
            )
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.state = {
            "schema_version": 2,
            "run_id": self.run_id,
            "status": "running",
            "current_step": STAGES[0],
            "request": request,
            "request_hash": request_hash(request),
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "repair_rounds": 0,
            "repair_findings": [],
            "human_change_rounds": 0,
            "completed": {},
            "events": [],
        }
        self._event("state_created", actor="Orchestrator")
        self.save()

    def load(self) -> None:
        if not self.state_path.is_file():
            raise FileNotFoundError(f"Run state not found: {self.state_path}")
        self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        self._event("state_loaded", actor="Orchestrator")
        self.prepare_resume()

    def prepare_resume(self) -> None:
        assert self.state is not None
        invalidated = False
        for stage in STAGES:
            record = self.state["completed"].get(stage)
            if not record:
                continue
            if invalidated or not self._artifacts_valid(record.get("artifacts", {})):
                invalidated = True
                self.state["completed"].pop(stage, None)
                self._event(
                    "checkpoint_invalidated",
                    actor="Orchestrator",
                    details={"stage": stage},
                )
        if invalidated:
            self.state["status"] = "interrupted"
        self.save()

    def is_complete(self, stage: str) -> bool:
        assert self.state is not None
        record = self.state["completed"].get(stage)
        return bool(record and self._artifacts_valid(record.get("artifacts", {})))

    def checkpoint(
        self,
        stage: str,
        actor: str,
        artifacts: list[str],
        details: dict[str, Any] | None = None,
    ) -> None:
        assert self.state is not None
        artifact_hashes = {}
        for relative in artifacts:
            path = self.project_root / relative
            if not path.exists():
                raise FileNotFoundError(f"Expected artifact missing: {relative}")
            artifact_hashes[relative] = sha256_file(path)
        self.state["completed"][stage] = {
            "status": "complete",
            "actor": actor,
            "completed_at": utc_now(),
            "artifacts": artifact_hashes,
            "details": details or {},
        }
        current_index = STAGES.index(stage)
        self.state["current_step"] = (
            STAGES[current_index + 1]
            if current_index + 1 < len(STAGES)
            else "complete"
        )
        self.state["status"] = "running"
        self.state["updated_at"] = utc_now()
        self._event("checkpoint_saved", actor=actor, details={"stage": stage})
        self.save()

    def interrupt(self, stage: str, next_step: str) -> None:
        assert self.state is not None
        self.state["status"] = "interrupted"
        self.state["current_step"] = next_step
        self.state["updated_at"] = utc_now()
        self._event(
            "run_interrupted",
            actor="Orchestrator",
            details={"after_stage": stage, "next_step": next_step},
        )
        self.save()

    def mark_delivered(self) -> None:
        assert self.state is not None
        self.state["status"] = "delivered"
        self.state["current_step"] = "complete"
        self.state["updated_at"] = utc_now()
        self._event("run_delivered", actor="Orchestrator")
        self.save()

    def await_human_approval(self) -> None:
        assert self.state is not None
        self.state["status"] = "awaiting_approval"
        self.state["current_step"] = "human_approval"
        self.state["updated_at"] = utc_now()
        self._event(
            "awaiting_human_approval",
            actor="Orchestrator",
            details={"required_role": "Human Owner"},
        )
        self.save()

    def block(self, stage: str, message: str) -> None:
        assert self.state is not None
        self.state["status"] = "blocked"
        self.state["current_step"] = stage
        self.state["updated_at"] = utc_now()
        self._event(
            "run_blocked",
            actor="Orchestrator",
            details={"stage": stage, "message": message},
        )
        self.save()

    def set_repair(self, findings: list[dict[str, Any]]) -> None:
        assert self.state is not None
        self.state["repair_rounds"] += 1
        self.state["repair_findings"] = findings
        self.state["updated_at"] = utc_now()
        self._event(
            "repair_requested",
            actor="Critic Agent",
            details={"round": self.state["repair_rounds"], "findings": findings},
        )
        self.save()

    def request_changes(
        self,
        rejected_by: str,
        notes: str,
        findings: list[dict[str, Any]],
    ) -> None:
        assert self.state is not None
        if self.state.get("status") != "awaiting_approval":
            raise ValueError(
                "Changes can only be requested from awaiting_approval."
            )
        self.state["human_change_rounds"] = (
            self.state.get("human_change_rounds", 0) + 1
        )
        self.state["status"] = "changes_requested"
        self.state["current_step"] = "draft_report"
        self.state["repair_rounds"] = 0
        self.state["repair_findings"] = findings
        for stage in STAGES[STAGES.index("draft_report") :]:
            self.state["completed"].pop(stage, None)
        self.state["updated_at"] = utc_now()
        self._event(
            "changes_requested",
            actor="Human Owner",
            details={
                "rejected_by": rejected_by,
                "notes": notes,
                "round": self.state["human_change_rounds"],
            },
        )
        self.save()

    def clear_repair(self) -> None:
        assert self.state is not None
        self.state["repair_findings"] = []
        self.state["updated_at"] = utc_now()
        self.save()

    def invalidate_from(self, stage: str) -> None:
        assert self.state is not None
        start = STAGES.index(stage)
        for later in STAGES[start:]:
            self.state["completed"].pop(later, None)
        self.state["current_step"] = stage
        self.state["updated_at"] = utc_now()
        self.save()

    def save(self) -> None:
        assert self.state is not None
        self.state_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        for attempt in range(12):
            try:
                os.replace(temporary, self.state_path)
                return
            except PermissionError:
                if attempt == 11:
                    raise
                time.sleep(0.05 * (attempt + 1))

    def _artifacts_valid(self, artifacts: dict[str, str]) -> bool:
        return all(
            (self.project_root / relative).is_file()
            and sha256_file(self.project_root / relative) == expected
            for relative, expected in artifacts.items()
        )

    def _event(
        self,
        event_type: str,
        actor: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        assert self.state is not None
        event = {
            "timestamp": utc_now(),
            "event": event_type,
            "actor": actor,
            "details": details or {},
        }
        self.state["events"].append(event)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")
