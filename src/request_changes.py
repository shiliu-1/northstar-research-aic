from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from northstar.workflow import request_changes, resume_after_changes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reject a pending Human Owner gate or resume after changes."
    )
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--rejected-by", default="Human Owner")
    parser.add_argument("--notes", default="")
    args = parser.parse_args()

    if args.resume:
        result = resume_after_changes(ROOT, args.run_id)
    else:
        result = request_changes(
            ROOT,
            args.run_id,
            args.rejected_by,
            args.notes,
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
