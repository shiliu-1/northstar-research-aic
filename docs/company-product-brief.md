# Northstar Research: Company and Product Brief

## Company

**Northstar Research** is a prototype AI-native financial research company.
It is designed as a small, auditable research desk rather than a general-purpose
chat assistant. The company's operating model combines specialist language-model
roles with deterministic software controls.

## Customer

The initial customer is an equity-research analyst, investment-team associate,
or boutique advisory team that needs a repeatable first-pass earnings brief.
The customer has structured period-level financial data and needs a concise,
source-linked interpretation before spending analyst time on deeper work.

## Problem

Fast AI-generated summaries often obscure where numbers came from, silently mix
units or periods, and self-approve their own conclusions. Analysts then spend
more time rechecking the draft than producing it. Northstar Research addresses
this by treating provenance and review as part of the product rather than
post-processing.

## Product: Evidence Brief

Input:

- Company and ticker
- A structured CSV, text source-table PDF, or scanned table PDF of annual or interim financial metrics
- A metadata file defining units, currency, period basis, as-of date, and source IDs

Output:

- HTML research brief
- PDF research brief
- Reproducible metrics table
- Metrics chart
- Critic review record
- Delivery and audit manifest

The brief separates:

1. supplied evidence
2. deterministic calculations
3. bounded interpretation
4. limitations and human approval requirements

## Why it is useful

- The analyst can verify each claim against a source ID.
- Invalid datasets fail before prose is generated.
- The critic is structurally separated from the report writer.
- A run can resume after interruption instead of losing work.
- The same workflow can be rerun on a new dataset without changing the procedure.

## Quality evaluation

| Criterion | Target |
|---|---|
| Traceability | 100% of source-dependent claims cite a row-level source ID |
| OCR provenance | Scanned tables record engine, page, row, confidence, and bounding box |
| Reproducibility | A run manifest records input hashes, code version, checks, and outputs |
| Numerical integrity | All metrics recompute exactly from the checked table |
| Independent review | Critic review contains zero unresolved critical findings |
| Recovery | A failed run resumes from the last verified checkpoint |
| Transparency | Facts, calculations, interpretations, and limits are separately labeled |
| Approval | No brief becomes `delivered` without an explicit Human Owner decision; rejection must return the full downstream review chain |
| Agent audit | Provider, model, status, prompt hash, response hash, and finish reason are recorded |

## Human owner

The owner sets the product scope, approves assumptions, may enable an external
model provider, and decides whether the output is suitable for external use.
The system never makes a capital-allocation or trading decision.
