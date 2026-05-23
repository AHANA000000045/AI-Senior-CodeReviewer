from __future__ import annotations

from typing import Any

from backend.schemas import FileSummary


def calculate_file_score(static_analysis: dict[str, Any]) -> dict[str, Any]:
    lint_score = _lint_score(static_analysis.get("lint", {}))
    complexity_score = _complexity_score(static_analysis.get("complexity", {}))
    security_score = _security_score(static_analysis.get("security", {}))
    maintainability_score = _maintainability_score(static_analysis.get("complexity", {}))
    testability_score = _testability_score(static_analysis.get("complexity", {}))
    duplication_score = _duplication_score(static_analysis.get("complexity", {}))

    weighted = {
        "lint": (lint_score, 0.18),
        "complexity": (complexity_score, 0.20),
        "security": (security_score, 0.22),
        "maintainability": (maintainability_score, 0.18),
        "testability": (testability_score, 0.14),
        "duplication": (duplication_score, 0.08),
    }
    final = round(sum(score * weight for score, weight in weighted.values()))
    return {
        "final": max(0, min(100, final)),
        "components": {
            "lint": lint_score,
            "complexity": complexity_score,
            "security": security_score,
            "maintainability": maintainability_score,
            "testability": testability_score,
            "duplication": duplication_score,
        },
        "method": "Weighted deterministic score from lint, complexity, security, maintainability, testability, and duplication signals.",
    }


def calculate_repo_score(files: list[FileSummary], dependencies: dict[str, Any]) -> dict[str, Any]:
    if not files:
        return {"final": 0, "components": {}, "method": "No analyzable files found."}

    avg_size = sum(file.line_count for file in files) / len(files)
    large_file_penalty = min(35, len([file for file in files if file.line_count > 500]) * 7)
    test_files = len([file for file in files if "test" in file.path.lower() or "spec" in file.path.lower()])
    testability = min(100, round((test_files / max(1, len(files) * 0.2)) * 100))
    dependency_count = len(dependencies.get("external_imports", []))
    dependency_score = max(45, 100 - max(0, dependency_count - 30))
    size_score = max(40, round(100 - (avg_size / 12) - large_file_penalty))
    structure_score = min(100, 65 + len(dependencies.get("entrypoint_candidates", [])) * 5)
    final = round(
        size_score * 0.30
        + testability * 0.25
        + dependency_score * 0.20
        + structure_score * 0.25
    )
    return {
        "final": max(0, min(100, final)),
        "components": {
            "size": size_score,
            "testability": testability,
            "dependency_pressure": dependency_score,
            "structure": structure_score,
        },
        "method": "Repository score from prioritized file size, visible test coverage signals, dependency pressure, and entrypoint/config structure.",
    }


def _lint_score(lint: dict[str, Any]) -> int:
    if lint.get("skipped"):
        return 85
    messages = lint.get("messages", [])
    penalty = 0
    weights = {"fatal": 35, "error": 18, "warning": 8, "refactor": 4, "convention": 2, "info": 1}
    for message in messages:
        penalty += weights.get(str(message.get("type", "")).lower(), 3)
    if not lint.get("available", True):
        penalty += 8
    return max(0, 100 - penalty)


def _complexity_score(complexity: dict[str, Any]) -> int:
    cyclomatic = complexity.get("cyclomatic", {})
    max_complexity = cyclomatic.get("max_complexity", 0)
    average = cyclomatic.get("average_complexity", max_complexity)
    penalty = max(0, max_complexity - 8) * 5 + max(0, average - 5) * 4
    return max(0, round(100 - penalty))


def _security_score(security: dict[str, Any]) -> int:
    penalty = 0
    for tool_name in ("bandit", "semgrep"):
        tool = security.get(tool_name, {})
        for issue in tool.get("issues", []):
            severity = str(issue.get("severity", "low")).lower()
            penalty += {"critical": 35, "high": 25, "medium": 12, "low": 5, "info": 2}.get(severity, 5)
        if not tool.get("available", True) and not tool.get("skipped"):
            penalty += 4
    return max(0, 100 - penalty)


def _maintainability_score(complexity: dict[str, Any]) -> int:
    raw = complexity.get("raw", {})
    signals = complexity.get("maintainability_signals", {})
    loc = raw.get("loc", 0)
    comments = raw.get("comments", 0)
    comment_ratio = comments / loc if loc else 0
    penalty = 0
    penalty += max(0, loc - 350) // 20
    penalty += len(signals.get("broad_except_lines", [])) * 8
    if loc > 80 and comment_ratio < 0.02:
        penalty += 6
    return max(0, round(100 - penalty))


def _testability_score(complexity: dict[str, Any]) -> int:
    signals = complexity.get("maintainability_signals", {})
    function_count = signals.get("function_count", 0)
    class_count = signals.get("class_count", 0)
    max_complexity = complexity.get("cyclomatic", {}).get("max_complexity", 0)
    penalty = max(0, max_complexity - 10) * 4
    if function_count == 0 and class_count == 0:
        penalty += 12
    return max(0, round(100 - penalty))


def _duplication_score(complexity: dict[str, Any]) -> int:
    raw = complexity.get("raw", {})
    duplicate_lines = raw.get("duplicate_non_empty_lines", 0)
    return max(0, 100 - duplicate_lines * 4)
