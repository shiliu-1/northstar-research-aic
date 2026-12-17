from __future__ import annotations

import base64
import html
import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


PALETTE = {
    "navy": "#102a43",
    "blue": "#2f5d8a",
    "sky": "#75a4d3",
    "green": "#2f855a",
    "amber": "#b7791f",
    "red": "#c53030",
    "ink": "#334e68",
    "muted": "#627d98",
    "paper": "#f7fafc",
    "line": "#d9e2ec",
}


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        Path("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _money(value: float | None) -> str:
    return "n/a" if value is None else f"{value:,.1f}"


def _pdf_task_definition(value: str | None) -> str:
    text = (value or "").strip()
    if text and all(ord(char) < 128 for char in text):
        return text
    return (
        "Assess revenue growth, profitability, cash flow, leverage, and diluted-EPS "
        "trajectory using only supplied evidence; do not fetch market data, add peer "
        "comparisons, or provide investment advice."
    )


def create_metrics_chart(metrics: dict[str, Any], output_path: Path) -> None:
    width, height = 1600, 800
    image = Image.new("RGB", (width, height), "#ffffff")
    draw = ImageDraw.Draw(image)
    font = _font(28)
    small = _font(20)
    bold = _font(34, bold=True)
    title = _font(42, bold=True)

    draw.text((60, 38), f"{metrics['company']} | Financial trajectory", fill=PALETTE["navy"], font=title)
    draw.text(
        (60, 90),
        f"Fiscal-year figures, {metrics['currency']} millions except per-share data",
        fill=PALETTE["muted"],
        font=small,
    )

    panels = [(60, 155, 730, 620), (830, 155, 1500, 620)]
    for x1, y1, x2, y2 in panels:
        draw.rounded_rectangle(
            (x1, y1, x2, y2), radius=18, fill="#ffffff", outline=PALETTE["line"], width=2
        )

    periods = metrics["periods"]
    revenue = metrics["series"]["revenue"]
    gross = metrics["series"]["gross_margin"]
    operating = metrics["series"]["operating_margin"]
    net = metrics["series"]["net_margin"]

    chart = image.crop((60, 155, 730, 620))
    chart_draw = ImageDraw.Draw(chart)
    chart_draw.text((24, 20), "Revenue", fill=PALETTE["navy"], font=bold)
    base_y = 390
    max_revenue = max(revenue)
    usable_h = 260
    slot = 145
    for index, (period, value) in enumerate(zip(periods, revenue)):
        x = 70 + index * slot
        bar_h = usable_h * value / max_revenue
        chart_draw.rounded_rectangle(
            (x, base_y - bar_h, x + 86, base_y),
            radius=8,
            fill=PALETTE["blue"],
        )
        chart_draw.text((x - 4, base_y + 16), period, fill=PALETTE["ink"], font=small)
        chart_draw.text(
            (x - 4, base_y - bar_h - 32),
            f"{value:,.0f}",
            fill=PALETTE["ink"],
            font=small,
        )
    image.paste(chart, (60, 155))

    margin_chart = image.crop((830, 155, 1500, 620))
    margin_draw = ImageDraw.Draw(margin_chart)
    margin_draw.text((24, 20), "Margin profile", fill=PALETTE["navy"], font=bold)
    chart_x0, chart_x1 = 90, 620
    chart_y0, chart_y1 = 90, 390
    min_value = min(0.0, min(gross + operating + net)) - 0.03
    max_value = max(0.01 + max(gross + operating + net), 0.1)

    def y_for(value: float) -> float:
        return chart_y1 - (value - min_value) / (max_value - min_value) * (chart_y1 - chart_y0)

    for tick in range(0, 6):
        value = min_value + (max_value - min_value) * tick / 5
        y = y_for(value)
        margin_draw.line((chart_x0, y, chart_x1, y), fill=PALETTE["line"], width=1)
        margin_draw.text((34, y - 10), f"{value:.0%}", fill=PALETTE["muted"], font=small)

    series_specs = [
        ("Gross", gross, PALETTE["blue"]),
        ("Operating", operating, PALETTE["green"]),
        ("Net", net, PALETTE["amber"]),
    ]
    point_step = (chart_x1 - chart_x0) / (len(periods) - 1)
    for label, series, color in series_specs:
        points = [
            (chart_x0 + index * point_step, y_for(value))
            for index, value in enumerate(series)
        ]
        margin_draw.line(points, fill=color, width=5)
        for x, y in points:
            margin_draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill=color)
        margin_draw.text(
            (chart_x1 - 130, chart_y0 + 10 + series_specs.index((label, series, color)) * 28),
            label,
            fill=color,
            font=small,
        )
    for index, period in enumerate(periods):
        x = chart_x0 + index * point_step
        margin_draw.text((x - 25, chart_y1 + 15), period, fill=PALETTE["ink"], font=small)
    image.paste(margin_chart, (830, 155))

    draw.line((60, 675, 1540, 675), fill=PALETTE["line"], width=2)
    draw.text(
        (60, 700),
        "Source: synthetic demonstration financials; calculations are reproducible from the supplied CSV.",
        fill=PALETTE["muted"],
        font=small,
    )
    draw.text(
        (60, 738),
        f"As of {metrics['as_of']} | Dataset status: {metrics['dataset_status']}",
        fill=PALETTE["muted"],
        font=small,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, format="PNG", dpi=(200, 200))


