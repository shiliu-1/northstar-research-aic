# Prototype Evaluation Rubric

## Automated gates

The workflow fails closed when any of these checks fail:

- required columns are missing
- a required value is non-numeric
- periods are duplicated or not chronological
- source IDs are missing
- gross profit exceeds revenue
- operating income exceeds gross profit
- diluted shares are non-positive
- the free-cash-flow identity does not reconcile
- final HTML or PDF artifacts are absent or invalid

## Critic review

The critic checks:

- key numbers in the draft equal the checked metrics
- claims cite row-level source IDs
- interpretation remains within the supplied evidence
- limitations are explicit
- wording does not present the output as investment advice

Any critical finding blocks delivery. A repair may redraft the narrative, but a
failed deterministic check requires correcting the source data or code.

## Human review

The owner confirms:

- the product and customer framing
- the interpretation posture
- the limitations
- whether an external model provider was used
- whether the deliverable is fit for its intended use
