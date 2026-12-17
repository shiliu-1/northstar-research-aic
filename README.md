# Northstar Research

Northstar Research is a working prototype of an AI-native financial research
company. Its product, **Evidence Brief**, turns supplied structured financial
evidence into an auditable earnings brief through a recoverable multi-agent
workflow, deterministic financial controls, independent criticism, and a Human
Owner release gate.

This is a classroom prototype. It does not provide investment advice, a
valuation, a price target, or a trading recommendation.

## Student

- Name: ws
- Course: AI Coding in Finance, Fall 2026

## Company, customer, and product

Northstar Research serves an investment analyst or small research team that
needs a fast first-pass earnings brief whose claims remain traceable to source
rows. The customer supplies a company, ticker, structured financial evidence,
metadata, and a task contract.

The product returns:

- an institutional-style HTML research brief;
- a matching PDF brief;
- a reproducible metrics chart;
- checked calculations and row-level source citations;
- an independent Critic review;
- a complete run, handoff, model-runtime, approval, and artifact-hash audit.

Quality is judged by traceability, numerical integrity, independent review,
reproducibility, recovery from interruption, and explicit human approval.
Detailed product scope is in
[docs/company-product-brief.md](docs/company-product-brief.md).

## Architecture and long-running workflow

```text
Human Owner task contract
  -> Orchestrator compiles role/stage contracts and durable state
  -> Evidence Agent: CSV / text PDF / scanned-PDF OCR with provenance
  -> Gate 1: Python schema, period, accounting, and source checks
  -> Analysis Agent: deterministic metrics and accounting identities
  -> Report Agent: bounded six-part narrative using checked evidence
  -> Critic Agent: independent semantic and numeric review
       -> repair request, maximum two rounds, or block delivery
  -> Renderer Agent: HTML, PDF, chart, and manifest
  -> Verification Gate: artifacts, hashes, critic, and state checks
  -> awaiting_approval
       -> approve: finalize_delivery -> delivered
       -> reject: changes_requested -> revise -> full re-review
  -> customer feedback -> Evo candidate -> tests -> human adopt/rollback
```

The nine workflow stages are implemented in `src/northstar/workflow.py`.
Every stage emits a checkpoint with artifact hashes. A resumed run validates
those hashes and continues from the first incomplete stage.

### Agent team and separation of duties

| Role | Primary capability | Authority boundary |
|---|---|---|
| Human Owner | Defines scope, reviews evidence, approves or rejects | Only actor that can release final delivery |
| Orchestrator | Stage routing, budgets, checkpoints, recovery, handoff ledger | Cannot change financial facts or approve |
| Evidence Agent | CSV/PDF parsing, OCR fallback, normalization, provenance | Cannot calculate conclusions or draft prose |
| Analysis Agent | Python financial calculations and accounting checks | Can only operate on evidence that passed Gate 1 |
| Report Agent | Bounded narrative generation using a model, replay, or template | Cannot alter metrics, evidence, or approval state |
| Critic Agent | Independent adversarial review with numeric tolerance checks | Can block or request repair; cannot rewrite the draft |
| Renderer Agent | Deterministic HTML, PDF, and chart generation | Cannot alter facts, citations, or critic verdict |
| Verification Gate | Artifact, hash, critic, and release-prerequisite checks | Can block or await approval; cannot create approval |

The runtime role matrix is defined in `src/northstar/team.py`. Each run writes
`audit/team-contract.json` with every role's inputs, outputs, tools, skills,
knowledge sources, permissions, decision scope, and failure policy. The
Orchestrator also writes `audit/handoff-ledger.json` so every stage-to-stage
handoff records producer, consumer, acceptance gate, artifact hashes, and time.

The complete requirement-oriented explanation and annotated diagram are in
[docs/agent-team-design.md](docs/agent-team-design.md) and
[docs/architecture.md](docs/architecture.md).

### Agent decisions versus deterministic controls

Models propose language and criticism only. Python owns:

- schema and numeric validation;
- period order, accounting identities, and metric calculations;
- stage order, repair limits, checkpoint hashes, and recovery eligibility;
- independent Critic numeric checks;
- PDF/HTML/chart verification;
- the `awaiting_approval` to `delivered` transition;
- the `changes_requested` return loop and final release manifest.

Primary calculation code is in `src/northstar/checks.py`. Evidence parsing is
in `src/northstar/pdf_extraction.py`; optional OCR is in
`src/northstar/ocr.py`.

## Input support and OCR

Evidence Brief accepts:

- structured CSV with explicit row-level `source_id` values;
- text-based PDF tables with canonical or common aliased financial headers;
- line-based text PDF tables used as a deterministic fallback;
- image-only scanned PDFs through the optional OCR adapter.

The OCR path renders pages with PyMuPDF, recognizes text with RapidOCR, groups
tokens into rows, maps recognized headers to canonical columns, and records
page, row, confidence, and bounding-box provenance. A recognized table whose
mean confidence is below `0.70` is blocked for a clearer scan or Human Owner
review rather than silently accepted.

OCR dependencies are optional and are not required for the default offline
mode:

```bash
python -m pip install -r requirements-ocr.txt
```

The adapter boundary is intentionally isolated so a PaddleOCR
PP-StructureV3 or enterprise layout provider can be added without changing the
workflow, gates, or output schema.

## Human approval and return-for-revision

Technical verification can only produce `awaiting_approval`. The workflow cannot
mark a run `delivered` without an explicit Human Owner approval artifact.

