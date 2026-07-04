.PHONY: install test baseline gate judge-validate demo

install:
	uv venv --python 3.12
	uv pip install httpx numpy pytest

test:            ## offline unit tests (scorer + bootstrap-gate math, no API calls)
	.venv/bin/python -m pytest -q

baseline:        ## record the v1 baseline over the golden set (needs ANTHROPIC_API_KEY)
	.venv/bin/python -m app.cli baseline

gate:            ## evaluate the active prompt vs baseline; exit 1 on significant regression
	.venv/bin/python -m app.cli gate --scorecard scorecard.md --validate-judge

judge-validate:  ## measure the pinned LLM judge against human labels
	.venv/bin/python -m app.cli judge-validate

demo:            ## gate v1 (passes) then v2 (blocks), to show the gate in action
	@.venv/bin/python -m app.cli gate --candidate v1 >/dev/null 2>&1 && echo "gate v1 (no change): PASS ✅" || echo "gate v1 FAILED"
	@.venv/bin/python -m app.cli gate --candidate v2 || echo "\ngate v2 (regression): BLOCKED (exit 1) ✅"