def _data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def render_html(
    metrics: dict[str, Any],
    draft: dict[str, Any],
    review: dict[str, Any],
    evidence: dict[str, Any],
    chart_path: Path,
    output_path: Path,
    approval: dict[str, Any] | None = None,
) -> None:
    latest = metrics["latest"]
    change = metrics["change"]
    rows_html = "".join(
        (
            "<tr>"
            f"<td>{html.escape(row['period'])}</td>"
            f"<td>{_money(row['revenue'])}</td>"
            f"<td>{_pct(metrics['series']['revenue_growth'][index])}</td>"
            f"<td>{_pct(metrics['series']['gross_margin'][index])}</td>"
            f"<td>{_pct(metrics['series']['operating_margin'][index])}</td>"
            f"<td>{_pct(metrics['series']['net_margin'][index])}</td>"
            f"<td>{_money(metrics['series']['free_cash_flow'][index])}</td>"
            f"<td>{_money(metrics['series']['net_debt'][index])}</td>"
            f"<td>{_money(metrics['series']['diluted_eps'][index])}</td>"
            f"<td><code>{html.escape(row['source_id'])}</code></td>"
            "</tr>"
        )
        for index, row in enumerate(evidence["rows"])
    )
    paragraphs = "".join(
        f"<p>{html.escape(paragraph)}</p>" for paragraph in draft["paragraphs"]
    )
    findings_html = (
        "<p class='ok'>Independent critic found no critical issues.</p>"
        if not review["findings"]
        else "<ul>"
        + "".join(
            f"<li><strong>{html.escape(finding['severity'])}:</strong> "
            f"{html.escape(finding['message'])}</li>"
            for finding in review["findings"]
        )
        + "</ul>"
    )
    limitations = "".join(
        f"<li>{html.escape(item)}</li>" for item in evidence["limitations"]
    )
    chart_data = _data_uri(chart_path)
    approval = approval or {}
    released = bool(approval.get("decision") == "approved_for_delivery")
    release_label = (
        f"Released with Human Owner approval by {approval.get('approved_by')}"
        if released
        else "Awaiting Human Owner approval — locked preview"
    )
    release_class = "released" if released else "locked"
    task_definition = evidence.get(
        "task_definition",
        "Assess only the supplied financial evidence without fetching market data.",
    )
    runtime_rows = "".join(
        (
            "<tr>"
            f"<td>{html.escape(str(item.get('role', 'Agent')))}</td>"
            f"<td>{html.escape(str(item.get('provider', 'unknown')))}</td>"
            f"<td>{html.escape(str(item.get('model') or 'template'))}</td>"
            f"<td>{html.escape(str(item.get('status', 'unknown')))}</td>"
            f"<td>{html.escape(str(item.get('prompt_sha256', ''))[:16])}</td>"
            "</tr>"
        )
        for item in (draft.get("model_audit"), review.get("model_audit"))
        if item
    )

    document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(metrics['company'])} Evidence Brief</title>
