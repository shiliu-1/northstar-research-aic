# Northstar Research: Team, Workflow, and Harness

![Workflow diagram](workflow.svg)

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

## Roles

| Role | Inputs | Outputs | Tools / knowledge | Permissions |
|---|---|---|---|---|
| Orchestrator | Customer request, dataset, run state | Dispatch decisions, checkpoints, final manifest | Python workflow controller, state store | Advance stages, retry within budget, stop |
| Evidence Agent | Raw CSV and metadata | Normalized rows, source map, evidence packet | CSV parser, provenance rules | Read inputs; write evidence artifact |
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

## Human approval

The human retains:

- company and product definition
- interpretation policy and acceptance rubric
- model-provider selection
- approval of material limitations
- final decision to use or distribute the brief

The prototype cannot execute trades, approve credit, or claim that a security is
a buy or sell.
