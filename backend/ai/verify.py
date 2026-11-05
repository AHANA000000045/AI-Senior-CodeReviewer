from __future__ import annotations

import re
from typing import Any

# How far from the cited line the quoted code may be found and still count.
LINE_TOLERANCE = 2


def verify_file_review(ai_review: dict[str, Any], content: str, score: dict[str, Any]) -> dict[str, Any]:
    """Keep only AI issues that point at real code, and label each one.

    An issue survives if its "code" appears on (or within LINE_TOLERANCE of) its
    cited "line". Survivors are labelled "Confirmed by tool" when a static tool
    reported a deduction on the same line, otherwise "AI suggestion". Issues
    that fail are moved to "rejected_issues" with the reason, not shown as findings.
    """
    issues = ai_review.get("detected_issues")
    if not isinstance(issues, list):
        return ai_review

    lines = content.splitlines()
    tool_lines: dict[int, list[str]] = {}
    for deduction in score.get("deductions", []):
        if deduction.get("line"):
            tool_lines.setdefault(deduction["line"], []).append(deduction["source"])

    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        line, reason = _locate(issue, lines)
        if line is None:
            rejected.append({**issue, "rejected_because": reason})
            continue
        sources = tool_lines.get(line)
        kept.append(
            {
                **issue,
                "line": line,
                "verification": f"Confirmed by tool ({', '.join(sources)})" if sources else "AI suggestion",
            }
        )

    return {**ai_review, "detected_issues": kept, "rejected_issues": rejected}


def _locate(issue: dict[str, Any], lines: list[str]) -> tuple[int | None, str]:
    try:
        cited = int(issue.get("line"))
    except (TypeError, ValueError):
        return None, "No line number given."
    if not 1 <= cited <= len(lines):
        return None, f"Line {cited} does not exist (file has {len(lines)} lines)."

    # Models sometimes copy the "12 | " prefix from the prompt; drop it.
    quote = _normalize(re.sub(r"^\s*\d+\s*\|\s?", "", str(issue.get("code") or "")))
    if not quote:
        return None, "No code quoted from the cited line."

    # Check the cited line first, then nearby lines, closest first.
    for offset in sorted(range(-LINE_TOLERANCE, LINE_TOLERANCE + 1), key=abs):
        number = cited + offset
        if 1 <= number <= len(lines) and quote in _normalize(lines[number - 1]):
            return number, ""
    return None, f"Quoted code was not found at or near line {cited}."


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
