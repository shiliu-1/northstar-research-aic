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
from northstar.workflow import Workflow, create_run_id


RUNS: dict[str, dict] = {}


class Handler(BaseHTTPRequestHandler):
    server_version = "NorthstarDemo/1.0"

    def do_GET(self) -> None:  # noqa: N802
        if self.path in {"/", "/index.html"}:
            self._send(HTTPStatus.OK, INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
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
        run_id = create_run_id()
        RUNS[run_id] = {"status": "running", "company": company, "ticker": ticker}

        def execute() -> None:
            try:
                request = WorkflowRequest(
                    company=company,
                    ticker=ticker,
                    input_path=ROOT / "data" / "raw" / "sample_aurora.csv",
                    meta_path=ROOT / "data" / "raw" / "sample_aurora_meta.json",
                    run_id=run_id,
                )
                result = Workflow(request, ROOT).run()
                result["status"] = "delivered"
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


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Northstar Research Demo</title>
<style>
  :root { --navy:#102a43; --blue:#2f5d8a; --paper:#f4f8fb; --line:#d9e2ec; --ink:#334e68; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--paper); color:var(--ink); font:16px/1.55 Arial,sans-serif; }
  main { max-width:980px; margin:36px auto; padding:0 22px; }
  .hero { background:linear-gradient(135deg,var(--navy),var(--blue)); color:white; padding:36px; border-radius:20px; }
  h1 { margin:0 0 8px; } h2 { color:var(--navy); }
  .hero p { margin:0; color:#dbeaf7; }
  .panel { background:white; border:1px solid var(--line); border-radius:18px; padding:28px; margin-top:20px; box-shadow:0 10px 32px rgba(16,42,67,.08); }
  .grid { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
  label { display:block; font-size:13px; color:#627d98; margin-bottom:6px; }
  input { width:100%; padding:11px 12px; border:1px solid var(--line); border-radius:9px; font-size:15px; }
  button { margin-top:18px; background:var(--blue); color:white; border:0; border-radius:10px; padding:12px 18px; font-weight:bold; cursor:pointer; }
  button:disabled { opacity:.55; cursor:wait; }
  pre { white-space:pre-wrap; background:#f8fafc; border:1px solid var(--line); padding:14px; border-radius:10px; }
  .links a { display:inline-block; margin:8px 14px 0 0; color:var(--blue); font-weight:bold; }
  .flow { display:flex; gap:8px; flex-wrap:wrap; margin-top:16px; }
  .flow span { background:#e8f1fb; color:var(--navy); padding:7px 10px; border-radius:20px; font-size:13px; }
  @media(max-width:700px){.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<main>
  <div class="hero">
    <h1>Northstar Research</h1>
    <p>Evidence-grounded earnings research with deterministic checks and independent review.</p>
    <div class="flow"><span>Evidence</span><span>Analysis</span><span>Report</span><span>Critic</span><span>Delivery</span></div>
  </div>
  <div class="panel">
    <h2>Run an Evidence Brief</h2>
    <div class="grid">
      <div><label for="company">Company</label><input id="company" value="Aurora Semiconductor"></div>
      <div><label for="ticker">Ticker</label><input id="ticker" value="AURA"></div>
    </div>
    <button id="run">Run workflow</button>
    <div id="result" style="margin-top:18px"><p>No run started.</p></div>
  </div>
</main>
<script>
const runButton = document.querySelector('#run');
const result = document.querySelector('#result');
let timer;
async function poll(runId) {
  const response = await fetch('/api/status/' + encodeURIComponent(runId));
  const data = await response.json();
  if (data.status === 'running') {
    result.innerHTML = '<p>Workflow running. Agent stages are executing...</p><pre>' + JSON.stringify(data, null, 2) + '</pre>';
    timer = setTimeout(() => poll(runId), 900);
    return;
  }
  runButton.disabled = false;
  const prefix = data.status === 'delivered' ? '/download/' + encodeURIComponent(runId) + '/' : '';
  const links = prefix ? `<div class="links"><a href="${prefix}brief.html" target="_blank">Open HTML brief</a><a href="${prefix}brief.pdf" target="_blank">Open PDF</a><a href="${prefix}delivery-manifest.json" target="_blank">Audit manifest</a></div>` : '';
  result.innerHTML = '<pre>' + JSON.stringify(data, null, 2) + '</pre>' + links;
}
runButton.addEventListener('click', async () => {
  runButton.disabled = true;
  result.innerHTML = '<p>Starting workflow...</p>';
  const response = await fetch('/api/run', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({company: document.querySelector('#company').value, ticker: document.querySelector('#ticker').value})
  });
  const data = await response.json();
  if (data.run_id) poll(data.run_id);
  else { runButton.disabled = false; result.innerHTML = '<pre>' + JSON.stringify(data, null, 2) + '</pre>'; }
});
</script>
</body>
</html>"""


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
