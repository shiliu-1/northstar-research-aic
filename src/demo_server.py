from __future__ import annotations

import json
import sys
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import WorkflowRequest
from northstar.evolution import propose
from northstar.workflow import Workflow, approve_run, create_run_id


RUNS: dict[str, dict] = {}


class Handler(BaseHTTPRequestHandler):
    server_version = "NorthstarDemo/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/index.html"}:
            self._send(HTTPStatus.OK, FRONTEND_PATH.read_bytes(), "text/html; charset=utf-8")
            return
        if self.path.startswith("/api/status/"):
            run_id = self.path.rsplit("/", 1)[-1]
            payload = RUNS.get(run_id, {"status": "unknown"})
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
            "deepseek-local",
            "kimi-oauth",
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
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Northstar Research demo: http://127.0.0.1:8765")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
