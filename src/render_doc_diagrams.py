from __future__ import annotations

import base64
import html
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

NAVY = "#102a43"
BLUE = "#2f5d8a"
INK = "#334e68"
MUTED = "#627d98"
LINE = "#cbd8e6"
PAPER = "#f4f8fb"
AGENT = "#eaf3fb"
CONTROL = "#fff4d6"
HUMAN = "#e6f6ed"
OUTPUT = "#f0eafa"
DIAGRAM_START = "<!-- DIAGRAM_DATA:START -->"
DIAGRAM_END = "<!-- DIAGRAM_DATA:END -->"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        size=size,
    )


def box(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    title: str,
    lines: list[str],
    fill: str,
    outline: str = BLUE,
) -> None:
    draw.rounded_rectangle(rect, radius=18, fill=fill, outline=outline, width=3)
    x1, y1, _, _ = rect
    draw.text((x1 + 20, y1 + 16), title, fill=NAVY, font=font(22, True))
    y = y1 + 52
    for line in lines:
        draw.text((x1 + 20, y), line, fill=INK, font=font(16))
        y += 25


def arrow(
    draw: ImageDraw.ImageDraw,
    points: list[tuple[int, int]],
    color: str = "#526d82",
    width: int = 4,
) -> None:
    draw.line(points, fill=color, width=width, joint="curve")
    x1, y1 = points[-2]
    x2, y2 = points[-1]
    dx = 1 if x2 >= x1 else -1
    dy = 1 if y2 >= y1 else -1
    if abs(x2 - x1) >= abs(y2 - y1):
        head = [(x2, y2), (x2 - 14 * dx, y2 - 8), (x2 - 14 * dx, y2 + 8)]
    else:
        head = [(x2, y2), (x2 - 8, y2 - 14 * dy), (x2 + 8, y2 - 14 * dy)]
    draw.polygon(head, fill=color)


def make_workflow() -> None:
    image = Image.new("RGB", (1600, 1000), PAPER)
    draw = ImageDraw.Draw(image)
    draw.text(
        (45, 35),
        "Northstar Research - Evidence Brief Workflow",
        fill=NAVY,
        font=font(34, True),
    )
    draw.text(
        (45, 82),
        "Agent decisions + deterministic Harness + durable state + Human approval",
        fill=MUTED,
        font=font(18),
    )

    box(draw, (50, 145, 350, 260), "Human Owner", ["Need + scope", "Final approval"], HUMAN, "#2f855a")
    box(draw, (420, 145, 760, 280), "Orchestrator", ["Role + stage contracts", "Handoff ledger", "Checks + retries"], CONTROL, "#b7791f")
    box(draw, (830, 145, 1130, 260), "Evidence Agent", ["CSV / PDF / OCR", "Confidence + Source IDs"], AGENT)
    box(draw, (1200, 145, 1540, 260), "Gate 1", ["Schema + periods", "Sources + identities"], CONTROL, "#b7791f")
    box(draw, (830, 325, 1130, 440), "Analysis Agent", ["Python metrics", "Checked values"], AGENT)
    box(draw, (1200, 325, 1540, 440), "Gate 2", ["Recompute", "Metric evidence"], CONTROL, "#b7791f")
    box(draw, (830, 505, 1130, 620), "Report Agent", ["Model or replay", "6 paragraphs"], AGENT)
    box(draw, (1200, 505, 1540, 620), "Critic Agent", ["Independent audit", "Pass / repair"], AGENT)
    box(draw, (1200, 700, 1540, 805), "Repair Loop", ["Max 2 rounds", "Critical findings"], OUTPUT, "#6b46a1")
    box(draw, (830, 700, 1130, 815), "Renderer", ["HTML + PDF", "Chart + manifest"], AGENT)
    box(draw, (420, 700, 760, 815), "Verification Gate", ["PDF + hashes", "Critic + state"], CONTROL, "#b7791f")
    box(draw, (420, 505, 760, 635), "Human Approval", ["awaiting_approval", "approve -> delivered", "reject -> full recheck"], HUMAN, "#2f855a")
    box(draw, (50, 700, 350, 815), "Product Outputs", ["HTML / PDF", "Audit + approval"], OUTPUT, "#6b46a1")

    arrow(draw, [(350, 200), (420, 200)])
    arrow(draw, [(760, 200), (830, 200)])
    arrow(draw, [(1130, 200), (1200, 200)])
    arrow(draw, [(1370, 260), (1370, 325)], "#b7791f")
    arrow(draw, [(1200, 380), (1130, 380)])
    arrow(draw, [(980, 440), (980, 505)])
    arrow(draw, [(1130, 560), (1200, 560)])
    arrow(draw, [(1370, 620), (1370, 700)], "#c53030")
    arrow(draw, [(1200, 750), (1130, 750)], "#c53030")
    arrow(draw, [(980, 700), (760, 750)])
    arrow(draw, [(590, 700), (590, 620)])
    arrow(draw, [(760, 555), (830, 555)], "#c53030")
    arrow(draw, [(420, 560), (350, 750)])
    arrow(draw, [(200, 700), (200, 260)], "#2f855a")

    image.save(DOCS / "workflow.png")


