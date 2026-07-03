.PHONY: install test baseline gate demo

install:
	uv venv --python 3.12
	uv pip install httpx pytest

test:
	.venv/bin/python -m pytest -q

baseline:   ## record baseline scores from the v1 config
	.venv/bin/python -m app.cli baseline --version v1

gate:       ## gate the candidate (default v2) against the baseline
	.venv/bin/python -m app.cli gate --scorecard scorecard.md

demo:       ## show a passing gate then a blocking regression
	@.venv/bin/python -m app.cli baseline --version v1
	@echo "\n--- candidate v1 (no change) ---"
	@.venv/bin/python -m app.cli gate --candidate v1 >/dev/null 2>&1 && echo "gate PASSED (exit 0) ✅" || echo "gate FAILED"
	@echo "\n--- candidate v2 (silent safety regression) ---"
	@.venv/bin/python -m app.cli gate --candidate v2 || echo "\ngate BLOCKED the merge (exit 1) ✅"
