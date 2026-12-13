from __future__ import annotations

import json
import hashlib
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
                f"On the synthetic demonstration dataset, {metrics['company']} "
                f"({metrics['ticker']}) generated {_money(latest['revenue'])} of revenue "
                f"in {latest['period']}, growing {_pct(latest['revenue_growth'])} "
                f"from the prior period [{latest['source_id']}]."
            ),
            (
                f"Gross margin was {_pct(latest['gross_margin'])}, operating margin was "
                f"{_pct(latest['operating_margin'])}, and net margin was "
                f"{_pct(latest['net_margin'])}. Operating margin changed by "
                f"{change['operating_margin_vs_first'] * 100:.1f} percentage points "
                f"versus the first period in the dataset."
            ),
            (
                f"Free cash flow was {_money(latest['free_cash_flow'])} and free-cash-flow margin "
                f"was {_pct(latest['free_cash_flow_margin'])}. Net debt ended at "
                f"{_money(latest['net_debt'])}, a change of {_money(change['net_debt_vs_first'])} "
                f"versus the first period."
            ),
            (
                f"The deterministic research posture is '{metrics['research_posture']}'. "
                "This summarizes the observed financial trajectory; it is not a valuation, "
                "price target, recommendation, or investment-advice conclusion."
            ),
        ]
        if repair_findings:
            fallback_paragraphs.append(
                "The draft was revised after critic review. Resolved findings are listed in "
                "the audit review record."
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
            "revenue": _money(latest["revenue"]),
            "revenue_growth": _pct(latest["revenue_growth"]),
            "operating_margin": _pct(latest["operating_margin"]),
            "free_cash_flow": _money(latest["free_cash_flow"]),
        }
        for key, expected in required_claims.items():
            if expected != "n/a" and expected not in text:
                findings.append(
                    self._finding(
                        "critical",
                        f"missing_metric_{key}",
                        f"Draft does not show the checked value {expected}.",
                        {"expected": expected},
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
                "key_figures": draft["key_figures"],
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