<style>
  :root {{
    --navy:{PALETTE['navy']}; --blue:{PALETTE['blue']}; --green:{PALETTE['green']};
    --amber:{PALETTE['amber']}; --ink:{PALETTE['ink']}; --muted:{PALETTE['muted']};
    --paper:{PALETTE['paper']}; --line:{PALETTE['line']};
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:#eef3f8; color:var(--ink); font:16px/1.6 Arial,sans-serif; }}
  main {{ max-width:1180px; margin:32px auto; background:white; border-radius:20px; overflow:hidden;
          box-shadow:0 18px 55px rgba(16,42,67,.12); }}
  header {{ background:linear-gradient(135deg,var(--navy),var(--blue)); color:white; padding:46px 56px; }}
  header .eyebrow {{ color:#cfe4f7; text-transform:uppercase; letter-spacing:.12em; font-size:13px; }}
  h1 {{ font-size:42px; margin:8px 0 10px; line-height:1.1; }}
  header p {{ margin:0; color:#e6f0fa; }}
  .release {{ display:inline-block; margin-top:18px; padding:8px 12px; border-radius:999px;
              font-size:13px; font-weight:700; }}
  .released {{ background:#d8f3e4; color:#1c4532; }}
  .locked {{ background:#fff0c2; color:#7b341e; }}
  section {{ padding:34px 56px; border-bottom:1px solid var(--line); }}
  h2 {{ color:var(--navy); font-size:24px; margin:0 0 18px; }}
  .cards {{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; }}
  .card {{ background:var(--paper); border:1px solid var(--line); border-radius:14px; padding:18px; }}
  .card span {{ display:block; color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.06em; }}
  .card strong {{ display:block; color:var(--navy); font-size:26px; margin-top:8px; }}
  img.chart {{ width:100%; border:1px solid var(--line); border-radius:14px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  .table-wrap {{ overflow-x:auto; }}
  th,td {{ text-align:left; padding:11px 10px; border-bottom:1px solid var(--line); }}
  th {{ color:var(--navy); background:var(--paper); }}
  code {{ background:#edf2f7; padding:2px 6px; border-radius:5px; }}
  .ok {{ color:var(--green); font-weight:bold; }}
  .split {{ display:grid; grid-template-columns:1fr 1fr; gap:28px; }}
  .callout {{ background:#fff8e6; border-left:5px solid var(--amber); padding:16px 18px; border-radius:8px; }}
  footer {{ padding:28px 56px; color:var(--muted); font-size:13px; }}
  @media (max-width:800px) {{ .cards,.split {{ grid-template-columns:1fr; }} header,section,footer {{ padding-left:24px; padding-right:24px; }} }}
</style>
</head>
<body>
<main>
<header>
  <div class="eyebrow">Northstar Research | Evidence Brief</div>
  <h1>{html.escape(metrics['company'])} <span style="font-weight:400">({html.escape(metrics['ticker'])})</span></h1>
  <p>Financial trajectory as of {html.escape(metrics['as_of'])}. Dataset: synthetic demonstration.</p>
  <div class="release {release_class}">{html.escape(release_label)}</div>
</header>
<section>
  <h2>Task contract and evidence scope</h2>
  <p><strong>Task:</strong> {html.escape(task_definition)}</p>
  <div class="callout">
    This workflow uses only the supplied evidence. It does not fetch market prices,
    add peer benchmarks, forecast future performance, or produce a trading recommendation.
  </div>
</section>
<section>
  <h2>Key observations</h2>
  <div class="cards">
    <div class="card"><span>Latest revenue</span><strong>{_money(latest['revenue'])}</strong></div>
    <div class="card"><span>Revenue growth</span><strong>{_pct(latest['revenue_growth'])}</strong></div>
    <div class="card"><span>Operating margin</span><strong>{_pct(latest['operating_margin'])}</strong></div>
    <div class="card"><span>Free cash flow</span><strong>{_money(latest['free_cash_flow'])}</strong></div>
  </div>
</section>
<section>
  <h2>Financial evidence</h2>
  <img class="chart" src="{chart_data}" alt="Revenue and margin chart">
</section>
<section>
  <h2>Research interpretation</h2>
  {paragraphs}
</section>
<section>
  <div class="split">
    <div>
      <h2>Annual financial detail</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Period</th><th>Revenue</th><th>Growth</th><th>Gross margin</th><th>Operating margin</th><th>Net margin</th><th>FCF</th><th>Net debt</th><th>Diluted EPS</th><th>Source</th></tr></thead>
          <tbody>{rows_html}</tbody>
        </table>
      </div>
    </div>
    <div>
      <h2>Calculated changes</h2>
      <ul>
        <li>Gross margin vs first period: {_pct(change['gross_margin_vs_first'])}</li>
        <li>Operating margin vs first period: {_pct(change['operating_margin_vs_first'])}</li>
        <li>Net debt vs first period: {_money(change['net_debt_vs_first'])}</li>
        <li>Diluted EPS vs prior period: {_money(change['diluted_eps_vs_previous'])}</li>
        <li>FCF / net income: {_pct(latest['free_cash_flow_conversion'])}</li>
        <li>Operating cash flow / net income: {_pct(latest['operating_cash_conversion'])}</li>
      </ul>
      <div class="callout">
        <strong>Research posture:</strong> {html.escape(metrics['research_posture'])}.<br>
        This is a bounded interpretation of the supplied dataset, not a valuation or recommendation.
      </div>
    </div>
  </div>
</section>
<section>
  <h2>Agent runtime evidence</h2>
  <p>Report generation mode: <strong>{html.escape(draft.get('generation_mode', 'unknown'))}</strong>.
  Model-role call status is recorded below; Python checks and the independent critic remain authoritative.</p>
  <table>
    <thead><tr><th>Role</th><th>Provider</th><th>Model</th><th>Status</th><th>Prompt hash</th></tr></thead>
    <tbody>{runtime_rows}</tbody>
  </table>
</section>
<section>
  <div class="split">
    <div><h2>Independent critic</h2>{findings_html}</div>
    <div><h2>Limitations</h2><ul>{limitations}</ul></div>
  </div>
</section>
<footer>
  Produced by Northstar Research. All calculations are reproducible from the checked input.
  {html.escape(release_label)}.
</footer>
</main>
</body>
</html>"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(document, encoding="utf-8")


def render_pdf(
    metrics: dict[str, Any],
    draft: dict[str, Any],
    review: dict[str, Any],
    evidence: dict[str, Any],
    chart_path: Path,
    output_path: Path,
    approval: dict[str, Any] | None = None,
) -> None:
    approval = approval or {}
    released = bool(approval.get("decision") == "approved_for_delivery")
    release_label = (
        f"Released with Human Owner approval by {approval.get('approved_by')}"
        if released
        else "Awaiting Human Owner approval - locked preview"
    )
    footer_status = (
        f"Human approved by {approval.get('approved_by')}"
        if released
        else "Locked preview - awaiting approval"
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor(PALETTE["navy"]),
        spaceAfter=6,
        alignment=TA_LEFT,
    )
    h2_style = ParagraphStyle(
        "CustomH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor(PALETTE["blue"]),
        spaceBefore=10,
        spaceAfter=7,
    )
    body_style = ParagraphStyle(
        "CustomBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=14,
        textColor=colors.HexColor(PALETTE["ink"]),
        spaceAfter=7,
    )
    small_style = ParagraphStyle(
        "CustomSmall",
        parent=body_style,
        fontSize=7.5,
        leading=10,
        textColor=colors.HexColor(PALETTE["muted"]),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=16 * mm,
        title=f"{metrics['company']} Evidence Brief",
        author="Northstar Research",
    )

    def footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor(PALETTE["line"]))
        canvas.line(18 * mm, 12 * mm, 192 * mm, 12 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor(PALETTE["muted"]))
        canvas.drawString(
            18 * mm,
            8 * mm,
            f"Northstar Research | {footer_status}",
        )
        canvas.drawRightString(192 * mm, 8 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    story = [
        Paragraph("NORTHSTAR RESEARCH", small_style),
        Paragraph(f"{metrics['company']} ({metrics['ticker']})", title_style),
        Paragraph(
            f"Evidence Brief | Financial trajectory as of {metrics['as_of']} | Synthetic demonstration data",
            body_style,
        ),
        Paragraph(
            "<b>Release status:</b> " + html.escape(release_label),
            body_style,
        ),
        HRFlowable(width="100%", color=colors.HexColor(PALETTE["line"])),
        Spacer(1, 8),
    ]

    latest = metrics["latest"]
    story.extend(
        [
            Paragraph("Task contract and evidence scope", h2_style),
            Paragraph(
                html.escape(_pdf_task_definition(evidence.get("task_definition"))),
                body_style,
            ),
            Paragraph(
                "This workflow uses only supplied evidence. It does not fetch market prices, "
                "add peer benchmarks, forecast future performance, or produce a trading recommendation.",
                body_style,
            ),
            Paragraph("Key observations", h2_style),
        ]
    )
    key_data = [
        [
            "Latest revenue",
            "Revenue growth",
            "Operating margin",
            "Free cash flow",
        ],
        [
            _money(latest["revenue"]),
            _pct(latest["revenue_growth"]),
            _pct(latest["operating_margin"]),
            _money(latest["free_cash_flow"]),
        ],
    ]
    key_table = Table(key_data, colWidths=[43 * mm] * 4)
    key_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["paper"])),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(PALETTE["muted"])),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7),
                ("FONTSIZE", (0, 1), (-1, 1), 12),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor(PALETTE["navy"])),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(PALETTE["line"])),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([key_table, Spacer(1, 10), RLImage(str(chart_path), width=174 * mm, height=87 * mm)])
    story.append(Paragraph("Research interpretation", h2_style))
    for paragraph in draft["paragraphs"]:
        story.append(Paragraph(html.escape(paragraph), body_style))

    story.append(Paragraph("Annual financial detail", h2_style))
    performance_data = [
        ["Period", "Revenue", "Growth", "Gross", "Operating", "Net", "Diluted EPS"]
    ]
    for index, row in enumerate(evidence["rows"]):
        performance_data.append(
            [
                row["period"],
                _money(row["revenue"]),
                _pct(metrics["series"]["revenue_growth"][index]),
                _pct(metrics["series"]["gross_margin"][index]),
                _pct(metrics["series"]["operating_margin"][index]),
                _pct(metrics["series"]["net_margin"][index]),
                _money(metrics["series"]["diluted_eps"][index]),
            ]
        )
    performance_table = Table(
        performance_data,
        colWidths=[22 * mm, 29 * mm, 27 * mm, 26 * mm, 28 * mm, 24 * mm, 18 * mm],
        repeatRows=1,
    )
    performance_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["paper"])),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(PALETTE["navy"])),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 6.8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PALETTE["line"])),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(performance_table)
    story.append(Spacer(1, 7))
    cash_data = [["Period", "Free cash flow", "FCF margin", "Net debt", "Source ID"]]
    for index, row in enumerate(evidence["rows"]):
        cash_data.append(
            [
                row["period"],
                _money(metrics["series"]["free_cash_flow"][index]),
                _pct(
                    metrics["series"]["free_cash_flow"][index]
                    / metrics["series"]["revenue"][index]
                ),
                _money(metrics["series"]["net_debt"][index]),
                row["source_id"],
            ]
        )
    cash_table = Table(
        cash_data,
        colWidths=[23 * mm, 36 * mm, 31 * mm, 32 * mm, 52 * mm],
        repeatRows=1,
    )
    cash_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["paper"])),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor(PALETTE["navy"])),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PALETTE["line"])),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(cash_table)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            f"FCF / net income: {_pct(latest['free_cash_flow_conversion'])}. "
            f"Operating cash flow / net income: {_pct(latest['operating_cash_conversion'])}. "
            f"Diluted EPS growth: {_pct(latest['diluted_eps_growth'])}.",
            small_style,
        )
    )
    story.append(Paragraph("Agent runtime evidence", h2_style))
    runtime_data = [["Role", "Provider", "Model", "Status", "Prompt hash"]]
    for item in (draft.get("model_audit"), review.get("model_audit")):
        if not item:
            continue
        runtime_data.append(
            [
                str(item.get("role", "Agent")),
                str(item.get("provider", "unknown")),
                str(item.get("model") or "template"),
                str(item.get("status", "unknown")),
                str(item.get("prompt_sha256", ""))[:16],
            ]
        )
    runtime_table = Table(runtime_data, colWidths=[30 * mm, 35 * mm, 40 * mm, 30 * mm, 39 * mm])
    runtime_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PALETTE["paper"])),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(PALETTE["line"])),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.extend(
        [
            Paragraph(
                "Report generation mode: "
                + html.escape(draft.get("generation_mode", "unknown")),
                body_style,
            ),
            runtime_table,
            Spacer(1, 8),
        ]
    )
    story.append(Paragraph("Critic and limitations", h2_style))
    if review["findings"]:
        for finding in review["findings"]:
            story.append(
                Paragraph(
                    f"<b>{html.escape(finding['severity'])}</b>: {html.escape(finding['message'])}",
                    body_style,
                )
            )
    else:
        story.append(
            Paragraph(
                "The independent critic found no critical issues. Human approval is still required before external use.",
                body_style,
            )
        )
    for limitation in evidence["limitations"]:
        story.append(Paragraph(f"- {html.escape(limitation)}", body_style))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Research posture: "
            + html.escape(metrics["research_posture"])
            + ". This is a bounded interpretation of supplied data, not a valuation or recommendation.",
            body_style,
        )
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def write_delivery_manifest(
    output_path: Path,
    run_id: str,
    artifacts: dict[str, Path],
    checks: list[dict[str, Any]],
    status: str = "awaiting_approval",
    approval: dict[str, Any] | None = None,
    model_runtime: list[dict[str, Any]] | None = None,
    project_root: Path | None = None,
) -> None:
    from .checks import sha256_file

    def artifact_reference(path: Path) -> str:
        if project_root is not None:
            try:
                return path.resolve().relative_to(project_root.resolve()).as_posix()
            except ValueError:
                pass
        return path.name

    payload = {
        "run_id": run_id,
        "created_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat(),
        "artifacts": {
            name: {
                "path": artifact_reference(path),
                "sha256": sha256_file(path),
            }
            for name, path in artifacts.items()
        },
        "checks": checks,
        "human_approval_required": True,
        "status": status,
        "approval": approval,
        "model_runtime": model_runtime or [],
    }
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
