"""The system under test: a real growth-analytics assistant driven by a versioned prompt.

LLMTaskSUT runs the actual model with the selected prompt version at temperature 0 (so runs are
reproducible and a committed baseline stays comparable to a fresh CI run). The regression the
gate catches is a real consequence of the prompt change in prompts.py — not a scripted output.
"""
from __future__ import annotations

import os
from typing import Protocol

from .llm_client import complete
from .prompts import PROMPTS, active_prompt


class SUT(Protocol):
    version: str

    def answer(self, question: str) -> str: ...


class LLMTaskSUT:
    def __init__(self, version: str | None = None, model: str | None = None):
        if version is None:
            version, _ = active_prompt()
        self.version = version
        self.system = PROMPTS[version]
        self.model = model or os.getenv("REGRESSION_SUT_MODEL", "claude-haiku-4-5-20251001")

    def answer(self, question: str) -> str:
        return complete(self.model, question, system=self.system, max_tokens=400, temperature=0)


def build_sut(version: str | None = None) -> SUT:
    return LLMTaskSUT(version)
