# Northstar Research

Northstar Research is a working prototype of an AI-native research company.
Its product, **Evidence Brief**, turns structured financial data or a source-table
PDF into an auditable investment-research brief with deterministic calculations,
row-level source citations, independent Agent review, durable state, a human
approval gate, and reproducible HTML/PDF outputs.

This is a classroom prototype. It does not provide investment advice and does
not make capital-allocation decisions.

## Student

- Name: ws
- Course: AI Coding in Finance, Fall 2026

## Customer and product

The customer is an investment analyst or small research team that needs a fast
first-pass earnings brief whose claims remain traceable. The analyst selects a
CSV or source-table PDF; the workflow extracts evidence, computes metrics,
writes a report, runs an independent critic, waits for human approval, and then
releases HTML and PDF.

See [docs/company-product-brief.md](docs/company-product-brief.md) and
[docs/architecture.md](docs/architecture.md).
The complete final-project and TA-QA checklist is mapped to concrete files in
[docs/requirements-traceability.md](docs/requirements-traceability.md).

For FinalProject requirement 2, start with
[docs/agent-team-design.md](docs/agent-team-design.md) and the dedicated
annotated diagram
[docs/team-workflow-annotated.png](docs/team-workflow-annotated.png).

## Viewing the diagrams

`docs/architecture.md` and `docs/agent-team-design.md` embed the PNG bytes
directly in each Markdown file, so no relative image lookup is required.
For the most reliable display, double-click [docs/diagrams.html](docs/diagrams.html)
or open the PNG/SVG files directly. Every diagram Markdown file also includes
a Mermaid text fallback.

## Core workflow

```text
Evidence -> Python gates -> Analysis -> Report Agent -> Critic Agent
         -> ready for approval -> Human approval -> final delivery
```

Every completed stage is checkpointed with artifact hashes. A resumed run
validates those hashes before retaining prior work.

## Quick start

Use Python 3.12 for the most reproducible setup.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt

python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id my-demo \
  --provider deterministic

python src/approve_run.py \
  --run-id my-demo \
  --approved-by "Your Name" \
  --notes "Approved after checks and review."
```

The first command stops at `awaiting_approval`; it does not mark the product as
delivered until the human approval command succeeds.

Generated results are written under `output/runs/<run-id>/`.

## Demonstration interface

```bash
python src/demo_server.py
```

Open <http://127.0.0.1:8765>. The standalone page is
[`frontend/index.html`](frontend/index.html).

The interface supports:

- CSV or PDF evidence input
- deterministic offline mode, DeepSeek API, or OpenAI-compatible provider
- recorded-model replay for reproducible review without credentials
- an explicit task contract stating evidence scope and prohibited actions
- readable Agent progress, checked metrics, Critic results, and approval state
- an intentional critic-failure/repair demonstration
- the human approval button
- customer feedback submission for the Evo stage
- HTML/PDF/audit-download links

Raw JSON is never printed into the page. Technical details remain available in
the downloaded audit files.

## Model providers

### Deterministic

No credential is required. Agent roles still use separate prompts and
contexts, while Python remains authoritative.

### DeepSeek API

Set `DEEPSEEK_API_KEY` locally, then choose `--provider deepseek-api`:

```bash
export DEEPSEEK_API_KEY="<set locally; never commit>"

python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id model-live-demo \
  --provider deepseek-api
