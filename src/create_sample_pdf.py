from __future__ import annotations

import csv
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    csv_path = ROOT / "data" / "raw" / "sample_aurora.csv"
    output_path = ROOT / "data" / "raw" / "sample_aurora_source.pdf"
    with csv_path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))

    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Aurora Semiconductor Synthetic Source Table",
        author="Northstar Research",
    )
    story = [
        Paragraph("Aurora Semiconductor (AURA)", styles["Title"]),
        Paragraph("Synthetic annual financial source table", styles["Heading2"]),
        Paragraph(
            "Dataset status: synthetic_demo | Currency: USD | Units: millions except diluted shares",
            styles["BodyText"],
        ),
        Spacer(1, 8),
        Paragraph("NORTHSTAR SOURCE TABLE", styles["Heading2"]),
    ]
    table = Table(rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f1fb")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#102a43")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.4),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9fb3c8")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
            ]
        )
    )
    story.append(table)
    document.build(story)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
