# Evolution Log

## Observation

During the first end-to-end test, the independent critic found one repeated
critical issue: the report draft did not disclose that the demonstration dataset
was synthetic.

## Diagnosis

The limitation existed in the evidence packet but was missing from the drafted
narrative. This was a report-template issue rather than a data or calculation
error.

## Candidate change

Revise the Report Agent's first paragraph to state that the data is synthetic.
Keep all deterministic metric checks and the critic gate unchanged.

## Evaluation

The full test suite was rerun from a clean temporary state:

```text
Ran 5 tests
OK
```

The regression test confirmed that a critic-passing draft contains the synthetic
dataset disclosure while preserving the checked source ID and numeric claims.

## Adoption

The corrected report template is active. The baseline run records a reviewer
verdict of `pass` with zero findings.

## Controlled feedback adoption

The delivered baseline was linked to reviewer feedback requesting that the raw
data-style control page be replaced with a task-centered interface containing
the task contract, readable Agent progress, checked metrics, critic results,
and the human approval gate. The feedback also requested a regression test for
equivalent numeric formatting such as `14.39%` and `14.4%`.

The candidate affected `frontend/index.html`, `src/demo_server.py`,
`src/northstar/agents.py`, `tests/test_agents.py`,
`tests/test_portability.py`, and `tests/test_docs.py`. The fixed thirteen-test suite
completed successfully, and the proposal was explicitly adopted by `ws`.
Evidence is retained in:

- `output/evolution/20261217-051506-a341f5/proposal.json`
- `output/evolution/20261217-051506-a341f5/evaluation.log`
- `docs/notes/evolution-adoptions.json`

The rollback path is to revert the candidate commit and retain the prior active
version.

## Rollback

The repository history retains the pre-fix implementation. A future regression
can be compared against the test suite and the previous Git revision without
rewriting history.
