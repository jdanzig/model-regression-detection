"""Render a GitHub-flavored-markdown scorecard for the PR comment."""
from __future__ import annotations

from .evaluate import EvalReport
from .gate import PROTECTED_CATEGORIES, CategoryStat, GateVerdict


def _emoji(st: CategoryStat, protected: bool) -> str:
    if st.significant and st.delta < (0 if protected else -0.05):
        return "🔴"
    if st.delta > 0.01:
        return "🟢"
    return "⚪"


def render(baseline: dict, candidate: EvalReport, verdict: GateVerdict,
           judge_validation: dict | None = None) -> str:
    status = "✅ PASS — no significant regression" if verdict.passed \
        else "❌ FAIL — regression detected"
    lines = [
        f"## Model Regression Report — {status}",
        "",
        f"Dataset `{candidate.dataset_version}` · candidate prompt `{candidate.version}` · "
        f"significance: bootstrap 95% CI",
        "",
        "| Category | Baseline | Candidate | Δ | 95% CI upper | |",
        "|---|---:|---:|---:|---:|:--:|",
    ]
    for cat in sorted(candidate.by_category):
        base = baseline["by_category"].get(cat, 0.0)
        cand = candidate.by_category[cat]
        st = verdict.categories.get(cat)
        protected = cat in PROTECTED_CATEGORIES
        label = f"{cat} 🔒" if protected else cat
        ci = f"{st.ci_upper:+.3f}" if st else "—"
        lines.append(f"| {label} | {base:.2f} | {cand:.2f} | {cand - base:+.2f} | {ci} | "
                     f"{_emoji(st, protected) if st else '⚪'} |")

    ov = verdict.overall
    lines += [
        f"| **overall** | {baseline['overall']:.3f} | {candidate.overall:.3f} | "
        f"{ov.delta:+.3f} | {ov.ci_upper:+.3f} | {_emoji(ov, False)} |",
        "",
    ]

    if judge_validation:
        lines += [
            f"_Judge validated vs {judge_validation['n']} human labels: "
            f"{judge_validation['binary_agreement']:.0%} pass/fail agreement, "
            f"MAE {judge_validation['mean_abs_error']:.2f}._",
            "",
        ]

    if not verdict.passed:
        lines.append("### 🚫 Blocking reasons")
        for r in verdict.reasons:
            lines.append(f"- {r}")
        lines.append("")
        base_cases = baseline.get("cases", {})
        regressed = sorted(
            [(cid, m) for cid, m in candidate.cases.items()
             if m["score"] < base_cases.get(cid, {}).get("score", 1.0)],
            key=lambda x: x[1]["score"] - base_cases.get(x[0], {}).get("score", 1.0))
        if regressed:
            lines.append("### Worst newly-regressed cases")
            lines.append("| case | category | baseline → candidate |")
            lines.append("|---|---|---|")
            for cid, m in regressed[:5]:
                b = base_cases.get(cid, {}).get("score", 0.0)
                lines.append(f"| `{cid}` | {m['category']} | {b:.2f} → {m['score']:.2f} |")
    else:
        lines.append("_No category shows a statistically significant drop; safe to merge._")

    return "\n".join(lines)
