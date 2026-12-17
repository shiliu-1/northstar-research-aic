# Northstar Research: Team, Workflow, and Harness

![Workflow diagram](workflow.png)

If your Markdown viewer does not render local images, open `workflow.svg`
directly or use the text fallback:

```mermaid
flowchart LR
  H[Human Owner] --> O[Orchestrator]
  O --> E[Evidence Agent]
  E --> G1[Python Evidence Gate]
  G1 --> A[Analysis Agent]
  A --> G2[Python Metric Gate]
  G2 --> R[Report Agent]
  R --> C[Critic Agent]
  C -- pass --> V[Verification Gate]
  C -- repair, max 2 --> R
  V --> P[awaiting_approval]
  P --> H
  H -- approval.json --> D[delivered HTML / PDF]
```

The standalone response to FinalProject requirement 2 is
[agent-team-design.md](agent-team-design.md), with the annotated diagram
[team-workflow-annotated.svg](team-workflow-annotated.svg).

## Operating principle

The design follows the course's `Agent = Model + Harness` model. Models propose
analysis and prose. The orchestrator, Python calculations, state store, checks,
and critic gate control whether work advances.

The prototype composes:

- **Pipeline** for the fixed evidence -> analysis -> draft -> review -> delivery stages.
- **Evaluator-Optimizer** for the writer/critic separation and bounded repair.
- **Parallel** validation checks for schema, arithmetic, provenance, and delivery.
- **Delegation** from the orchestrator to bounded role agents; ownership never
  transfers away from the controller.
- **Evaluator-Optimizer** includes an intentional repair fixture proving that a
  failed critic review causes a complete report redraft before the gate reopens.
- **Evo** treats customer feedback as evidence, generates a bounded candidate,
  runs fixed tests, and requires human approval before adoption or rollback.

## Roles

| Role | Inputs | Outputs | Tools / knowledge | Permissions |
|---|---|---|---|---|
| Orchestrator | Customer request, dataset, run state | Dispatch decisions, checkpoints, final manifest | Python workflow controller, state store | Advance stages, retry within budget, stop |
| Evidence Agent | Raw CSV/PDF and metadata | Normalized rows, source map, extraction log, evidence packet | CSV parser, pdfplumber table extractor, provenance rules | Read inputs; write evidence artifact |
| Analysis Agent | Evidence packet | Revenue growth, margins, cash conversion, leverage, EPS | Python arithmetic library | Read evidence; write metrics artifact |
| Report Agent | Metrics, evidence, critic findings | Draft narrative and report structure | Report prompt, earnings-brief skill | Write draft only |
| Critic Agent | Draft, evidence, metrics, checks | Findings, severity, acceptance verdict | Independent review prompt and Python checks | Block delivery; cannot rewrite the draft |
| Renderer Agent | Accepted draft and checked metrics | HTML, PDF, chart, delivery manifest | Report renderer, chart module | Write final output folder |
| Human Owner | Product rules, assumptions, output | Scope approval and final-use decision | Domain judgment | Approve product rules and external use |

## Deterministic controls

Python owns:

- schema and numeric parsing
- unique and ordered periods
- non-empty source IDs
- accounting identities such as `FCF = operating cash flow - capex`
- revenue growth and margin calculations
- input and artifact hashes
- checkpoint ordering and resume eligibility
- retry and round limits
- the `awaiting_approval` to `delivered` transition
- the final delivery gate

Markdown prompts and skills guide language-model behavior, but they cannot
override a failed Python check.

## State and recovery

Project state is stored under `.state/runs/<run-id>/state.json`. Each completed
stage records:

- role and stage name
- status and timestamp
- artifact paths and SHA-256 hashes
- findings and decisions

On recovery, the orchestrator loads the state, verifies completed artifacts,
and resumes from the first incomplete stage. Raw inputs are never modified.

The human approval gate is a real workflow stage. Technical checks can only
produce `awaiting_approval`; `approve_run.py` records the owner, timestamp,
scope, and notes before final delivery is written.

## Multi-format evidence

The Evidence Agent accepts:

- structured CSV with explicit row-level source IDs
- a PDF containing a labeled `NORTHSTAR SOURCE TABLE`

For PDF input, `pdfplumber` extracts table rows and records page/table/row
provenance. Missing source IDs receive deterministic page-based identifiers.

## Model runtime evidence

The provider layer supports deterministic offline mode, DeepSeek API, and
OpenAI-compatible API modes. Credentials come only from standard environment
variables; no personal directory is read. Each model call records:

- provider and model
- success/failure status and warning
- prompt SHA-256 and response SHA-256
- finish reason and token/reasoning usage

The live model demo uses DeepSeek for both Report and Critic roles. The key is
read from `DEEPSEEK_API_KEY` and is never copied into project artifacts.

## Human approval

The human retains:

- company and product definition
- interpretation policy and acceptance rubric
- model-provider selection
- approval of material limitations
- final decision to use or distribute the brief

The prototype cannot execute trades, approve credit, or claim that a security is
a buy or sell.

## Evolution

The Evo loop does not edit the system automatically. It captures customer
feedback, creates a candidate proposal with affected components and rollback,
runs the fixed test suite, and records explicit human adoption. This keeps
system improvement auditable and reversible.
