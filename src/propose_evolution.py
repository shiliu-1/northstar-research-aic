from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.evolution import adopt, evaluate, propose
from northstar.models import ValidationBlocked


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run a controlled customer-feedback evolution round."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    propose_parser = subparsers.add_parser("propose")
    propose_parser.add_argument("--run-id", required=True)
    propose_parser.add_argument("--feedback", required=True)

    evaluate_parser = subparsers.add_parser("evaluate")
    evaluate_parser.add_argument("--proposal-id", required=True)

    adopt_parser = subparsers.add_parser("adopt")
    adopt_parser.add_argument("--proposal-id", required=True)
    adopt_parser.add_argument("--approved-by", required=True)

    args = parser.parse_args()
    try:
        if args.command == "propose":
            result = propose(ROOT, args.run_id, args.feedback)
        elif args.command == "evaluate":
            result = evaluate(ROOT, args.proposal_id)
        else:
            result = adopt(ROOT, args.proposal_id, args.approved_by)
    except (FileNotFoundError, ValidationBlocked) as exc:
        print(json.dumps({"status": "blocked", "message": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
