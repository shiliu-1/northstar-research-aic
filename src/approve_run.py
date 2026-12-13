from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.models import ValidationBlocked
from northstar.workflow import approve_run


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Approve a technically verified Northstar brief for delivery."
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--approved-by", default="Human Owner")
    parser.add_argument("--notes", default="Approved for prototype delivery.")
    args = parser.parse_args()
    try:
        result = approve_run(ROOT, args.run_id, args.approved_by, args.notes)
    except (FileNotFoundError, ValidationBlocked) as exc:
        print(json.dumps({"run_id": args.run_id, "status": "blocked", "message": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
