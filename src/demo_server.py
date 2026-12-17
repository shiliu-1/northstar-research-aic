from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import WorkflowRequest
from northstar.evolution import propose
from northstar.workflow import (
    Workflow,
    approve_run,
    create_run_id,
    request_changes as record_change_request,
    resume_after_changes,
)


RUNS: dict[str, dict] = {}

STAGE_SPEC = [
    ("validate_request", "任务契约", "锁定研究目标、公司、证据范围和禁止事项"),
    ("collect_evidence", "Evidence Agent", "提取 CSV/PDF 表格并保存来源 ID"),
    ("compute_metrics", "Analysis Agent", "Python 计算增长、利润率、现金流、杠杆和 EPS"),
    ("draft_report", "Report Agent", "按独立上下文生成六段研报"),
    ("critic_review", "Critic Agent", "独立检查数字、引用、限制和建议边界"),
    ("render_delivery", "Renderer Agent", "生成图表、HTML 和 PDF"),
    ("verify_delivery", "Harness 自动验收", "检查工件、哈希、PDF 头和 Critic 结论"),
    ("human_approval", "Human Owner", "人工批准后才允许最终发布"),
    ("finalize_delivery", "最终交付", "写入审批记录并锁定批准版本"),
]

STATUS_LABELS = {
    "running": "工作流运行中",
    "awaiting_approval": "技术检查完成，等待人工审批",
    "changes_requested": "Human Owner 已退回修改，等待按意见重新送审",
    "delivered": "已获人工批准并交付",
    "interrupted": "运行已中断，可从检查点恢复",
    "blocked": "交付已被质量门阻断",
    "unknown": "未找到运行记录",
}


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _money(value: float | None, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    return f"{value:,.1f}{suffix}"


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def build_status_payload(run_id: str) -> dict:
    memory = RUNS.get(run_id, {})
    state_path = ROOT / ".state" / "runs" / run_id / "state.json"
    state = _read_json(state_path)
    if not state:
        return {
            "run_id": run_id,
            "status": memory.get("status", "unknown"),
            "status_label": STATUS_LABELS.get(
                memory.get("status", "unknown"), STATUS_LABELS["unknown"]
            ),
            "message": memory.get("message", "正在初始化本次运行。"),
            "stages": [
                {
                    "id": stage_id,
                    "label": label,
                    "detail": detail,
                    "state": "active" if memory.get("status") == "running" and index == 0 else "pending",
                }
                for index, (stage_id, label, detail) in enumerate(STAGE_SPEC)
            ],
        }

    status = state.get("status", "unknown")
    current_step = state.get("current_step", "")
    completed = state.get("completed", {})
    run_root = ROOT / "output" / "runs" / run_id
    evidence = _read_json(run_root / "audit" / "evidence.json")
    metrics = _read_json(run_root / "audit" / "metrics.json")
    draft = _read_json(run_root / "audit" / "draft.json")
    review = _read_json(run_root / "audit" / "review.json")
    manifest = _read_json(run_root / "delivery-manifest.json")
    approval = _read_json(run_root / "audit" / "approval.json")
    rejection = _read_json(run_root / "audit" / "rejection.json")
    team_contract = _read_json(run_root / "audit" / "team-contract.json")
    handoffs = _read_json(run_root / "audit" / "handoff-ledger.json")

    stages = []
    for stage_id, label, detail in STAGE_SPEC:
        if stage_id in completed or status == "delivered":
            stage_state = "complete"
        elif stage_id == current_step:
            stage_state = "active"
        else:
            stage_state = "pending"
        if stage_id == "critic_review" and state.get("repair_rounds", 0):
            detail = (
                f"发现报告问题并触发修复，已完成 {state['repair_rounds']} 轮重新审核"
            )
        stages.append(
            {
                "id": stage_id,
                "label": label,
                "detail": detail,
                "state": stage_state,
            }
        )

    request = state.get("request", {})
    latest = metrics.get("latest", {}) if metrics else {}
    cards = []
    if latest:
        cards = [
            {
                "label": "最新收入",
                "value": _money(latest.get("revenue"), " 百万"),
                "hint": latest.get("period", ""),
            },
            {
                "label": "收入同比",
                "value": _pct(latest.get("revenue_growth")),
                "hint": f"{latest.get('period', '')} vs prior year",
            },
            {
                "label": "营业利润率",
                "value": _pct(latest.get("operating_margin")),
                "hint": f"较首期 {metrics['change']['operating_margin_vs_first'] * 100:.1f} pp",
            },
            {
                "label": "自由现金流",
                "value": _money(latest.get("free_cash_flow"), " 百万"),
                "hint": f"FCF margin {_pct(latest.get('free_cash_flow_margin'))}",
            },
            {
                "label": "净债务 / 净现金",
                "value": _money(latest.get("net_debt"), " 百万"),
                "hint": "负值代表净现金" if latest.get("net_cash_position") else "正值为净债务",
            },
            {
                "label": "稀释 EPS",
                "value": _money(latest.get("diluted_eps")),
                "hint": f"同比 {_pct(latest.get('diluted_eps_growth'))}",
            },
        ]

    model_runtime = manifest.get("model_runtime") or [
        draft.get("model_audit"),
        review.get("model_audit"),
    ]
    model_runtime = [item for item in model_runtime if item]
    for item in model_runtime:
        item["status_label"] = {
            "ok": "调用成功",
            "not_configured": "未配置",
            "auth_failed": "认证失败",
            "permission_denied": "权限不足",
            "failed": "调用失败，已回退",
            "empty_response": "无最终内容，已回退",
        }.get(item.get("status"), str(item.get("status", "unknown")))

    preview_html = (
        f"/download/{urllib.parse.quote(run_id)}/brief.html"
        if (run_root / "brief.html").is_file()
        else None
    )
    final_links = {}
    if status == "delivered":
        final_links = {
            "html": preview_html,
            "pdf": f"/download/{urllib.parse.quote(run_id)}/brief.pdf",
            "manifest": f"/download/{urllib.parse.quote(run_id)}/delivery-manifest.json",
        }

    last_event = state.get("events", [])[-1] if state.get("events") else {}
    message = {
        "running": "系统正在执行当前阶段，进度会自动更新。",
        "awaiting_approval": "报告、图表和审计记录已经通过技术检查。请先审阅，再由 Human Owner 明确批准。",
        "changes_requested": "Human Owner 已退回报告，修改意见已封存；系统需要重新生成、审查和验收后才能再次送审。",
        "delivered": "Human Owner 已批准，最终 HTML、PDF 和审计清单已解锁。",
        "interrupted": "上次运行保留了已验证的中间结果，可以从检查点继续。",
        "blocked": last_event.get("details", {}).get(
            "message", "质量控制发现了必须处理的问题。"
        ),
    }.get(status, STATUS_LABELS.get(status, "状态未知"))

    return {
        "run_id": run_id,
        "status": status,
        "status_label": STATUS_LABELS.get(status, status),
        "message": message,
        "company": request.get("company", metrics.get("company", "")),
        "ticker": request.get("ticker", metrics.get("ticker", "")),
        "task_definition": request.get("task_definition", ""),
        "provider": request.get("provider_mode", ""),
        "input_format": evidence.get("input_format", ""),
        "as_of": metrics.get("as_of", ""),
        "dataset_status": metrics.get("dataset_status", ""),
        "research_posture": metrics.get("research_posture", ""),
        "stages": stages,
        "cards": cards,
        "paragraphs": draft.get("paragraphs", []),
        "generation_mode": draft.get("generation_mode", ""),
        "model_runtime": model_runtime,
        "repair_rounds": state.get("repair_rounds", 0),
        "human_change_rounds": state.get("human_change_rounds", 0),
        "critic": {
            "verdict": review.get("verdict", ""),
            "critical_count": review.get("critical_count", 0),
            "findings": review.get("findings", []),
        },
        "approval": approval or None,
        "rejection": rejection or None,
        "team_contract": team_contract,
        "handoff_ledger": handoffs,
        "preview_html": preview_html,
        "links": final_links,
        "last_event": last_event,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "NorthstarDemo/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/index.html"}:
            self._send(HTTPStatus.OK, FRONTEND_PATH.read_bytes(), "text/html; charset=utf-8")
            return
        if self.path.startswith("/api/status/"):
            run_id = self.path.rsplit("/", 1)[-1]
            payload = build_status_payload(run_id)
            self._send_json(payload)
            return
        if self.path.startswith("/download/"):
            self._download()
            return
        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if self.path.startswith("/api/approve/"):
            run_id = self.path.rsplit("/", 1)[-1]
            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                result = approve_run(
                    ROOT,
                    run_id,
                    str(payload.get("approved_by") or "Human Owner"),
                    str(payload.get("notes") or "Approved in the demo interface."),
                )
                RUNS[run_id] = result
                self._send_json(result)
            except Exception as exc:
                self._send_json(
                    {"status": "blocked", "message": str(exc), "run_id": run_id},
                    HTTPStatus.BAD_REQUEST,
                )
            return
        if self.path.startswith("/api/reject/"):
            run_id = self.path.rsplit("/", 1)[-1]
            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                result = record_change_request(
                    ROOT,
                    run_id,
                    str(payload.get("rejected_by") or "Human Owner"),
                    str(payload.get("notes") or ""),
                )
                RUNS[run_id] = result
                self._send_json(result)
            except Exception as exc:
                self._send_json(
                    {"status": "blocked", "message": str(exc), "run_id": run_id},
                    HTTPStatus.BAD_REQUEST,
                )
            return
        if self.path.startswith("/api/revise/"):
            run_id = self.path.rsplit("/", 1)[-1]
            try:
                result = resume_after_changes(ROOT, run_id)
                RUNS[run_id] = result
                self._send_json(result)
            except Exception as exc:
                self._send_json(
                    {"status": "blocked", "message": str(exc), "run_id": run_id},
                    HTTPStatus.BAD_REQUEST,
                )
            return
        if self.path.startswith("/api/evolution/"):
            run_id = self.path.rsplit("/", 1)[-1]
            length = int(self.headers.get("Content-Length", "0"))
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
                proposal = propose(
                    ROOT,
                    run_id,
                    str(payload.get("feedback") or ""),
                )
                self._send_json(proposal, HTTPStatus.CREATED)
            except Exception as exc:
                self._send_json(
                    {"status": "blocked", "message": str(exc), "run_id": run_id},
                    HTTPStatus.BAD_REQUEST,
                )
            return
        if self.path != "/api/run":
            self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send_json({"status": "error", "message": "Invalid JSON"}, HTTPStatus.BAD_REQUEST)
            return
        company = str(payload.get("company") or "Aurora Semiconductor").strip()
        ticker = str(payload.get("ticker") or "AURA").strip().upper()
        provider_mode = str(payload.get("provider") or "deterministic")
        if provider_mode not in {
            "deterministic",
            "deepseek-api",
            "replay",
            "openai-compatible",
        }:
            provider_mode = "deterministic"
        input_format = str(payload.get("input_format") or "csv").lower()
        if input_format == "pdf":
            input_path = ROOT / "data" / "raw" / "sample_aurora_source.pdf"
        else:
            input_path = ROOT / "data" / "raw" / "sample_aurora.csv"
        run_id = create_run_id()
        RUNS[run_id] = {
            "status": "running",
            "company": company,
            "ticker": ticker,
            "provider": provider_mode,
            "input_format": input_format,
        }

        def execute() -> None:
            try:
                request = WorkflowRequest(
                    company=company,
                    ticker=ticker,
                    input_path=input_path,
                    meta_path=ROOT / "data" / "raw" / "sample_aurora_meta.json",
                    run_id=run_id,
                    provider_mode=provider_mode,
                    repair_demo=bool(payload.get("repair_demo")),
                    task_definition=str(
                        payload.get("task_definition")
                        or "Assess the supplied financial evidence without market data."
                    ),
                    replay_source_run=str(
                        payload.get("replay_source_run")
                        or "data/recorded_model_transcript.json"
                    ),
                )
                result = Workflow(request, ROOT).run()
                RUNS[run_id] = result
            except Exception as exc:  # Server boundary should return a readable error.
                RUNS[run_id] = {
                    "status": "blocked",
                    "message": str(exc),
                    "run_id": run_id,
                }

        threading.Thread(target=execute, daemon=True).start()
        self._send_json({"run_id": run_id, "status": "running"}, HTTPStatus.ACCEPTED)

    def _download(self) -> None:
        parts = self.path.split("/")
        if len(parts) != 4:
            self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")
            return
        run_id = urllib.parse.unquote(parts[2])
        filename = urllib.parse.unquote(parts[3])
        allowed = {"brief.html", "brief.pdf", "delivery-manifest.json", "metrics-chart.png"}
        if filename not in allowed:
            self._send(HTTPStatus.FORBIDDEN, b"File not allowed", "text/plain")
            return
        path = ROOT / "output" / "runs" / run_id / filename
        if not path.is_file():
            self._send(HTTPStatus.NOT_FOUND, b"File not found", "text/plain")
            return
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".pdf": "application/pdf",
            ".json": "application/json",
            ".png": "image/png",
        }[path.suffix]
        self._send(HTTPStatus.OK, path.read_bytes(), content_type)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, json.dumps(payload, indent=2).encode("utf-8"), "application/json")

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        print(f"[demo] {self.address_string()} - {fmt % args}")


FRONTEND_PATH = ROOT / "frontend" / "index.html"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Northstar demo UI.")
    parser.add_argument("--port", type=int, default=int(os.getenv("NORTHSTAR_PORT", "8765")))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server = None
    bound_port = args.port
    for candidate in range(args.port, args.port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
            bound_port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError(
            f"No free localhost port found in {args.port}-{args.port + 19}."
        )

    url = f"http://127.0.0.1:{bound_port}"
    print(f"Northstar Research demo: {url}")
    if not args.no_browser and not os.getenv("NORTHSTAR_NO_BROWSER"):
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