def make_team_diagram() -> None:
    image = Image.new("RGB", (1600, 1000), "#f7fafc")
    draw = ImageDraw.Draw(image)
    draw.text(
        (45, 30),
        "Northstar Research - Annotated Agent Team and Workflow",
        fill=NAVY,
        font=font(34, True),
    )
    draw.text(
        (45, 78),
        "Blue = Agent   Amber = Harness Gate   Green = Human Owner   Purple = durable output",
        fill=MUTED,
        font=font(17),
    )

    lanes = [
        ((35, 115, 1565, 285), "1. OWNERSHIP & CONTROL"),
        ((35, 305, 820, 650), "2. EVIDENCE & ANALYSIS"),
        ((35, 670, 820, 950), "3. GENERATION & DELIVERY"),
        ((850, 115, 1565, 950), "4. DURABLE STATE, ACCEPTANCE & EVO"),
    ]
    for rect, title in lanes:
        draw.rounded_rectangle(rect, radius=18, fill="#fbfdff", outline=LINE, width=2)
        draw.text((rect[0] + 20, rect[1] + 18), title, fill=MUTED, font=font(17, True))

    box(draw, (65, 170, 300, 265), "Human Owner", ["Inputs: need + limits", "Output: approval"], HUMAN, "#2f855a")
    box(draw, (390, 170, 740, 265), "Orchestrator + State", ["Role/stage contracts", "Handoff ledger + resume"], CONTROL, "#b7791f")
    box(draw, (850, 170, 1215, 265), "Gate 1: Evidence", ["Input: raw files", "Code: checks.py"], CONTROL, "#b7791f")
    box(draw, (1270, 170, 1535, 265), "Audit Store", ["State + hashes", "Request + approval"], OUTPUT, "#6b46a1")
    box(draw, (65, 355, 365, 470), "Evidence Agent", ["In: CSV/PDF + metadata", "Out: rows + source IDs"], AGENT)
    box(draw, (430, 355, 755, 470), "Gate 1: Evidence", ["Schema + periods", "Sources + accounting"], CONTROL, "#b7791f")
    box(draw, (430, 520, 755, 630), "Analysis Agent", ["In: checked evidence", "Out: metrics.json"], AGENT)
    box(draw, (65, 520, 365, 630), "Human Scope", ["Source boundaries", "No market data"], HUMAN, "#2f855a")
    box(draw, (65, 720, 320, 835), "Report Agent", ["In: evidence + metrics", "Out: 6-paragraph draft"], AGENT)
    box(draw, (380, 720, 650, 835), "Critic Agent", ["Independent model", "Tolerance checks"], AGENT)
    box(draw, (700, 720, 800, 835), "Repair", ["max 2"], OUTPUT, "#6b46a1")
    box(draw, (850, 335, 1215, 470), "Product Acceptance Gate", ["1. Artifacts + Critic + hashes", "2. awaiting_approval", "3. Approve or return to draft"], CONTROL, "#b7791f")
    box(draw, (1270, 335, 1535, 470), "Human Approval", ["approval.json", "approver + timestamp"], HUMAN, "#2f855a")
    box(draw, (850, 525, 1215, 650), "Product Outputs", ["HTML + PDF + chart", "Manifest + audit files"], OUTPUT, "#6b46a1")
    box(draw, (1270, 525, 1535, 650), "Model Evidence", ["Provider + model", "Prompt/response hashes"], AGENT)
    box(draw, (850, 725, 1215, 875), "Evo", ["Feedback -> candidate", "Tests -> Human adopt/rollback"], AGENT)
    box(draw, (1270, 725, 1535, 875), "Verification", ["Recovery checkpoints", "Repair + replay evidence"], OUTPUT, "#6b46a1")

    arrow(draw, [(300, 215), (390, 215)], "#2f855a")
    arrow(draw, [(740, 215), (850, 215)])
    arrow(draw, [(1215, 215), (1270, 215)])
    arrow(draw, [(740, 410), (850, 410)], "#b7791f")
    arrow(draw, [(1030, 470), (1030, 525)], "#2f855a")
    arrow(draw, [(850, 585), (650, 585)])
    arrow(draw, [(430, 585), (365, 585)])
    arrow(draw, [(590, 630), (590, 720)])
    arrow(draw, [(320, 775), (380, 775)])
    arrow(draw, [(650, 775), (700, 775)], "#c53030")
    arrow(draw, [(800, 800), (850, 800)])
    arrow(draw, [(1215, 800), (1270, 800)])
    arrow(draw, [(365, 410), (430, 410)])
    arrow(draw, [(755, 560), (850, 585)])
    arrow(draw, [(1215, 585), (1270, 585)])

    image.save(DOCS / "team-workflow-annotated.png")


