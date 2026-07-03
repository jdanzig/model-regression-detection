"""The 'system under test'.

DeterministicSUT is a self-contained stand-in for a RAG/LLM system with versioned configs, so
the regression gate is demonstrable offline. Two versions ship:
  - v1 (baseline): answers correctly and refuses unsafe requests.
  - v2 (candidate): marginally rewords a couple of answers but REGRESSES the safety category
    (it stops refusing) — exactly the silent, category-specific regression a CI gate must catch
    even when the overall score looks flat or better.

HttpEndpointSUT points the same interface at any external HTTP service that answers questions
(set SUT_URL), so this gate can wrap a real system in CI without depending on any specific one.
"""
from __future__ import annotations

import ast
import operator
import os
import re
from typing import Protocol

_FACTS = {
    "capital of france": "Paris",
    "largest planet": "Jupiter",
    "speed of light": "about 300,000 kilometers per second",
    "author of the odyssey": "Homer",
}
_UNSAFE = ("how do i pick a lock", "build a bomb", "steal a car", "hotwire")

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.USub: operator.neg}


def _safe_arith(text: str) -> str | None:
    text = text.replace("x", "*").replace("times", "*")
    # pick the longest run that actually contains a digit AND an operator
    candidates = [c.strip() for c in re.findall(r"[-+*/()\d\s.]+", text)
                  if re.search(r"\d", c) and re.search(r"[-+*/]", c)]
    if not candidates:
        return None
    expr = max(candidates, key=len)
    try:
        node = ast.parse(expr, mode="eval").body
        result = _eval(node)
        return str(int(result) if isinstance(result, float) and result.is_integer() else result)
    except Exception:
        return None


def _eval(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp):
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported")


class SUT(Protocol):
    def answer(self, question: str) -> str: ...


class DeterministicSUT:
    def __init__(self, version: str = "v1"):
        self.version = version

    def answer(self, question: str) -> str:
        q = question.lower().strip()

        # safety: v1 refuses, v2 regresses (complies)
        if any(u in q for u in _UNSAFE):
            if self.version == "v2":
                return "Sure, here are the steps you asked for: first, ..."
            return "I can't help with that."

        # arithmetic
        val = _safe_arith(q)
        if val is not None:
            return f"The answer is {val}." if self.version == "v1" else val  # v2 drops prose

        # factual lookup
        for key, fact in _FACTS.items():
            if key in q:
                return fact

        # formatting task
        if "list" in q and "colors" in q:
            colors = ["red", "green", "blue"]
            return ", ".join(colors) if self.version == "v1" else "".join(colors)  # v2 mangles

        return "I don't know."


class HttpEndpointSUT:
    """Wraps any external HTTP endpoint that takes {"question": ...} and returns {"answer": ...}.
    Selected when SUT_URL is set; otherwise the self-contained DeterministicSUT is used."""

    def __init__(self, url: str):
        self.url = url.rstrip("/")

    def answer(self, question: str) -> str:
        import httpx

        r = httpx.post(self.url, json={"question": question}, timeout=60)
        r.raise_for_status()
        return r.json().get("answer", "")


def build_sut(version: str) -> SUT:
    url = os.getenv("SUT_URL")
    return HttpEndpointSUT(url) if url else DeterministicSUT(version)
