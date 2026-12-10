# Verification Evidence

## Automated tests

Command:

```bash
python -m unittest discover -s tests -v
```

Observed result:

```text
Ran 5 tests
OK
```

Covered checks:

- the bundled synthetic dataset passes all required gates
- gross profit greater than revenue is rejected
- revenue growth, free cash flow, and latest source ID reconcile
- the complete workflow produces HTML and PDF outputs
- the critic passes the accepted draft
- an interrupted run resumes from a verified checkpoint and reaches delivery

## Baseline delivery

Run:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id demo-baseline
```

Verified outputs:

- `output/runs/demo-baseline/brief.html`
- `output/runs/demo-baseline/brief.pdf`
- `output/runs/demo-baseline/metrics-chart.png`
- `output/runs/demo-baseline/delivery-manifest.json`

PDF verification:

- A4 page size
- two pages
- one chart image on page 1
- text extraction includes the evidence table, research interpretation, critic result,
  limitations, source IDs, and page footer

Critic result:

```json
{
  "critical_count": 0,
  "findings": [],
  "verdict": "pass"
}
```

## Recovery evidence

The first command intentionally stops after `collect_evidence`:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --fail-after collect_evidence
```

Observed status: `interrupted`, exit code `75`.

The second command resumes the same project:

```bash
python src/run_workflow.py \
  --company "Aurora Semiconductor" \
  --ticker AURA \
  --input data/raw/sample_aurora.csv \
  --run-id recovery-demo \
  --resume
```

Observed status: `delivered`.

The durable state record contains:

- `run_interrupted` after `collect_evidence`
- `state_loaded` on resume
- subsequent analysis, report, critic, render, and verification checkpoints
- `run_delivered`

## Web demonstration

The local server was started and tested:

- `GET /` returned HTTP 200
- `POST /api/run` started a run
- polling reported `delivered`
- the generated HTML result downloaded over the local server with HTTP 200

Start command:

```bash
python src/demo_server.py
```

URL: `http://127.0.0.1:8765`
