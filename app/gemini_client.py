import json
import time
from typing import Any

import httpx

from app.config import GEMINI_API_KEY, GEMINI_MODEL

FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemini-flash-latest",
]


class GeminiError(RuntimeError):
    pass


def configured() -> bool:
    return bool(GEMINI_API_KEY)


def _models() -> list[str]:
    return [GEMINI_MODEL] + [model for model in FALLBACK_MODELS if model != GEMINI_MODEL]


def _parse_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json", "", 1).strip()
    return json.loads(cleaned)


def _generate(prompt: str, *, json_mode: bool) -> str:
    if not GEMINI_API_KEY:
        raise GeminiError("GEMINI_API_KEY não configurada.")

    last_error = "Falha ao chamar o Gemini."
    payload: dict[str, Any] = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2 if json_mode else 0.4},
    }
    if json_mode:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    with httpx.Client(timeout=90) as client:
        for model in _models():
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            for attempt in range(3):
                try:
                    response = client.post(url, params={"key": GEMINI_API_KEY}, json=payload)
                    if response.status_code in {429, 503}:
                        last_error = f"{model}: HTTP {response.status_code}"
                        time.sleep(1.5 * (attempt + 1))
                        continue
                    if response.status_code >= 400:
                        last_error = f"{model}: HTTP {response.status_code}"
                        break
                    data = response.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                    )
                    if text.strip():
                        return text.strip()
                    last_error = f"{model}: resposta vazia"
                    break
                except Exception as exc:  # noqa: BLE001
                    last_error = f"{model}: {exc}"
                    time.sleep(1.2 * (attempt + 1))
    raise GeminiError(last_error)


def generate_json(prompt: str) -> dict[str, Any]:
    return _parse_json(_generate(prompt, json_mode=True))


def generate_text(prompt: str) -> str:
    return _generate(prompt, json_mode=False)
