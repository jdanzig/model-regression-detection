"""CLI: build a baseline, or gate a candidate against it (exit 1 on regression).

  python -m app.cli baseline --version v1
  python -m app.cli gate     --candidate v2   [--scorecard scorecard.md]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .evaluate import evaluate
from .gate import run_gate
from .scorecard import render

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE_PATH = os.path.join(HERE, "eval", "baseline.json")


def cmd_baseline(args) -> int:
    report = evaluate(args.version, use_judge=args.judge)
    with open(BASELINE_PATH, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2)
    print(f"baseline written from '{args.version}': overall={report.overall:.3f} "
          f"by_category={ {k: round(v, 2) for k, v in report.by_category.items()} }")
    return 0


def cmd_gate(args) -> int:
    if not os.path.exists(BASELINE_PATH):
        print("no baseline found — run `baseline` first", file=sys.stderr)
        return 2
    with open(BASELINE_PATH, encoding="utf-8") as f:
        baseline = json.load(f)

    candidate = evaluate(args.candidate, use_judge=args.judge)
    verdict = run_gate(baseline, candidate)
    card = render(baseline, candidate, verdict)
    print(card)

    if args.scorecard:
        with open(args.scorecard, "w", encoding="utf-8") as f:
            f.write(card)

    return 0 if verdict.passed else 1


def main() -> int:
    p = argparse.ArgumentParser(prog="regression-gate")
    p.add_argument("--judge", action="store_true", help="use the LLM judge (needs ANTHROPIC_API_KEY)")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("baseline", help="record baseline scores")
    b.add_argument("--version", default="v1")
    b.set_defaults(func=cmd_baseline)

    g = sub.add_parser("gate", help="gate a candidate against the baseline")
    g.add_argument("--candidate", default=os.getenv("REGRESSION_CANDIDATE", "v2"))
    g.add_argument("--scorecard", default=None, help="write the markdown scorecard to this path")
    g.set_defaults(func=cmd_gate)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
