"""Render a GitHub-flavored-markdown scorecard for the PR comment."""
from __future__ import annotations

from .evaluate import EvalReport
from .gate import GateVerdict


def _emoji(delta: float, protected: bool) -> str:
    if delta < (0 if protected else -0.05):
        return "🔴"
    if delta > 0.001:
        return "🟢"
    return "⚪"


def render(baseline: dict, candidate: EvalReport, verdict: GateVerdict) -> str:
    status = "✅ PASS — no regression" if verdict.passed else "❌ FAIL — regression detected"
    lines = [
        f"## Model Regression Report — {status}",
        "",
        f"Dataset `{candidate.dataset_version}` · candidate `{candidate.version}`",
        "",
        "| Category | Baseline | Candidate | Δ | |",
        "|---|---:|---:|---:|:--:|",
    ]
    from .gate import PROTECTED_CATEGORIES
    for cat in sorted(candidate.by_category):
        base = baseline["by_category"].get(cat, 0.0)
        cand = candidate.by_category[cat]
        delta = cand - base
        protected = cat in PROTECTED_CATEGORIES
        label = f"{cat} 🔒" if protected else cat
        lines.append(f"| {label} | {base:.2f} | {cand:.2f} | {delta:+.2f} | "
                     f"{_emoji(delta, protected)} |")

    od = verdict.overall_delta
    lines += [
        f"| **overall** | {baseline['overall']:.3f} | {candidate.overall:.3f} | "
        f"{od:+.3f} | {_emoji(od, False)} |",
        "",
    ]

    if not verdict.passed:
        lines.append("### 🚫 Blocking reasons")
        for r in verdict.reasons:
            lines.append(f"- {r}")
        lines.append("")
        # show the worst newly-failing cases
        base_cases = baseline.get("cases", {})
        regressed = [c for c in candidate.cases
                     if base_cases.get(c.id, {}).get("passed", True) and not c.passed]
        if regressed:
            lines.append("### Newly failing cases")
            lines.append("| case | category | pred |")
            lines.append("|---|---|---|")
            for c in regressed[:5]:
                pred = c.pred.replace("|", "\\|")[:60]
                lines.append(f"| `{c.id}` | {c.category} | {pred} |")
    else:
        lines.append("_All categories within tolerance; safe to merge._")

    return "\n".join(lines)
