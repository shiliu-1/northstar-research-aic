from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import SimulatedInterruption, ValidationBlocked, WorkflowRequest
from northstar.provider import ReplayProvider, build_provider
from northstar.workflow import Workflow, create_run_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the Northstar Evidence Brief workflow.")
    parser.add_argument("--company", default="Aurora Semiconductor")
    parser.add_argument("--ticker", default="AURA")
    parser.add_argument("--input", default="data/raw/sample_aurora.csv")
    parser.add_argument("--metadata", default=None)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--provider",
        choices=[
            "deterministic",
            "deepseek-api",
            "replay",
            "openai-compatible",
        ],
        default="deterministic",
    )
    parser.add_argument("--repair-demo", action="store_true")
    parser.add_argument("--replay-run", default="data/recorded_model_transcript.json")
    parser.add_argument(
        "--task",
        default=(
            "Assess the revenue-growth, profitability, cash-flow, leverage, and diluted-EPS "
            "trajectory using only the supplied financial evidence. Do not fetch market data."
        ),
    )
    parser.add_argument(
        "--fail-after",
        choices=[
            "validate_request",
            "collect_evidence",
            "compute_metrics",
            "draft_report",
            "critic_review",
            "render_delivery",
        ],
        default=None,
        help="Stop after a stage to demonstrate recovery.",
    )
    args = parser.parse_args()

    input_path = (ROOT / args.input).resolve() if not Path(args.input).is_absolute() else Path(args.input)
    if args.metadata:
        metadata_path = (
            (ROOT / args.metadata).resolve()
            if not Path(args.metadata).is_absolute()
            else Path(args.metadata)
        )
    else:
        metadata_path = input_path.with_name(f"{input_path.stem}_meta.json")

    request = WorkflowRequest(
        company=args.company,
        ticker=args.ticker,
        input_path=input_path,
        meta_path=metadata_path,
        run_id=args.run_id or create_run_id(),
        resume=args.resume,
        provider_mode=args.provider,
        repair_demo=args.repair_demo,
        task_definition=args.task,
        replay_source_run=args.replay_run,
    )
    try:
        provider = (
            ReplayProvider(ROOT, args.replay_run)
            if args.provider == "replay"
            else build_provider(args.provider)
        )
        result = Workflow(
            request,
            ROOT,
            provider=provider,
        ).run(fail_after=args.fail_after, resume=args.resume)
    except SimulatedInterruption as exc:
        print(json.dumps({"run_id": request.run_id, "status": "interrupted", "message": str(exc)}, indent=2))
        return 75
    except ValidationBlocked as exc:
        print(json.dumps({"run_id": request.run_id, "status": "blocked", "message": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
