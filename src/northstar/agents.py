from __future__ import annotations

import json
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .checks import calculate_metrics, load_evidence
from .provider import ModelProvider


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _money(value: float | None) -> str:
    return "n/a" if value is None else f"{value:,.1f}"


def _digest(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _parse_json_object(text: str) -> dict[str, Any] | None:
    candidate = text.strip()
    if candidate.startswith("```"):
        lines = candidate.splitlines()
        candidate = "\n".join(lines[1:-1]).strip()
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        parsed = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _number_present(text: str, target: float, percentage: bool = False) -> bool:
    tokens = re.findall(r"-?\d[\d,]*(?:\.\d+)?%?", text)
    candidates = []
    for token in tokens:
        is_percentage = token.endswith("%")
        if percentage != is_percentage:
            continue
        value = float(token.rstrip("%").replace(",", ""))
        if percentage:
            value /= 100
        candidates.append(value)
    tolerance = max(1e-9, abs(target) * 0.002)
    return any(abs(candidate - target) <= tolerance for candidate in candidates)


def _model_audit(
    role: str, payload: dict[str, Any], response: Any
) -> dict[str, Any]:
    return {
        "role": role,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": response.provider,
        "model": response.model,
        "status": response.status,
        "warning": response.warning,
        "request_id": response.request_id,
        "prompt_sha256": _digest(payload),
        "response_sha256": _digest(response.text),
        "metadata": response.metadata or {},
    }


def _model_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    return {
        "company": evidence["company"],
        "ticker": evidence["ticker"],
        "task_definition": evidence.get(
            "task_definition",
            "Assess only the supplied financial evidence.",
        ),
        "metadata": evidence["metadata"],
        "rows": evidence["rows"],
        "limitations": evidence["limitations"],
    }


class EvidenceAgent:
    name = "Evidence Agent"

    def collect(
        self,
        input_path: Path,
        metadata_path: Path,
        company: str,
        ticker: str,
    ) -> dict[str, Any]:
        return load_evidence(input_path, metadata_path, company, ticker)


class AnalysisAgent:
    name = "Analysis Agent"

    def analyze(self, evidence: dict[str, Any]) -> dict[str, Any]:
        return calculate_metrics(evidence)


class ReportAgent:
    name = "Report Agent"

    def __init__(self, provider: ModelProvider, prompt_path: Path) -> None:
        self.provider = provider
        self.system_prompt = prompt_path.read_text(encoding="utf-8")

    def draft(
        self,
        evidence: dict[str, Any],
        metrics: dict[str, Any],
        repair_findings: list[dict[str, Any]] | None = None,
        simulate_critic_failure: bool = False,
    ) -> dict[str, Any]:
        payload = {
            "evidence": _model_evidence(evidence),
            "metrics": metrics,
            "repair_findings": repair_findings or [],
            "simulate_critic_failure": simulate_critic_failure,
        }
        response = self.provider.complete("report", self.system_prompt, payload)

        latest = metrics["latest"]
        change = metrics["change"]
        fallback_paragraphs = [
            (
                f"Task and scope: this brief assesses the supplied financial trajectory for "
                f"{metrics['company']} ({metrics['ticker']}) without fetching market prices "
                f"or peer data. The dataset is a synthetic demonstration and covers "
                f"{metrics['periods'][0]} through {metrics['periods'][-1]} "
                f"[{latest['source_id']}]."
            ),
            (
                f"Revenue and scale: {latest['period']} revenue was {_money(latest['revenue'])} "
                f"in {metrics['currency']} millions, up {_pct(latest['revenue_growth'])} from "
                f"the prior period. The compound annual growth rate from the first period was "
                f"{_pct(latest['revenue_cagr'])} [{latest['source_id']}]."
            ),
            (
                f"Gross margin was {_pct(latest['gross_margin'])}, operating margin was "
                f"{_pct(latest['operating_margin'])}, and net margin was "
                f"{_pct(latest['net_margin'])}. Operating margin changed by "
                f"{change['operating_margin_vs_first'] * 100:.1f} percentage points "
                f"versus the first period; diluted EPS was {_money(latest['diluted_eps'])} "
                f"and changed {_pct(latest['diluted_eps_growth'])} year over year."
            ),
            (
                f"Free cash flow was {_money(latest['free_cash_flow'])} and free-cash-flow margin "
                f"was {_pct(latest['free_cash_flow_margin'])}. Net debt ended at "
                f"{_money(latest['net_debt'])}, equivalent to a "
                f"{'net cash' if latest['net_cash_position'] else 'net debt'} position, and "
                f"changed by {_money(change['net_debt_vs_first'])} versus the first period."
            ),
            (
                "Analyst follow-up: monitor revenue growth, margin durability, cash "
                "conversion, and balance-sheet flexibility. The supplied evidence contains "
                "no market valuation or peer benchmark, so those areas remain outside scope."
            ),
            (
                f"The deterministic research posture is '{metrics['research_posture']}'. "
                "This summarizes only the observed supplied trajectory. It is not a valuation, "
                "price target, recommendation, or investment-advice conclusion, and human "
                "approval is required before external use."
            ),
        ]
        if repair_findings:
            findings_summary = "; ".join(
                str(item.get("message", "")).strip()
                for item in repair_findings
                if str(item.get("message", "")).strip()
            )[:320]
            fallback_paragraphs.append(
                "The draft was revised after review. Changes addressed: "
                f"{findings_summary or 'resolved review findings'} "
                "The full revision trail is retained in the audit record."
            )
        if simulate_critic_failure and not repair_findings:
            fallback_paragraphs[0] = (
                f"{metrics['company']} ({metrics['ticker']}) generated "
                f"{_money(latest['revenue'])} of revenue in {latest['period']}, growing "
                f"{_pct(latest['revenue_growth'])} from the prior period."
            )

        paragraphs = fallback_paragraphs
        generation_mode = "deterministic_fallback"
        parsed_model = _parse_json_object(response.text)
        if response.status == "ok" and parsed_model:
            model_paragraphs = parsed_model.get("paragraphs")
            if (
                isinstance(model_paragraphs, list)
                and 3 <= len(model_paragraphs) <= 8
                and all(
                    isinstance(item, str) and len(item.strip()) >= 25
                    for item in model_paragraphs
                )
            ):
                paragraphs = [item.strip() for item in model_paragraphs]
                generation_mode = "model"

        return {
            "role": self.name,
            "provider": response.provider,
            "model": response.model,
            "provider_warning": response.warning,
            "model_audit": _model_audit("Report Agent", payload, response),
            "model_commentary": response.text,
            "generation_mode": generation_mode,
            "paragraphs": paragraphs,
            "key_figures": {
                "latest_revenue": latest["revenue"],
                "latest_revenue_growth": latest["revenue_growth"],
                "latest_operating_margin": latest["operating_margin"],
                "latest_free_cash_flow": latest["free_cash_flow"],
                "latest_net_debt": latest["net_debt"],
                "latest_source_id": latest["source_id"],
            },
        }


class CriticAgent:
    name = "Critic Agent"

    def __init__(self, provider: ModelProvider, prompt_path: Path) -> None:
        self.provider = provider
        self.system_prompt = prompt_path.read_text(encoding="utf-8")

    def review(
        self,
        draft: dict[str, Any],
        evidence: dict[str, Any],
        metrics: dict[str, Any],
    ) -> dict[str, Any]:
        findings: list[dict[str, Any]] = []
        text = "\n".join(draft["paragraphs"])
        latest = metrics["latest"]

        required_claims = {
            "revenue": (float(latest["revenue"]), False),
            "revenue_growth": (float(latest["revenue_growth"]), True),
            "operating_margin": (float(latest["operating_margin"]), True),
            "free_cash_flow": (float(latest["free_cash_flow"]), False),
        }
        for key, (expected, percentage) in required_claims.items():
            if not _number_present(text, expected, percentage=percentage):
                findings.append(
                    self._finding(
                        "critical",
                        f"missing_metric_{key}",
                        f"Draft does not show the checked numeric value for {key}.",
                        {
                            "expected": expected,
                            "expected_percent": percentage,
                        },
                    )
                )

        if latest["source_id"] not in text:
            findings.append(
                self._finding(
                    "critical",
                    "missing_latest_source",
                    "Draft does not cite the latest-period source ID.",
                    {"expected_source": latest["source_id"]},
                )
            )
        if "synthetic" not in text.lower():
            findings.append(
                self._finding(
                    "critical",
                    "missing_synthetic_label",
                    "Draft does not disclose that the demonstration dataset is synthetic.",
                    {},
                )
            )
        if "not a valuation" not in text.lower():
            findings.append(
                self._finding(
                    "critical",
                    "missing_scope_limit",
                    "Draft does not clearly limit the interpretation.",
                    {},
                )
            )

        critic_payload = {
            "draft": {
                "paragraphs": draft["paragraphs"],
                "key_figures": draft.get("key_figures", {}),
            },
            "evidence": _model_evidence(evidence),
            "metrics": metrics,
        }
        response = self.provider.complete(
            "critic",
            self.system_prompt,
            critic_payload,
        )
        model_findings: list[dict[str, Any]] = []
        parsed_model = _parse_json_object(response.text)
        if response.status == "ok" and parsed_model:
            raw_findings = parsed_model.get("findings")
            if isinstance(raw_findings, list):
                for finding in raw_findings:
                    if not isinstance(finding, dict):
                        continue
                    severity = str(finding.get("severity", "warning")).lower()
                    if severity not in {"critical", "warning"}:
                        severity = "warning"
                    message = str(finding.get("message", "")).strip()
                    if not message:
                        continue
                    model_findings.append(
                        {
                            "severity": severity,
                            "code": f"model_{finding.get('code', 'finding')}",
                            "message": message,
                            "evidence": finding.get("evidence", {}),
                        }
                    )
        findings.extend(model_findings)
        payload = {
            "role": self.name,
            "provider": response.provider,
            "model": response.model,
            "provider_warning": response.warning,
            "model_audit": _model_audit("Critic Agent", critic_payload, response),
            "model_commentary": response.text,
            "model_findings": model_findings,
            "findings": findings,
            "critical_count": sum(
                1 for finding in findings if finding["severity"] == "critical"
            ),
            "verdict": "pass" if not findings else "repair",
        }
        return payload

    @staticmethod
    def _finding(
        severity: str, code: str, message: str, evidence: dict[str, Any]
    ) -> dict[str, Any]:
        return {
            "severity": severity,
            "code": code,
            "message": message,
            "evidence": evidence,
        }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
