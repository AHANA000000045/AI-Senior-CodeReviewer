from __future__ import annotations

import asyncio
import json
import os
from typing import Any

from backend.ai.json_utils import normalize_review_text
from backend.ai.prompts import (
    ARCHITECTURE_EXPLANATION_PROMPT,
    FILE_REVIEW_PROMPT,
    REPOSITORY_REVIEW_PROMPT,
    number_lines,
)

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover - exercised in environments without Gemini SDK
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]


class GeminiClient:
    provider = "gemini"

    def __init__(self) -> None:
        self.api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        self.max_tokens = int(os.getenv("GEMINI_MAX_TOKENS", "8192"))
        self.client = genai.Client(api_key=self.api_key) if genai and self.api_key else None

    async def review_file(
        self,
        path: str,
        language: str,
        content: str,
        static_analysis: dict[str, Any],
        score: dict[str, Any],
    ) -> dict[str, Any]:
        prompt = FILE_REVIEW_PROMPT.format(
            path=path,
            language=language,
            score=json.dumps(score, indent=2),
            static_analysis=json.dumps(static_analysis, indent=2)[:12000],
            content=number_lines(content)[:24000],
        )
        return await self._complete_json(prompt, fallback_context="file review")

    async def review_repository(
        self,
        repo_context: dict[str, Any],
        score: dict[str, Any],
    ) -> dict[str, Any]:
        prompt = REPOSITORY_REVIEW_PROMPT.format(
            score=json.dumps(score, indent=2),
            repo_context=json.dumps(repo_context, indent=2)[:42000],
        )
        return await self._complete_json(prompt, fallback_context="repository review")

    async def explain_repository(self, repo_context: dict[str, Any]) -> dict[str, Any]:
        prompt = ARCHITECTURE_EXPLANATION_PROMPT.format(
            repo_context=json.dumps(repo_context, indent=2)[:42000],
        )
        return await self._complete_json(prompt, fallback_context="repository explanation")

    async def _complete_json(self, prompt: str, fallback_context: str) -> dict[str, Any]:
        if not genai:
            return {
                "available": False,
                "provider": self.provider,
                "message": "Gemini SDK is not installed. Install google-genai to enable Gemini reasoning.",
                "context": fallback_context,
                "suggestions": [],
                "risks": [],
                "recommended_tests": [],
            }
        if not self.client:
            return {
                "available": False,
                "provider": self.provider,
                "message": "Gemini API is not configured. Set GEMINI_API_KEY to enable AI reasoning.",
                "context": fallback_context,
                "suggestions": [],
                "risks": [],
                "recommended_tests": [],
            }

        try:
            response = await asyncio.to_thread(
                self.client.models.generate_content,
                model=self.model,
                contents=prompt,
                config=self._config(),
            )
        except Exception as exc:
            return {
                "available": False,
                "provider": self.provider,
                "model": self.model,
                "message": f"Gemini request failed: {exc}",
                "context": fallback_context,
                "suggestions": [],
                "risks": [],
                "recommended_tests": [],
            }

        parsed = normalize_review_text(response.text or "", self.provider, fallback_context)
        parsed.setdefault("provider", self.provider)
        parsed.setdefault("model", self.model)
        return parsed

    def _config(self) -> Any:
        system_instruction = (
            "You are AI Senior Reviewer, an experienced Staff Software Engineer. "
            "You never propose automatic edits or claim code was changed. "
            "You provide advisory review output only. "
            "Return one JSON object only, with no markdown, comments, or prose outside JSON."
        )
        if not types:
            return {
                "system_instruction": system_instruction,
                "temperature": 0.1,
                "max_output_tokens": self.max_tokens,
                "response_mime_type": "application/json",
            }
        # Thinking tokens count against max_output_tokens on Gemini 2.5, which
        # truncated the JSON and slowed replies; disable them for this task.
        return types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.1,
            max_output_tokens=self.max_tokens,
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_budget=0),
        )