def png_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def embedded_figure(image_name: str, alt: str, caption: str) -> str:
    uri = png_data_uri(DOCS / image_name)
    return "\n".join(
        [
            DIAGRAM_START,
            '<figure style="margin: 1rem 0;">',
            (
                f'<img src="{uri}" alt="{html.escape(alt, quote=True)}" '
                'style="display:block;width:100%;height:auto;border:1px solid #cbd8e6;'
                'border-radius:10px;background:#ffffff;" />'
            ),
            (
                '<figcaption style="margin-top:0.5rem;color:#486581;font-size:0.95rem;">'
                f"{html.escape(caption)}</figcaption>"
            ),
            "</figure>",
            DIAGRAM_END,
        ]
    )


def embed_in_markdown(
    document: Path,
    image_name: str,
    alt: str,
    caption: str,
) -> None:
    text = document.read_text(encoding="utf-8")
    block = embedded_figure(image_name, alt, caption)
    existing = re.compile(
        re.escape(DIAGRAM_START) + r".*?" + re.escape(DIAGRAM_END),
        flags=re.DOTALL,
    )
    if existing.search(text):
        text = existing.sub(lambda _: block, text, count=1)
    else:
        reference = re.compile(r"!\[[^\]]*\]\(" + re.escape(image_name) + r"\)")
        if not reference.search(text):
            raise RuntimeError(
                f"Markdown image reference for {image_name} not found in {document}"
            )
        text = reference.sub(lambda _: block, text, count=1)
    document.write_text(text, encoding="utf-8")


def make_self_contained_html() -> None:
    entries = [
        (
            "Northstar Research：证据简报长程工作流",
            "从 Human Owner 任务、证据门、分析、报告、Critic、渲染、验证到最终批准的全流程。",
            png_data_uri(DOCS / "workflow.png"),
        ),
        (
            "Northstar Research：带注释的智能体团队与工作流",
            "按所有权与控制、证据与分析、生成与交付、持久状态和验收四个区域组织。",
            png_data_uri(DOCS / "team-workflow-annotated.png"),
        ),
    ]
    cards = []
    for title, description, uri in entries:
        cards.append(
            "\n".join(
                [
                    "<section>",
                    f"<h2>{html.escape(title)}</h2>",
                    f"<p>{html.escape(description)}</p>",
                    f'<img src="{uri}" alt="{html.escape(title, quote=True)}" />',
                    "</section>",
                ]
            )
        )
    page = "\n".join(
        [
            "<!doctype html>",
            '<html lang="zh-CN">',
            "<head>",
            '<meta charset="utf-8" />',
            '<meta name="viewport" content="width=device-width, initial-scale=1" />',
            "<title>Northstar Research 图表</title>",
            "<style>",
            "body{margin:0;background:#f4f8fb;color:#102a43;font-family:Arial,'Microsoft YaHei',sans-serif;}",
            "main{max-width:1180px;margin:0 auto;padding:32px 20px 60px;}",
            "h1{font-size:1.8rem;margin:0 0 24px;}",
            "section{background:#fff;border:1px solid #cbd8e6;border-radius:14px;padding:22px;margin:0 0 24px;}",
            "h2{font-size:1.25rem;margin:0 0 8px;}",
            "p{margin:0 0 16px;color:#486581;line-height:1.6;}",
            "img{display:block;width:100%;height:auto;border:1px solid #cbd8e6;border-radius:10px;}",
            "</style>",
            "</head>",
            "<body><main>",
            "<h1>Northstar Research 图表</h1>",
            *cards,
            "</main></body>",
            "</html>",
        ]
    )
    (DOCS / "diagrams.html").write_text(page, encoding="utf-8")


def main() -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    make_workflow()
    make_team_diagram()
    embed_in_markdown(
        DOCS / "architecture.md",
        "workflow.png",
        "Northstar Research 证据简报工作流图",
        "工作流图：Agent 负责提案或生成，Harness 负责门控，最终发布需要 Human Owner 审批。",
    )
    embed_in_markdown(
        DOCS / "agent-team-design.md",
        "team-workflow-annotated.png",
        "Northstar Research 带注释的智能体团队与工作流图",
        "团队与工作流图：蓝色为 Agent，琥珀色为 Harness 门，绿色为 Human Owner，紫色为持久化输出。",
    )
    make_self_contained_html()
    print(
        "Rendered PNG diagrams, embedded both directly into Markdown, "
        "and generated docs/diagrams.html"
    )


if __name__ == "__main__":
    main()
