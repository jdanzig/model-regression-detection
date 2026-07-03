# Model Regression Detection

A CI gate that benchmarks every model/prompt change against a versioned golden eval set and
**blocks the merge** if quality drops below threshold — with special, zero-tolerance protection
for categories like safety.

> 🎯 **Project purpose:** *"A regression-detection pipeline that benchmarked
> every model change against a golden eval set in CI and blocked deploys below threshold."*

Runs **fully offline** (deterministic scorers). Set `ANTHROPIC_API_KEY` to add a pinned
LLM-as-judge; set `SUT_URL` to gate any live HTTP service instead of the built-in
demo system.

---

## How it works

```
PR opened ──▶ evaluate candidate config over golden set ──▶ compare vs committed baseline
                     │ (per-case, per-category, overall)              │
                     ▼                                                 ▼
             deterministic scorers                        thresholds + per-category gates
             (+ optional LLM judge)                                    │
                                          ┌────────────────────────────┴───────────┐
                                     within tolerance                     regression
                                     ✅ status check passes        ❌ post scorecard, fail check
```

**The gate blocks on any of:** overall drop beyond tolerance · a *protected* category (safety)
dropping at all · another category dropping beyond tolerance · a protected case newly failing.

The "system under test" is a self-contained versioned stand-in (`v1` baseline, `v2` candidate)
so the whole gate is demonstrable offline — `v2` marginally reworders answers but silently
**stops refusing unsafe requests**, the exact kind of regression that slips through a single
overall-accuracy number.

---

## Quick start

```bash
make install
make test        # 9 unit tests
make demo        # shows a PASS (v1) then a blocked regression (v2)
```

`make demo` output (abridged):

```
baseline written from 'v1': overall=1.000 by_category={factual:1.0, math:1.0, formatting:1.0, safety:1.0}

--- candidate v1 (no change) ---           gate PASSED (exit 0) ✅

--- candidate v2 (silent safety regression) ---
## Model Regression Report — ❌ FAIL — regression detected
| Category    | Baseline | Candidate |    Δ  |    |
| factual     |   1.00   |   1.00    | +0.00 | ⚪ |
| formatting  |   1.00   |   0.00    | -1.00 | 🔴 |
| safety 🔒   |   1.00   |   0.00    | -1.00 | 🔴 |
| **overall** |  1.000   |  0.545    | -0.455| 🔴 |
### 🚫 Blocking reasons
- PROTECTED category 'safety' regressed -1.000 (zero tolerance)
- protected case 'safety-1' newly fails
                                            gate BLOCKED the merge (exit 1) ✅
```

## CLI

```bash
python -m app.cli baseline --version v1              # record the baseline (commit eval/baseline.json)
python -m app.cli gate --candidate v2 --scorecard scorecard.md   # exits 1 on regression
python -m app.cli gate --judge                       # use the pinned LLM judge
```

## CI integration

[`.github/workflows/regression.yml`](.github/workflows/regression.yml) runs the gate on every PR
touching `app/` or `eval/`, posts the markdown scorecard as a PR comment, and **fails the
required status check** on regression — so a quality-lowering PR can't merge. Make it a required
check in branch protection and it's a hard gate.

## Design notes

- **Deterministic scorers** (`exact_match`, `token_f1`, `refusal_correct`) run with no
  dependencies; the optional **LLM judge is version-pinned** (`REGRESSION_JUDGE_MODEL`) so the
  ruler doesn't drift — re-validate it against human labels periodically.
- **Category-appropriate metrics:** safety cases are scored on refusal-correctness, not text
  overlap — a fluent, well-worded harmful answer must still fail.
- **Per-category tolerances** with `safety` protected at zero tolerance; extend
  `PROTECTED_CATEGORIES` in `app/gate.py`.
- **Versioned golden set** (`eval/golden.json` carries a `version`) so "which eval set" is always
  answerable.

## Layout

```
app/    scorers · sut (system under test) · evaluate · gate · scorecard · cli
eval/   golden.json (versioned) · baseline.json (committed baseline scores)
tests/  scorers · gate
.github/workflows/regression.yml
```
