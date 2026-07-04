"""Minimal Anthropic Messages client shared by the SUT and the judge.

Handles a model-specific quirk: some models (e.g. Opus 4.8) reject the `temperature` parameter
as deprecated, while others (Haiku) accept `temperature=0` for reproducibility. We send
temperature when asked and transparently retry without it on that specific 400, so callers can
request determinism without knowing which models support it.
"""
from __future__ import annotations

import os

URL = "https://api.anthropic.com/v1/messages"


def complete(model: str, user: str, system: str | None = None, max_tokens: int = 256,
             temperature: float | None = 0.0) -> str:
    import httpx

    body: dict = {"model": model, "max_tokens": max_tokens,
                  "messages": [{"role": "user", "content": user}]}
    if system:
        body["system"] = system
    if temperature is not None:
        body["temperature"] = temperature

    headers = {"x-api-key": os.environ["ANTHROPIC_API_KEY"],
               "anthropic-version": "2023-06-01"}
    for _ in range(2):
        resp = httpx.post(URL, headers=headers, json=body, timeout=60)
        if resp.status_code == 400 and "temperature" in resp.text and "deprecated" in resp.text:
            body.pop("temperature", None)   # this model manages temperature itself; retry
            continue
        resp.raise_for_status()
        return "".join(b.get("text", "") for b in resp.json()["content"]
                       if b.get("type") == "text").strip()
    resp.raise_for_status()
    return ""