```bash
python src/approve_run.py \
  --run-id final-aurora \
  --approved-by "Human Owner" \
  --notes "Reviewed evidence, critic findings, and limitations."
```

The Human Owner can instead return the report for revision with a required
reason:

```bash
python src/request_changes.py \
  --run-id final-aurora \
  --rejected-by "Human Owner" \
  --notes "Explain the net cash position and its limits more clearly."
```

That records `audit/rejection.json`, changes the state to `changes_requested`,
invalidates the draft and all downstream checkpoints, and equips the Report
Agent with structured findings. Re-submission runs the full downstream chain
again:

```bash
python src/request_changes.py --run-id final-aurora --resume
```

The report is returned to `awaiting_approval` only after the revised draft
passes the independent Critic, rendering, and verification gates again.

## Final delivered result

The clean deliverable contains one approved result:
[`output/runs/final-aurora/`](output/runs/final-aurora/).

- `brief.html` — released HTML research brief
- `brief.pdf` — released PDF research brief
- `metrics-chart.png` — reproducible metrics visualization
- `delivery-manifest.json` — status, approval, model runtime, checks, and hashes
- `audit/team-contract.json` — executable role contracts for the run
- `audit/handoff-ledger.json` — nine accepted stage handoffs
- `audit/request.json`, `evidence.json`, `check-results.json`, `metrics.json`,
  `draft.json`, `review.json`, and `approval.json`

The recorded model text is replayed from the verified live-model run, so the
professor can inspect genuine model-written report and critic content without
requiring an API key. Live DeepSeek and OpenAI-compatible modes remain
available when the evaluator supplies the corresponding environment variable.

## Installation and quick start

Python 3.12 is recommended.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

Run the deterministic offline workflow:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id my-demo \
  --provider deterministic
```

Approve only after reviewing the generated preview and audit:

```bash
python src/approve_run.py \
  --run-id my-demo \
  --approved-by "Your Name" \
  --notes "Approved after evidence and critic review."
```

Generated results are written to `output/runs/<run-id>/`.

## Demonstration interface

```bash
python src/demo_server.py
```

Open <http://127.0.0.1:8765>. The standalone page is
`frontend/index.html`.

The interface provides:

- explicit task-contract and evidence-scope inputs;
- CSV, text-PDF, and optional OCR-backed input selection;
- readable nine-stage progress and agent-role contracts;
- deterministic metric cards and released-report preview;
- independent Critic findings and model-runtime evidence;
- Human Owner approve, reject, and return-for-revision actions;
- artifact downloads and an Evo feedback-to-candidate loop.

Raw JSON is not printed into the page; technical details remain in audit files.

## Model providers

### Deterministic

No credential is required. Report and Critic still use separate prompts and
contexts while Python checks remain authoritative.

### DeepSeek API

Set `DEEPSEEK_API_KEY` only in the local environment, never in Git:

```bash
export DEEPSEEK_API_KEY="<set locally>"
python src/run_workflow.py --provider deepseek-api --run-id deepseek-run
```

### OpenAI-compatible API

Set `OPENAI_API_KEY`, optionally `OPENAI_BASE_URL`, and pass
`--provider openai-compatible`.

### Replay

Replay uses the verified live-model Report and Critic text stored in
`data/recorded_model_transcript.json`. It requires no credential while
retaining every deterministic gate and approval step.

## Verification

Run the complete suite:

```bash
python -m unittest discover -s tests -v
```

The suite covers:

- evidence validation and rejection of invalid accounting identities;
- deterministic calculations and metric reconciliation;
- text-PDF header aliases and scanned-PDF OCR provenance;
- end-to-end delivery and explicit Human Owner approval;
- interruption, hash-validated checkpoint recovery, and resume;
- Critic failure, bounded repair, and re-review;
- Human Owner change requests and full downstream re-verification;
- replay-provider reproducibility;
- Evo feedback, fixed evaluation, adoption, and rollback;
- portability without personal credential or home-directory dependencies;
- inline diagram integrity and standalone output checks.

GitHub Actions runs the same verification workflow from
`.github/workflows/tests.yml` on every push and pull request.

## Project structure

The repository follows the course `newproj` scaffold:

```text
northstar-research/
├── .github/workflows/       # automated verification
├── data/                    # raw inputs and metadata
├── docs/                    # product, architecture, and team design
├── frontend/                # task-centered demonstration interface
├── output/runs/final-aurora # the single final approved result
├── prompts/                 # Report and Critic role prompts
├── skills/                  # earnings-brief skill
├── src/                     # Python implementation (the code folder)
├── tests/                   # automated engineering verification
├── AGENTS.md                # project conventions
├── requirements.txt         # core runtime
├── requirements-ocr.txt     # optional OCR runtime
└── README.md
```

`src/` is the code directory used by the `newproj` skill; the TA's informal
"code folder" description maps to this directory.

## Repository

Public privacy-sanitized mirror:
<https://github.com/shiliu-1/northstar-research-aic>

The public mirror uses the alias `ws` and the GitHub account
`shiliu-1`'s dedicated noreply address. The submission ZIP includes the
complete local `.git/` history and the student identity required for grading.

## Scope and limitations

- The bundled data is synthetic and explicitly labeled.
- The system does not fetch market prices or peer data.
- Live model prose is non-deterministic; replay and deterministic modes make
  output review reproducible.
- OCR is included for structured scanned tables; arbitrary visual layouts or
  low-confidence scans are blocked instead of guessed.
- Production authentication, tenant isolation, e-signatures, and external
  distribution controls are outside the prototype scope.
