from __future__ import annotations

import importlib.util
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class OCRUnavailable(RuntimeError):
    """The optional OCR runtime is not installed or disabled."""


@dataclass(frozen=True)
class OCRLine:
    text: str
    confidence: float
    bbox: tuple[float, float, float, float]


@dataclass(frozen=True)
class OCRPage:
    page_number: int
    engine: str
    width: float
    height: float
    lines: tuple[OCRLine, ...]


@dataclass(frozen=True)
class _Token:
    text: str
    confidence: float
    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def center_y(self) -> float:
        return (self.y0 + self.y1) / 2

    @property
    def height(self) -> float:
        return max(1.0, self.y1 - self.y0)


_RAPID_ENGINE: Any | None = None


def ocr_runtime_status() -> dict[str, Any]:
    return {
        "rapidocr": importlib.util.find_spec("rapidocr_onnxruntime") is not None,
        "pymupdf": importlib.util.find_spec("pymupdf") is not None,
        "paddleocr_detected": importlib.util.find_spec("paddleocr") is not None,
        "built_in_backends": ["rapidocr"],
        "preferred_backend": os.getenv(
            "NORTHSTAR_OCR_BACKEND",
            "rapidocr",
        ),
    }


def _rapid_engine() -> Any:
    global _RAPID_ENGINE
    if _RAPID_ENGINE is not None:
        return _RAPID_ENGINE
    selected = os.getenv("NORTHSTAR_OCR_BACKEND", "rapidocr").lower()
    if selected == "disabled":
        raise OCRUnavailable("OCR is disabled by NORTHSTAR_OCR_BACKEND=disabled.")
    if selected not in {"rapidocr", "auto"}:
        raise OCRUnavailable(
            f"OCR backend '{selected}' is not built in. The supported local "
            "backend is 'rapidocr'; PaddleOCR PP-StructureV3 can be connected "
            "through the normalized OCRPage/OCRLine adapter boundary."
        )
    try:
        import pymupdf  # noqa: F401
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as error:
        raise OCRUnavailable(
            "Install optional OCR dependencies with "
            "`pip install -r requirements-ocr.txt`."
        ) from error
    _RAPID_ENGINE = RapidOCR()
    return _RAPID_ENGINE


def _polygon_bounds(box: Any) -> tuple[float, float, float, float]:
    points = [(float(point[0]), float(point[1])) for point in box]
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def _group_tokens(tokens: list[_Token]) -> tuple[OCRLine, ...]:
    if not tokens:
        return ()
    ordered = sorted(tokens, key=lambda token: (token.center_y, token.x0))
    rows: list[list[_Token]] = []
    for token in ordered:
        best_row: list[_Token] | None = None
        best_distance = float("inf")
        for row in rows:
            row_center = sum(item.center_y for item in row) / len(row)
            row_height = sum(item.height for item in row) / len(row)
            tolerance = max(7.0, 0.65 * min(token.height, row_height))
            distance = abs(token.center_y - row_center)
            if distance <= tolerance and distance < best_distance:
                best_row = row
                best_distance = distance
        if best_row is None:
            rows.append([token])
        else:
            best_row.append(token)

    lines: list[OCRLine] = []
    for row in sorted(rows, key=lambda items: sum(i.center_y for i in items) / len(items)):
        row.sort(key=lambda token: token.x0)
        text = " ".join(token.text.strip() for token in row if token.text.strip())
        if not text:
            continue
        confidence = sum(token.confidence for token in row) / len(row)
        bbox = (
            min(token.x0 for token in row),
            min(token.y0 for token in row),
            max(token.x1 for token in row),
            max(token.y1 for token in row),
        )
        lines.append(OCRLine(text=text, confidence=confidence, bbox=bbox))
    return tuple(lines)


def extract_ocr_pages(pdf_path: Path, dpi: int = 200) -> tuple[OCRPage, ...]:
    """Render image-only PDF pages and reconstruct OCR text lines with provenance."""
    engine = _rapid_engine()
    import pymupdf as fitz

    pages: list[OCRPage] = []
    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document, start=1):
            matrix = fitz.Matrix(dpi / 72.0, dpi / 72.0)
            pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)
            png_bytes = pixmap.tobytes("png")
            raw_result, _ = engine(png_bytes)
            tokens: list[_Token] = []
            for item in raw_result or []:
                if not isinstance(item, (list, tuple)) or len(item) < 3:
                    continue
                box, raw_text, raw_confidence = item[:3]
                text = str(raw_text or "").strip()
                if not text:
                    continue
                try:
                    confidence = float(raw_confidence)
                    x0, y0, x1, y1 = _polygon_bounds(box)
                except (TypeError, ValueError, IndexError):
                    continue
                tokens.append(
                    _Token(
                        text=text,
                        confidence=confidence,
                        x0=x0,
                        y0=y0,
                        x1=x1,
                        y1=y1,
                    )
                )
            pages.append(
                OCRPage(
                    page_number=page_index,
                    engine="rapidocr_onnxruntime",
                    width=float(page.rect.width),
                    height=float(page.rect.height),
                    lines=_group_tokens(tokens),
                )
            )
    return tuple(pages)
