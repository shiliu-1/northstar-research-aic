from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import pdfplumber

from .models import NUMERIC_COLUMNS, ValidationBlocked


HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "period": ("period", "fiscal_year", "fiscal_period", "year", "fy"),
    "revenue": ("revenue", "total_revenue", "total_revenues", "net_sales", "sales"),
    "gross_profit": ("gross_profit", "gross_income"),
    "operating_income": (
        "operating_income",
        "income_from_operations",
        "operating_profit",
    ),
    "net_income": ("net_income", "net_earnings", "net_profit"),
    "operating_cash_flow": (
        "operating_cash_flow",
        "cash_from_operations",
        "net_cash_from_operating_activities",
    ),
    "capex": (
        "capex",
        "capital_expenditure",
        "capital_expenditures",
        "purchases_of_property",
    ),
    "total_debt": ("total_debt", "debt"),
    "cash": ("cash", "cash_and_equivalents", "cash_and_cash_equivalents"),
    "diluted_shares": (
        "diluted_shares",
        "diluted_weighted_average_shares",
        "weighted_average_diluted_shares",
    ),
    "source_id": ("source_id", "source", "citation", "reference"),
}


def _normalize_header(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")


def _normalize_number(value: str) -> str:
    cleaned = (
        value.strip()
        .replace(",", "")
        .replace("$", "")
        .replace("USD", "")
        .replace(" ", "")
    )
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    return cleaned


def _page_tables(page: Any) -> list[list[list[str | None]]]:
    strategies = [
        None,
        {
            "vertical_strategy": "text",
            "horizontal_strategy": "text",
            "intersection_tolerance": 8,
            "text_x_tolerance": 3,
            "text_y_tolerance": 3,
        },
        {
            "vertical_strategy": "lines",
            "horizontal_strategy": "text",
            "intersection_tolerance": 8,
        },
    ]
    for settings in strategies:
        tables = (
            page.extract_tables()
            if settings is None
            else page.extract_tables(settings)
        )
        usable = [table for table in tables if table and len(table) >= 2]
        if usable:
            return usable
    return []


def _match_header_text(line: str) -> list[tuple[int, str]]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", line.lower()).strip()
    alias_tuples: list[tuple[str, str]] = []
    for column, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            alias_tuples.append((alias.replace("_", " "), column))
    alias_tuples.sort(key=lambda item: len(item[0]), reverse=True)
    lookup = dict(alias_tuples)
    pattern = re.compile(
        "|".join(re.escape(alias) for alias, _ in alias_tuples)
    )
    matches = [
        (match.start(), lookup[match.group(0)])
        for match in pattern.finditer(cleaned)
    ]
    return sorted(matches)


def _text_table_fallback(
    page: Any, page_number: int
) -> list[dict[str, str]] | None:
    lines = [line.strip() for line in (page.extract_text() or "").splitlines() if line.strip()]
    return _rows_from_lines(lines, page_number, f"PDF-P{page_number}-TEXT")


def _rows_from_lines(
    lines: list[str],
    page_number: int,
    source_prefix: str,
) -> list[dict[str, str]] | None:
    for header_index, line in enumerate(lines[:-1]):
        matches = _match_header_text(line)
        columns = [column for _, column in matches]
        if (
            "period" not in columns
            or not all(column in columns for column in NUMERIC_COLUMNS)
            or len(set(columns)) != len(columns)
        ):
            continue
        rows: list[dict[str, str]] = []
        for row_number, data_line in enumerate(lines[header_index + 1 :], start=1):
            tokens = data_line.split()
            if len(tokens) != len(columns):
                break
            row = {
                column: (
                    _normalize_number(value)
                    if column in NUMERIC_COLUMNS
                    else value
                )
                for column, value in zip(columns, tokens)
            }
            row.setdefault(
                "source_id",
                f"{source_prefix}-R{row_number}",
            )
            rows.append(row)
        if rows:
            return rows
    return None


def extract_pdf_rows(pdf_path: Path) -> dict[str, Any]:
    """Extract a text-based financial table using canonical or aliased headers."""
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    extraction_log: list[dict[str, Any]] = []
    with pdfplumber.open(pdf_path) as document:
        pages_inspected = len(document.pages)
        for page_number, page in enumerate(document.pages, start=1):
            for table_index, table in enumerate(_page_tables(page), start=1):
                if not table or len(table) < 2:
                    continue
                header_index = -1
                indexes: dict[str, int] = {}
                for candidate_index, candidate in enumerate(table[:3]):
                    normalized = [_normalize_header(cell) for cell in candidate]
                    matched: dict[str, int] = {}
                    for column, aliases in HEADER_ALIASES.items():
                        for alias in aliases:
                            if alias in normalized:
                                matched[column] = normalized.index(alias)
                                break
                    if all(column in matched for column in NUMERIC_COLUMNS) and "period" in matched:
                        header_index = candidate_index
                        indexes = matched
                        break
                if header_index < 0:
                    continue
                rows: list[dict[str, Any]] = []
                for row_number, raw_row in enumerate(
                    table[header_index + 1 :], start=header_index + 2
                ):
                    if not any(cell for cell in raw_row):
                        continue
                    row: dict[str, Any] = {}
                    for column, index in indexes.items():
                        cell = raw_row[index] if index < len(raw_row) else ""
                        if column in NUMERIC_COLUMNS:
                            row[column] = _normalize_number(str(cell or ""))
                        else:
                            row[column] = str(cell or "").strip()
                    if not row.get("source_id"):
                        row["source_id"] = (
                            f"PDF-P{page_number}-T{table_index}-R{row_number}"
                        )
                    rows.append(row)
                extraction_log.append(
                    {
                        "page": page_number,
                        "table": table_index,
                        "rows": len(rows),
                        "source": pdf_path.name,
                        "mode": "canonical_or_alias_header_match",
                    }
                )
                return {
                    "rows": rows,
                    "extraction_log": extraction_log,
                    "pages_inspected": pages_inspected,
                }

        for page_number, page in enumerate(document.pages, start=1):
            fallback_rows = _text_table_fallback(page, page_number)
            if fallback_rows:
                extraction_log.append(
                    {
                        "page": page_number,
                        "table": 0,
                        "rows": len(fallback_rows),
                        "source": pdf_path.name,
                        "mode": "text_line_alias_fallback",
                    }
                )
                return {
                    "rows": fallback_rows,
                    "extraction_log": extraction_log,
                    "pages_inspected": pages_inspected,
                }

    ocr_error = ""
    try:
        from .ocr import OCRUnavailable, extract_ocr_pages

        for page in extract_ocr_pages(pdf_path):
            lines = [line.text for line in page.lines]
            ocr_rows = _rows_from_lines(
                lines,
                page.page_number,
                f"PDF-OCR-P{page.page_number}",
            )
            if not ocr_rows:
                continue
            confidence = (
                sum(line.confidence for line in page.lines) / len(page.lines)
                if page.lines
                else 0.0
            )
            minimum = float(os.getenv("NORTHSTAR_OCR_MIN_CONFIDENCE", "0.70"))
            if confidence < minimum:
                raise ValidationBlocked(
                    f"OCR table found on page {page.page_number}, but mean confidence "
                    f"{confidence:.2f} is below the review threshold {minimum:.2f}. "
                    "Provide a clearer scan or require Human Owner review."
                )
            extraction_log.append(
                {
                    "page": page.page_number,
                    "table": 0,
                    "rows": len(ocr_rows),
                    "source": pdf_path.name,
                    "mode": "ocr_line_reconstruction",
                    "engine": page.engine,
                    "mean_confidence": round(confidence, 4),
                    "provenance": "page, OCR row, confidence, and bounding boxes",
                }
            )
            return {
                "rows": ocr_rows,
                "extraction_log": extraction_log,
                "pages_inspected": pages_inspected,
                "ocr_evidence": {
                    "engine": page.engine,
                    "page": page.page_number,
                    "mean_confidence": round(confidence, 4),
                    "lines": [
                        {
                            "text": line.text,
                            "confidence": round(line.confidence, 4),
                            "bbox": list(line.bbox),
                        }
                        for line in page.lines
                    ],
                },
            }
    except OCRUnavailable as error:
        ocr_error = f" OCR adapter unavailable: {error}"

    raise ValidationBlocked(
        "No financial table with recognized period and metric headers was found "
        "after text and OCR extraction." + ocr_error
    )
