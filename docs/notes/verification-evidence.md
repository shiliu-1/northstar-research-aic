# Verification Evidence

## Automated tests

Command:

```bash
python -m unittest discover -s tests -v
```

Observed result:

```text
Ran 14 tests
OK
```

Covered checks:

- valid CSV evidence passes all deterministic gates
- invalid gross profit is rejected
- PDF source-table extraction returns the expected rows and provenance
- financial metrics reconcile to source values
- the complete workflow produces HTML/PDF and awaits approval
- explicit human approval changes the run to `delivered`
- an interrupted run resumes from a verified checkpoint
- an intentional critic failure triggers repair and a passing second review
- Evo feedback produces a candidate, runs tests, and records human adoption
- Critic numeric checks accept equivalent formatting such as `14.39%` and `14.4%`
- runtime code contains no home-directory, `.codex/auth.json`, or `C:\Users` dependency
- recorded model responses replay identically without a credential
- common financial-statement column aliases extract from generic text PDF tables
- both Markdown files embed decodable PNG bytes directly and retain Mermaid fallbacks
- `docs/diagrams.html` embeds both PNG diagrams without external file requests
- the published GitHub repository URL and remote tracking are recorded in `README.md`

## Baseline delivery

`output/runs/demo-baseline/` contains:

- `brief.html`
- `brief.pdf`
- `metrics-chart.png`
- `delivery-manifest.json`
- `audit/` evidence, checks, metrics, draft, critic review, and approval

The manifest records `status=delivered`, the explicit approver, approval time,
artifact hashes, checks, and model-runtime evidence.

## Live model demonstration

`output/runs/model-live-demo/` records:

- Report Agent provider `deepseek-local`
- Critic Agent provider `deepseek-local`
- model `deepseek-flash`
- successful finish reason for both calls
- prompt and response hashes
- token usage and reasoning-token details in the JSON audit
- final narrative generation mode `model`
- six model-written paragraphs rather than template fallback

The API key is supplied through `DEEPSEEK_API_KEY` and is never copied into the
repository, outputs, manifests, or logs. No personal directory is read.

## Critic repair demonstration

`output/runs/repair-demo/` records:

- first draft with an intentionally missing source
- `repair_requested` event
- repaired second draft
- independent critic verdict `pass`
- human approval and final delivery

## Recorded-model replay demonstration

`output/runs/replay-demo/` is a credential-free run that replays the exact
Report/Critic text recorded from `model-live-demo`. Verification confirmed:

- all six report paragraphs are identical to the recorded live-model run;
- generation mode remains `model`;
- both runtime entries report status `ok` from `replay:model-live-demo`;
- the full deterministic gates, Critic, approval, renderer, and delivery still run.

## PDF evidence demonstration

`output/runs/pdf-evidence-demo/` records:

- source format `pdf`
- `pdfplumber_table_extraction`
- four extracted periods
- preserved source IDs
- deterministic checks, critic review, approval, and final delivery

## Recovery evidence

`output/runs/recovery-demo/` records:

- `run_interrupted` after `collect_evidence`
- `state_loaded` on resume
- verified checkpoint reuse
- `awaiting_human_approval`
- approval event and `run_delivered`

## Evo evidence

`docs/notes/evolution-adoptions.json` and `output/evolution/` retain:

- linked customer feedback
- candidate affected components
- fixed test command and full evaluation log
- supported/unsupported decision
- human adoption approval
- rollback statement

## Web demonstration

The local server supports:

- `GET /` for the standalone frontend
- `POST /api/run` to start CSV/PDF runs
- status polling
- `POST /api/approve/<run-id>` for the human approval gate
- `POST /api/evolution/<run-id>` for an Evo proposal
- download links for HTML, PDF, chart, and manifest

The final UI verification checked that:

- the task contract, workflow progress, metrics, model status, critic, and approval render as readable cards
- no raw JSON or `<pre>` output is injected into the page
- approval changes the status from `awaiting_approval` to `delivered`
- the report changes from a locked preview to released links after approval

URL: `http://127.0.0.1:8765`
