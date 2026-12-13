---
name: earnings-brief
description: Build an auditable earnings brief from a validated structured financial dataset, including deterministic calculations, a bounded narrative, critic review, and HTML/PDF delivery. Use for repeatable company-financial research where provenance, recovery, and review matter.
---

# Earnings Brief

Read the project's `docs/plans/task.md` before running. Treat the supplied
financial CSV and metadata as the only factual basis for the brief.

## Workflow

1. Validate the CSV or PDF evidence with `src/northstar/checks.py`. Stop on any error.
2. Preserve row-level source IDs and the metadata as-of date.
3. Recompute all metrics in Python; do not ask a language model to calculate them.
4. Draft a concise brief using only checked metrics and supplied evidence.
5. Run an independent critic pass. Resolve critical findings before delivery.
6. Render HTML and PDF together with the audit manifest.
7. Stop at `awaiting_approval`; only the Human Owner may approve final delivery.
8. Keep raw inputs unchanged and report limitations explicitly.

## Required distinctions

- Label supplied facts, deterministic calculations, interpretation, and limits separately.
- Do not convert missing values to zero.
- Do not add market prices, peer facts, forecasts, or citations not present in the input.
- Do not produce buy/sell advice or a capital-allocation decision.
- Do not mark a run delivered before the human approval artifact exists.

Read [references/review-rules.md](references/review-rules.md) before accepting a brief.
