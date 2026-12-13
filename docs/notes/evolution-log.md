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

The delivered baseline was linked to reviewer feedback requesting that model
provider status and fallback reasons be visible in the delivery manifest.

The candidate affected `src/northstar/provider.py` and the manifest. The fixed
eight-test suite completed successfully, and the proposal was explicitly
adopted by `ws`. Evidence is retained in:

- `output/evolution/20261213-055247-caa7d6/proposal.json`
- `output/evolution/20261213-055247-caa7d6/evaluation.log`
- `docs/notes/evolution-adoptions.json`

The rollback path is to revert the candidate commit and retain the prior active
version.

## Rollback

The repository history retains the pre-fix implementation. A future regression
can be compared against the test suite and the previous Git revision without
rewriting history.