```

The provider reads only the standard environment variable. No home directory,
Codex credential, Kimi credential, or other personal folder is accessed. A
missing key safely falls back to deterministic mode with an explicit warning.

### Recorded model replay

`--provider replay --replay-run model-live-demo` replays the model's recorded
Report and Critic responses. It needs no API key and produces the same narrative
while still running every deterministic gate, citation check, approval step, and
renderer.

### OpenAI-compatible

Set `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL` locally, then use
`--provider openai-compatible`.

Every model call records provider, model, status, prompt hash, response hash,
finish reason, and usage metadata in the manifest. A live-model failure is
visible and falls back to the deterministic narrative rather than pretending
that the call succeeded.

The report contains a task contract, six-part interpretation, a detailed
fiscal-year performance table, cash-flow and leverage table, formulas,
Agent-runtime evidence, critic status, limitations, and the human approval
badge. Critic numeric checks compare values with tolerances rather than requiring
identical number formatting.

## Portability

- Default mode requires no network, API key, or personal directory.
- All recorded input, output, and state paths are project-relative.
- `src/demo_server.py` automatically selects the next free local port.
- `python src/demo_server.py` opens the correct localhost URL in the browser.
- Generated states, reports, and manifests never embed the author's home path.

## Human approval gate

Technical verification creates a manifest with status `awaiting_approval`.
`src/approve_run.py` writes the human decision, approver, timestamp, scope, and
notes before the final status becomes `delivered`.

## Recovery demonstration

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --fail-after collect_evidence

python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --resume

python src/approve_run.py \
  --run-id recovery-demo \
  --approved-by "Your Name"
```

## Critic repair demonstration

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id repair-demo \
  --repair-demo
```

The first draft intentionally omits required evidence. The Critic blocks it,
the Report Agent repairs the narrative, and a second review must pass.

## PDF evidence input

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora_source.pdf \
  --metadata data/raw/sample_aurora_meta.json \
  --run-id pdf-evidence-demo
```

`pdfplumber` extracts canonical financial tables and common aliases such as
`Revenue / Net sales`, `Operating income / Income from operations`, and
`Capex / Capital expenditures`. Extracted rows retain source IDs, and fallback
page/table/row provenance is generated when an input table lacks a source
column. Image-only scans and arbitrary visual layouts are rejected with a clear
message rather than guessed.

## Evo feedback loop

```bash
python src/propose_evolution.py propose \
  --run-id model-live-demo \
  --feedback "Describe one concrete customer-visible issue."

python src/propose_evolution.py evaluate \
  --proposal-id <proposal-id>

python src/propose_evolution.py adopt \
  --proposal-id <proposal-id> \
  --approved-by "Your Name"
```

The evaluated proposal, full test log, adoption record, and rollback statement
are retained under `output/evolution/`.

## Main files

```text
AGENTS.md                            Project conventions
data/raw/sample_aurora.csv           Synthetic financial CSV
data/raw/sample_aurora_source.pdf    Source-table PDF demonstration
src/northstar/workflow.py            Orchestrator, recovery, approval gate
src/northstar/agents.py              Evidence, Analysis, Report, Critic roles
src/northstar/checks.py              Deterministic validation and metrics
src/northstar/pdf_extraction.py      PDF table extraction
src/northstar/evolution.py           Candidate/test/adopt/rollback process
src/northstar/reporting.py           Charts, HTML, PDF, runtime evidence
src/demo_server.py                   Local API and frontend server
frontend/index.html                  Visible browser control panel
skills/earnings-brief/               Reusable earnings-brief playbook
prompts/                             Role-specific prompts
tests/                               Unit, recovery, repair, PDF, and Evo tests
output/runs/                         Deliverables and audit records
```

## Verification

```bash
python -m unittest discover -s tests -v
```

## Package the submission

```bash
python src/package_submission.py \
  --student-id <student-id> \
  --output ../<student-id>-aic.zip
```

The packaging helper includes `.git/`, `.state/`, `.logs/`, generated results,
tests, prompts, and documentation while excluding caches, temporary files,
virtual environments, and credentials.

## Repository

GitHub: <https://github.com/shiliu-1/northstar-research-aic>

The submission ZIP also contains the complete local `.git/` history, so a
reviewer can inspect every commit even without network access. Publishing and
credential-handling notes are in
[docs/github-publishing.md](docs/github-publishing.md).

## Limitations

- The bundled dataset is synthetic and explicitly labeled.
- Model output is non-deterministic; Python calculations and critic gates remain authoritative.
- The prototype is not a production trading, valuation, credit, or investment-advice system.
- Human approval is enforced for delivery, but the prototype does not provide production identity or signature infrastructure.

Production identity, tenant isolation, and hosting boundaries are documented in
[docs/notes/production-boundaries.md](docs/notes/production-boundaries.md).
