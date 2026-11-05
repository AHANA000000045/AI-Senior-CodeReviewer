from __future__ import annotations

import json
import os
from typing import Any

from anthropic import AsyncAnthropic

from backend.ai.json_utils import parse_json_object
from backend.ai.prompts import (
    ARCHITECTURE_EXPLANATION_PROMPT,
    FILE_REVIEW_PROMPT,
    REPOSITORY_REVIEW_PROMPT,
    number_lines,
)


class ClaudeClient:
    provider = "anthropic"

    def __init__(self) -> None:
        self.api_key = os.getenv("ANTHROPIC_API_KEY")
        self.model = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-20250514")
        self.max_tokens = int(os.getenv("CLAUDE_MAX_TOKENS", "3000"))
        self.client = AsyncAnthropic(api_key=self.api_key) if self.api_key else None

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
        if not self.client:
            return {
                "available": False,
                "provider": self.provider,
                "message": "Claude API is not configured. Set ANTHROPIC_API_KEY to enable AI reasoning.",
                "context": fallback_context,
                "suggestions": [],
                "risks": [],
                "recommended_tests": [],
            }

        response = await self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=0.2,
            system=(
                "You are AI Senior Reviewer, an experienced Staff Software Engineer. "
                "You never propose automatic edits or claim code was changed. "
                "You provide advisory review output only."
            ),
            messages=[{"role": "user", "content": prompt}],
        )

        text = "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
        parsed = parse_json_object(text, self.provider)
        parsed.setdefault("provider", self.provider)
        parsed.setdefault("model", self.model)
        return parsed
