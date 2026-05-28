"""Ollama-only local inference adapter."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib import error, request


OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "phi4-mini"


@dataclass(frozen=True)
class OllamaStatus:
    available: bool
    models: list[str]
    selected_model: str
    message: str


def get_ollama_status(selected_model: str = DEFAULT_MODEL) -> OllamaStatus:
    try:
        with request.urlopen(f"{OLLAMA_BASE_URL}/api/tags", timeout=1.5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return OllamaStatus(
            available=False,
            models=[],
            selected_model=selected_model,
            message=f"Ollama unavailable: {exc}",
        )

    models = sorted(model.get("name", "") for model in payload.get("models", []))
    models = [model for model in models if model]
    normalized_models = {model.removesuffix(":latest") for model in models}
    if selected_model not in models and selected_model not in normalized_models:
        return OllamaStatus(
            available=bool(models),
            models=models,
            selected_model=selected_model,
            message=f"Selected model '{selected_model}' is not installed.",
        )

    return OllamaStatus(
        available=True,
        models=models,
        selected_model=selected_model,
        message="Ollama is available.",
    )


def generate_budget_parse(raw_text: str, model: str = DEFAULT_MODEL) -> dict[str, Any]:
    prompt = _budget_parser_prompt(raw_text)
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        f"{OLLAMA_BASE_URL}/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with request.urlopen(req, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))

    model_text = result.get("response", "{}")
    try:
        return json.loads(model_text)
    except json.JSONDecodeError:
        start = model_text.find("{")
        end = model_text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(model_text[start : end + 1])
        raise


def _budget_parser_prompt(raw_text: str) -> str:
    return f"""
You are a local-only budget parser. Convert the user's messy budget notes into JSON.

Return only JSON with this shape:
{{
  "rows": [
    {{
      "category": "string",
      "monthlyAmount": number,
      "annualAmount": number,
      "cadence": "monthly|annual|weekly|one-time|unknown",
      "inflationCategory": "baseline|healthcare|education|housing|lifestyle",
      "notes": "string",
      "sourceText": "string",
      "confidence": number
    }}
  ],
  "reviewIssues": [
    {{
      "severity": "info|warning|error",
      "message": "string",
      "sourceText": "string"
    }}
  ]
}}

Rules:
- Do not invent amounts.
- If cadence is unclear, use unknown and add a review issue.
- Confidence must be between 0 and 1.
- monthlyAmount and annualAmount must both be present; derive one from the other when cadence is clear.

Budget notes:
{raw_text}
""".strip()
