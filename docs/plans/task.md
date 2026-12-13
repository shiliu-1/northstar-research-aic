# Northstar Research Final Project Plan

## Objective

Build a working prototype of an AI-native research company that produces an
auditable earnings brief from structured financial data.

## Scope

- One deterministic evidence ingestion stage
- Financial calculations and hard validation gates
- A replayable multi-role agent pipeline
- Independent critic review before delivery
- Explicit human approval before final delivery
- Durable run state with interruption and resume
- A visible critic-failure and repair loop
- Controlled Evo feedback, evaluation, adoption, and rollback
- HTML and PDF outputs
- Small browser demonstration interface
- CSV and source-table PDF evidence ingestion
- At least one successful live model-backed Report/Critic run with runtime evidence
- Git history showing design, implementation, tests, recovery, and fixes

## Customer

An investment analyst who needs a fast first-pass earnings brief whose claims
can be traced back to supplied data.

## Product acceptance criteria

1. Every displayed metric is calculated from the selected dataset.
2. Every dataset row has a source identifier.
3. Invalid arithmetic, dates, units, or missing source IDs block delivery.
4. An independent critic reviews the draft after deterministic checks.
5. A stopped run can resume without losing verified evidence.
6. HTML and PDF outputs are generated together with an audit manifest.
7. The report distinguishes facts, calculations, interpretation, and limits.
8. Human approval remains required for research posture and external use.
9. The delivery manifest records provider, model, finish reason, prompt/response hashes, and approval.
10. A critic failure produces an auditable repair loop before approval.
11. PDF evidence extraction preserves page/table/row provenance.
12. Evo candidates require passing tests and human adoption before becoming active.

## Human-owned decisions

- Company and product positioning
- Evaluation rubric
- Whether a real model provider is enabled
- Acceptance of limitations
- Final use of the research output

## Non-goals

- Real-time market-data integration
- Automated trading
- Investment recommendations
- Production authentication or multi-tenant deployment
