from __future__ import annotations

from pathlib import Path
from typing import Any

import pdfplumber

from .models import NUMERIC_COLUMNS, REQUIRED_COLUMNS, ValidationBlocked


def _normalize_header(value: str | None) -> str:
    return (
        (value or "")
        .strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("\n", "_")
    )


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


def extract_pdf_rows(pdf_path: Path) -> dict[str, Any]:
    """Extract one labeled financial table from a PDF source."""
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)

    extraction_log: list[dict[str, Any]] = []
    with pdfplumber.open(pdf_path) as document:
        for page_number, page in enumerate(document.pages, start=1):
            text = page.extract_text() or ""
            if "NORTHSTAR SOURCE TABLE" not in text:
                continue
            for table_index, table in enumerate(page.extract_tables(), start=1):
                if not table or len(table) < 2:
                    continue
                header = [_normalize_header(cell) for cell in table[0]]
                if not all(column in header for column in REQUIRED_COLUMNS):
                    continue
                indexes = {column: header.index(column) for column in REQUIRED_COLUMNS}
                rows: list[dict[str, Any]] = []
                for row_number, raw_row in enumerate(table[1:], start=2):
                    if not any(cell for cell in raw_row):
                        continue
                    row: dict[str, Any] = {}
                    for column, index in indexes.items():
                        cell = raw_row[index] if index < len(raw_row) else ""
                        if column in NUMERIC_COLUMNS:
                            row[column] = _normalize_number(str(cell or ""))
                        else:
                            row[column] = str(cell or "").strip()
                    if not row["source_id"]:
                        row["source_id"] = (
                            f"PDF-P{page_number}-T{table_index}-R{row_number}"
                        )
                    rows.append(row)
                extraction_log.append(
                    {
                        "page": page_number,
                        "table": table_index,
                        "rows": len(rows),
                        "source": str(pdf_path),
                    }
                )
                return {
                    "rows": rows,
                    "extraction_log": extraction_log,
                    "pages_inspected": len(document.pages),
                }

    raise ValidationBlocked(
        "No financial table with the required NORTHSTAR SOURCE TABLE headers was found in the PDF."
    )
