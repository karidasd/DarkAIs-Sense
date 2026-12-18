"""Unified LLM client supporting Gemini, Groq, OpenRouter, OpenAI, and Ollama.

Falls back cleanly to None when no API key is configured (or --no-llm is passed),
allowing deterministic rule-based summaries in agents.py so the pipeline never breaks.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any

import requests

from .config import DEFAULT_MODELS

log = logging.getLogger(__name__)


class LLMClient:
    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.provider, self.api_key, self.model, self.base_url = self._detect_provider()
        if not self.enabled or self.provider == "none":
            self.provider = "none"
            self.enabled = False

    def _detect_provider(self) -> tuple[str, str, str, str]:
        forced = (os.getenv("LLM_PROVIDER") or "").strip().lower()

        candidates = [
            ("gemini", os.getenv("GEMINI_API_KEY", ""), "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
            ("groq", os.getenv("GROQ_API_KEY", ""), "https://api.groq.com/openai/v1/chat/completions"),
            ("openrouter", os.getenv("OPENROUTER_API_KEY", ""), "https://openrouter.ai/api/v1/chat/completions"),
            ("openai", os.getenv("OPENAI_API_KEY", ""), "https://api.openai.com/v1/chat/completions"),
        ]

        if forced == "ollama":
            url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/") + "/v1/chat/completions"
            return "ollama", "ollama", DEFAULT_MODELS["ollama"], url

        if forced:
            for name, key, url in candidates:
                if name == forced and key:
                    return name, key, DEFAULT_MODELS[name], url

        for name, key, url in candidates:
            if key:
                return name, key, DEFAULT_MODELS[name], url

        return "none", "", "", ""

    def complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.2, max_tokens: int = 700) -> dict[str, Any] | None:
        """Request a strict JSON object from the configured OpenAI-compatible endpoint."""
        if not self.enabled:
            return None

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        if self.provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/karidasd/DarkAIs-Sense"
            headers["X-Title"] = "DarkAIs-Sense"

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        }

        for attempt in range(3):
            try:
                resp = requests.post(self.base_url, headers=headers, json=payload, timeout=45)
                if resp.status_code == 429:
                    wait = 4 * (attempt + 1)
                    log.warning("Rate limited by %s; sleeping %ss", self.provider, wait)
                    time.sleep(wait)
                    continue
                if resp.status_code >= 400:
                    # Retry once without response_format in case a model doesn't support it
                    if "response_format" in payload and resp.status_code == 400:
                        payload.pop("response_format", None)
                        continue
                    log.warning("LLM HTTP %s: %s", resp.status_code, resp.text[:200])
                    return None

                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                return _extract_json(text)
            except Exception as exc:
                log.warning("LLM request attempt %d failed: %s", attempt + 1, exc)
                time.sleep(2)
        return None


def _extract_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        match = re.search(r"\{[\s\S]*\}", text)
        if match:
            try:
                obj = json.loads(match.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
    return None
