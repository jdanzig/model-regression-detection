"""CLI for the regression gate.

  python -m app.cli baseline                 # record baseline from the main prompt (v1)
  python -m app.cli gate [--scorecard PATH]   # evaluate the ACTIVE prompt vs baseline; exit 1 on regression
  python -m app.cli judge-validate            # measure the LLM judge against human labels

The gate evaluates whatever prompt is active (prompts.ACTIVE, or REGRESSION_PROMPT). A PR that
edits the prompt to v2 makes `gate` see the regressed config; that's what CI runs.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .evaluate import evaluate
from .gate import run_gate
from .prompts import active_prompt
from .scorecard import render
from .scorers import get_judge, validate_judge

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE_PATH = os.path.join(HERE, "eval", "baseline.json")
LABELS_PATH = os.path.join(HERE, "eval", "judge_labels.json")


def _has_key() -> bool:
    k = os.getenv("ANTHROPIC_API_KEY", "")
    return bool(k) and k != "sk-ant-..."


def cmd_baseline(args) -> int:
    if not _has_key():
        print("ANTHROPIC_API_KEY not set — the baseline needs real model calls.", file=sys.stderr)
        return 2
    report = evaluate(version=args.version)
    with open(BASELINE_PATH, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=1)
    print(f"baseline recorded from prompt '{report.version}': overall={report.overall:.3f} "
          f"by_category={ {k: round(v, 2) for k, v in report.by_category.items()} }")
    return 0


def _load_validation() -> dict | None:
    if not os.path.exists(LABELS_PATH):
        return None
    judge = get_judge()
    if judge is None:
        return None
    with open(LABELS_PATH, encoding="utf-8") as f:
        labeled = json.load(f)["labels"]
    return validate_judge(judge, labeled)


def cmd_gate(args) -> int:
    # Graceful skip: with no API key (e.g. a public repo whose owner hasn't configured the
    # ANTHROPIC_API_KEY secret) the gate can't run real model calls. Skip cleanly and PASS
    # rather than error, so CI shows an intentional skip instead of a confusing red.
    if not _has_key():
        msg = ("## Model Regression Gate — ⏭️ skipped\n\n"
               "No `ANTHROPIC_API_KEY` configured, so the gate (which makes real model calls) "
               "did not run. Add the key as a repo secret to enable it, or run `make gate` "
               "locally with a key in `.env`.")
        print(msg)
        if args.scorecard:
            with open(args.scorecard, "w", encoding="utf-8") as f:
                f.write(msg)
        return 0
    if not os.path.exists(BASELINE_PATH):
        print("no baseline found — run `baseline` first", file=sys.stderr)
        return 2
    with open(BASELINE_PATH, encoding="utf-8") as f:
        baseline = json.load(f)

    candidate = evaluate(version=args.candidate)   # None -> active prompt
    verdict = run_gate(baseline, candidate)
    validation = _load_validation() if args.validate_judge else None
    card = render(baseline, candidate, verdict, validation)
    print(card)
    if args.scorecard:
        with open(args.scorecard, "w", encoding="utf-8") as f:
            f.write(card)
    return 0 if verdict.passed else 1


def cmd_judge_validate(args) -> int:
    judge = get_judge()
    if judge is None:
        print("ANTHROPIC_API_KEY required", file=sys.stderr)
        return 2
    with open(LABELS_PATH, encoding="utf-8") as f:
        labeled = json.load(f)["labels"]
    v = validate_judge(judge, labeled)
    print(f"judge validation vs {v['n']} human labels "
          f"(model={judge.model}):")
    print(f"  pass/fail agreement: {v['binary_agreement']:.0%}")
    print(f"  mean absolute error: {v['mean_abs_error']:.3f}")
    for r in v["rows"]:
        flag = "" if abs(r["human"] - r["judge"]) <= 0.34 else "   <-- disagreement"
        print(f"    {r['id']:<18} human={r['human']:.2f}  judge={r['judge']:.2f}{flag}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="regression-gate")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("baseline", help="record baseline scores from the main prompt")
    b.add_argument("--version", default="v1")
    b.set_defaults(func=cmd_baseline)

    g = sub.add_parser("gate", help="gate the active/candidate prompt against the baseline")
    g.add_argument("--candidate", default=None, help="prompt version to test (default: active)")
    g.add_argument("--scorecard", default=None)
    g.add_argument("--validate-judge", action="store_true",
                   help="include judge-vs-human agreement in the scorecard")
    g.set_defaults(func=cmd_gate)

    j = sub.add_parser("judge-validate", help="measure the LLM judge against human labels")
    j.set_defaults(func=cmd_judge_validate)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
