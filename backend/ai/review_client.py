from __future__ import annotations

import os
from typing import Protocol

from backend.ai.claude_client import ClaudeClient
from backend.ai.gemini_client import GeminiClient


class ReviewClient(Protocol):
    provider: str

    async def review_file(self, *args, **kwargs) -> dict:
        ...

    async def review_repository(self, *args, **kwargs) -> dict:
        ...

    async def explain_repository(self, *args, **kwargs) -> dict:
        ...


def build_review_client() -> ReviewClient:
    provider = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    if provider in {"anthropic", "claude"}:
        return ClaudeClient()
    if provider in {"gemini", "google"}:
        return GeminiClient()
    raise ValueError(f"Unsupported AI_PROVIDER: {provider}")

