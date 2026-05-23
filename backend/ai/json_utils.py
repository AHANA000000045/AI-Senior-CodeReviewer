from __future__ import annotations

import json
import re
from typing import Any


def parse_json_object(text: str, provider: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()

    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(stripped[start : end + 1])
            except json.JSONDecodeError:
                pass
    return {
        "available": True,
        "provider": provider,
        "message": f"{provider} returned non-JSON review text.",
        "raw_review": text,
    }


def normalize_review_text(text: str, provider: str, context: str) -> dict[str, Any]:
    parsed = parse_json_object(text, provider)
    if "raw_review" not in parsed:
        return parsed

    sections = _markdown_sections(text)
    if "repository explanation" in context:
        return {
            "available": True,
            "provider": provider,
            "message": "Model returned text instead of JSON; rendered normalized review text.",
            "architecture_summary": _section_or_lines(sections, ["architecture", "architecture summary", "summary"], text),
            "major_components": _section_or_lines(sections, ["major components", "components"]),
            "patterns_detected": _section_or_lines(sections, ["patterns detected", "patterns"]),
            "dependency_flow": _section_or_lines(sections, ["dependency flow", "dependencies"]),
            "potential_risks": _section_or_lines(sections, ["potential risks", "risks"]),
            "recommended_next_questions": _section_or_lines(sections, ["recommended questions", "questions", "next questions"]),
            "raw_review": text,
        }
    return parsed


def _markdown_sections(text: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current = "summary"
    sections[current] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        heading = re.match(r"^#{1,4}\s+(.+)$", stripped) or re.match(r"^\*\*(.+?)\*\*:?\s*$", stripped)
        if heading:
            current = heading.group(1).strip().lower().rstrip(":")
            sections.setdefault(current, [])
            continue
        cleaned = re.sub(r"^[-*]\s+", "", stripped)
        sections.setdefault(current, []).append(cleaned)
    return sections


def _section_or_lines(
    sections: dict[str, list[str]],
    names: list[str],
    fallback_text: str | None = None,
) -> list[str]:
    for name in names:
        if sections.get(name):
            return sections[name]
    if fallback_text:
        return [line.strip() for line in fallback_text.splitlines() if line.strip()][:12]
    return []
