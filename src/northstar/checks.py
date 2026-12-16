from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from .models import (
    NUMERIC_COLUMNS,
    REQUIRED_COLUMNS,
    CheckResult,
    ValidationBlocked,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _number(value: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("non-finite number")
    return parsed


def validate_evidence(
    rows: list[dict[str, Any]], metadata: dict[str, Any]
) -> list[CheckResult]:
    checks: list[CheckResult] = []

    checks.append(
        CheckResult(
            name="metadata_required",
            ok=bool(metadata.get("as_of"))
            and bool(metadata.get("units"))
            and bool(metadata.get("dataset_status")),
            severity="critical",
            message="Metadata includes as-of date, units, and dataset status.",
            evidence={
                "as_of": metadata.get("as_of"),
                "units": metadata.get("units"),
                "dataset_status": metadata.get("dataset_status"),
            },
        )
    )
    checks.append(
        CheckResult(
            name="rows_present",
            ok=len(rows) >= 2,
            severity="critical",
            message="At least two periods are required for growth analysis.",
            evidence={"row_count": len(rows)},
        )
    )

    periods = [str(row.get("period", "")) for row in rows]
    checks.append(
        CheckResult(
            name="periods_unique",
            ok=len(periods) == len(set(periods)),
            severity="critical",
            message="Periods must be unique.",
            evidence={"periods": periods},
        )
    )
    checks.append(
        CheckResult(
            name="periods_chronological",
            ok=periods == sorted(periods),
            severity="critical",
            message="Rows must be supplied in chronological order.",
            evidence={"periods": periods},
        )
    )
    checks.append(
        CheckResult(
            name="source_ids_present",
            ok=all(str(row.get("source_id", "")).strip() for row in rows),
            severity="critical",
            message="Every row requires a non-empty source identifier.",
            evidence={"source_ids": [row.get("source_id") for row in rows]},
        )
    )

    for row in rows:
        period = str(row.get("period", "<unknown>"))
        revenue = float(row["revenue"])
        gross_profit = float(row["gross_profit"])
        operating_income = float(row["operating_income"])
        shares = float(row["diluted_shares"])
        checks.extend(
            [
                CheckResult(
                    name=f"revenue_positive_{period}",
                    ok=revenue > 0,
                    severity="critical",
                    message="Revenue must be positive.",
                    evidence={"period": period, "revenue": revenue},
                ),
                CheckResult(
                    name=f"gross_profit_within_revenue_{period}",
                    ok=gross_profit <= revenue,
                    severity="critical",
                    message="Gross profit cannot exceed revenue.",
                    evidence={
                        "period": period,
                        "gross_profit": gross_profit,
                        "revenue": revenue,
                    },
                ),
                CheckResult(
                    name=f"operating_income_within_gross_profit_{period}",
                    ok=operating_income <= gross_profit,
                    severity="critical",
                    message="Operating income cannot exceed gross profit.",
                    evidence={
                        "period": period,
                        "operating_income": operating_income,
                        "gross_profit": gross_profit,
                    },
                ),
                CheckResult(
                    name=f"diluted_shares_positive_{period}",
                    ok=shares > 0,
                    severity="critical",
                    message="Diluted shares must be positive.",
                    evidence={"period": period, "diluted_shares": shares},
                ),
            ]
        )

    return checks


def load_evidence(
    input_path: Path, metadata_path: Path, company: str, ticker: str
) -> dict[str, Any]:
    if not input_path.is_file():
        raise ValidationBlocked(f"Input CSV not found: {input_path}")
    if not metadata_path.is_file():
        raise ValidationBlocked(f"Metadata file not found: {metadata_path}")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    errors: list[str] = []
    rows: list[dict[str, Any]] = []
    extraction_log: dict[str, Any] = {}
    input_format = input_path.suffix.lower().lstrip(".")

    if input_format == "pdf":
        from .pdf_extraction import extract_pdf_rows

        extracted = extract_pdf_rows(input_path)
        raw_rows = extracted["rows"]
        extraction_log = {
            "method": "pdfplumber_table_extraction",
            "pages_inspected": extracted["pages_inspected"],
            "tables": extracted["extraction_log"],
        }
    elif input_format == "csv":
        with input_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            headers = tuple(reader.fieldnames or ())
            missing = [name for name in REQUIRED_COLUMNS if name not in headers]
            if missing:
                raise ValidationBlocked(
                    f"Missing required columns: {', '.join(missing)}"
                )
            raw_rows = list(reader)
        extraction_log = {"method": "csv_dict_reader", "tables": []}
    else:
        raise ValidationBlocked(
            f"Unsupported input format '{input_format}'. Use CSV or PDF."
        )

    for line_number, raw in enumerate(raw_rows, start=2):
        row: dict[str, Any] = {"period": str(raw["period"]).strip()}
        row["source_id"] = str(raw.get("source_id", "")).strip()
        for column in NUMERIC_COLUMNS:
            try:
                row[column] = _number(str(raw[column]))
            except (TypeError, ValueError):
                errors.append(f"Line {line_number}: {column} is not numeric")
                row[column] = 0.0
        rows.append(row)

    if errors:
        raise ValidationBlocked("; ".join(errors))

    checks = validate_evidence(rows, metadata)
    failed = [check for check in checks if not check.ok]
    if failed:
        messages = "; ".join(check.message for check in failed)
        raise ValidationBlocked(f"Evidence validation failed: {messages}")

    return {
        "company": company,
        "ticker": ticker,
        "metadata": metadata,
        "rows": rows,
        "input_format": input_format,
        "extraction": extraction_log,
        "checks": [check.as_dict() for check in checks],
        "input_sha256": sha256_file(input_path),
        "metadata_sha256": sha256_file(metadata_path),
        "limitations": [
            "The bundled dataset is synthetic and must not be treated as a real issuer.",
            "The prototype does not include market prices, peer benchmarks, or forecasts.",
        ],
    }


def calculate_metrics(evidence: dict[str, Any]) -> dict[str, Any]:
    rows = evidence["rows"]
    first = rows[0]
    latest = rows[-1]
    previous = rows[-2]

    periods = [row["period"] for row in rows]
    revenue = [float(row["revenue"]) for row in rows]
    gross_margin = [
        float(row["gross_profit"]) / float(row["revenue"]) for row in rows
    ]
    operating_margin = [
        float(row["operating_income"]) / float(row["revenue"]) for row in rows
    ]
    net_margin = [
        float(row["net_income"]) / float(row["revenue"]) for row in rows
    ]
    fcf = [
        float(row["operating_cash_flow"]) - float(row["capex"]) for row in rows
    ]
    net_debt = [float(row["total_debt"]) - float(row["cash"]) for row in rows]
    eps = [
        float(row["net_income"]) / float(row["diluted_shares"]) for row in rows
    ]

    latest_growth = revenue[-1] / revenue[-2] - 1
    years = len(rows) - 1
    revenue_cagr = (revenue[-1] / revenue[0]) ** (1 / years) - 1
    latest_fcf = fcf[-1]
    latest_net_debt = net_debt[-1]
    net_debt_to_fcf = latest_net_debt / latest_fcf if latest_fcf else None
    latest_net_income = float(latest["net_income"])
    free_cash_flow_conversion = (
        latest_fcf / latest_net_income if latest_net_income > 0 else None
    )
    operating_cash_conversion = (
        float(latest["operating_cash_flow"]) / latest_net_income
        if latest_net_income > 0
        else None
    )
    diluted_eps_growth = (
        eps[-1] / eps[-2] - 1 if eps[-2] not in {0, None} else None
    )

    trajectory_checks = {
        "revenue_growth_positive": latest_growth > 0,
        "operating_margin_expanded": operating_margin[-1] > operating_margin[0],
        "free_cash_flow_positive": latest_fcf > 0,
        "net_debt_reduced": latest_net_debt < net_debt[0],
    }
    passed = sum(trajectory_checks.values())
    if passed == len(trajectory_checks):
        posture = "Constructive operating trajectory"
        posture_code = "constructive"
    elif passed >= 2:
        posture = "Mixed operating trajectory"
        posture_code = "mixed"
    else:
        posture = "Cautious operating trajectory"
        posture_code = "cautious"

    return {
        "company": evidence["company"],
        "ticker": evidence["ticker"],
        "as_of": evidence["metadata"]["as_of"],
        "currency": evidence["metadata"]["currency"],
        "units": evidence["metadata"]["units"],
        "dataset_status": evidence["metadata"]["dataset_status"],
        "periods": periods,
        "series": {
            "revenue": revenue,
            "revenue_growth": [
                None if index == 0 else revenue[index] / revenue[index - 1] - 1
                for index in range(len(revenue))
            ],
            "gross_margin": gross_margin,
            "operating_margin": operating_margin,
            "net_margin": net_margin,
            "free_cash_flow": fcf,
            "net_debt": net_debt,
            "diluted_eps": eps,
        },
        "latest": {
            "period": latest["period"],
            "source_id": latest["source_id"],
            "revenue": revenue[-1],
            "revenue_growth": latest_growth,
            "revenue_cagr": revenue_cagr,
            "gross_margin": gross_margin[-1],
            "operating_margin": operating_margin[-1],
            "net_margin": net_margin[-1],
            "free_cash_flow": latest_fcf,
            "free_cash_flow_margin": latest_fcf / revenue[-1],
            "net_debt": latest_net_debt,
            "net_debt_to_fcf": net_debt_to_fcf,
            "free_cash_flow_conversion": free_cash_flow_conversion,
            "operating_cash_conversion": operating_cash_conversion,
            "diluted_eps": eps[-1],
            "diluted_eps_growth": diluted_eps_growth,
            "net_cash_position": latest_net_debt < 0,
        },
        "change": {
            "gross_margin_vs_first": gross_margin[-1] - gross_margin[0],
            "operating_margin_vs_first": operating_margin[-1] - operating_margin[0],
            "net_debt_vs_first": net_debt[-1] - net_debt[0],
            "diluted_eps_vs_previous": eps[-1] - eps[-2],
        },
        "trajectory_checks": trajectory_checks,
        "research_posture": posture,
        "posture_code": posture_code,
        "formula_notes": {
            "revenue_growth": "latest revenue / prior-period revenue - 1",
            "revenue_cagr": "(latest revenue / first revenue)^(1/years) - 1",
            "free_cash_flow": "operating cash flow - capital expenditure",
            "net_debt": "total debt - cash",
            "diluted_eps": "net income / diluted shares",
        },
        "latest_source_id": latest["source_id"],
        "source_id_by_period": {
            row["period"]: row["source_id"] for row in evidence["rows"]
        },
    }
