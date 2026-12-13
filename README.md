# Northstar Research

Northstar Research is a prototype AI-native research company. Its product,
**Evidence Brief**, turns structured company financials into an auditable,
investment-research brief with explicit calculations, source identifiers,
independent review, recovery state, and reproducible HTML/PDF outputs.

This is a classroom prototype. It does not provide investment advice and does
not make capital-allocation decisions.

## Student

- Name: ws
- Course: AI Coding in Finance, Fall 2026

## Customer and product

The customer is an investment analyst or small research team that needs a
fast first-pass earnings brief without giving up traceability. The analyst
selects a structured financial dataset; the workflow extracts evidence,
computes the metrics, drafts an evidence-bound narrative, runs an independent
critic, and writes one HTML and one PDF deliverable.

The human owner approves the assumptions and final research posture. Deterministic
code owns arithmetic, validation, state transitions, retries, and artifact hashes.

See [docs/company-product-brief.md](docs/company-product-brief.md) and
[docs/architecture.md](docs/architecture.md) for the product and system design.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv
```

Outputs are written under `output/runs/<run-id>/`. Open `brief.html` for the
interactive brief or `brief.pdf` for the report.

To launch the small demonstration interface:

```bash
python src/demo_server.py
```

Then open <http://127.0.0.1:8765>.

## Optional model provider

The workflow runs in deterministic demonstration mode without credentials.
To add real language-model drafting and critique, set:

```text
NORTHSTAR_PROVIDER=openai-compatible
OPENAI_API_KEY=<set locally; never commit>
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=<your supported text model>
```

The provider interface is intentionally replaceable; the deterministic checks
remain authoritative even when a model is enabled.

## Recovery demonstration

Create a run that stops after evidence collection:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --fail-after collect_evidence
```

Resume the same project:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --resume
```

The state store keeps completed checkpoints in `.state/runs/`, and the CLI
reuses verified artifacts when resuming.

## Main files

```text
AGENTS.md                         Project conventions
data/raw/sample_aurora.csv        Synthetic demonstration financials
data/raw/sample_aurora_meta.json  Units, dates, and source provenance
src/northstar/                    Agent workflow and deterministic code
src/run_workflow.py               CLI entry point
src/demo_server.py                Local demonstration interface
frontend/index.html               Visible browser control panel
skills/earnings-brief/            Reusable earnings-brief playbook
prompts/                          Role-specific agent prompts
tests/                            Unit and recovery tests
docs/                             Product brief and architecture
output/                           Generated briefs and audit records
```

## Verification

```bash
python -m unittest discover -s tests -v
```

## Package the submission

The packaging helper includes `.git/`, `.state/`, `.logs/`, generated reports,
tests, and documentation while excluding caches, virtual environments, temporary
files, and credentials:

```bash
python src/package_submission.py \
  --student-id <student-id> \
  --output ../<student-id>-aic.zip
```

## Repository

Local prototype repository. A GitHub URL can be added after the owner creates
and pushes a remote repository.

## Limitations

- The bundled dataset is synthetic and labeled as such.
- The deterministic provider emits a constrained template narrative; an
  external model can improve prose but never replaces the Python gates.
- The prototype demonstrates a research workflow, not a production trading,
  valuation, or investment-advice system.
