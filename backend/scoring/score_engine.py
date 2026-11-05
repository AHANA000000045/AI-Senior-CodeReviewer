from __future__ import annotations

from typing import Any

from backend.schemas import FileSummary

Deduction = dict[str, Any]

LINT_POINTS = {"fatal": 35, "error": 18, "warning": 8, "refactor": 4, "convention": 2, "info": 1}
SECURITY_POINTS = {"critical": 35, "high": 25, "medium": 12, "low": 5, "info": 2}

# Pylint rules that describe the same problem another category already scores on
# the same line. They are dropped from lint so one problem costs points once.
LINT_OVERLAPS = {
    "eval-used": "security",
    "exec-used": "security",
    "bare-except": "maintainability",
    "too-many-branches": "complexity",
    "too-many-return-statements": "complexity",
    "too-many-statements": "complexity",
}


def calculate_file_score(static_analysis: dict[str, Any]) -> dict[str, Any]:
    complexity = static_analysis.get("complexity", {})
    # Each category returns the list of deductions behind it, or None when it
    # could not be measured. A category's score is 100 minus its deductions.
    categories = {
        "lint": (_lint_deductions(static_analysis.get("lint", {})), 0.18),
        "complexity": (_complexity_deductions(complexity), 0.20),
        "security": (_security_deductions(static_analysis.get("security", {})), 0.22),
        "maintainability": (_maintainability_deductions(complexity), 0.18),
        "testability": (None, 0.14),
        "duplication": (_duplication_deductions(complexity), 0.08),
    }
    _drop_lint_overlaps(categories)

    components: dict[str, int | str] = {}
    deductions: list[Deduction] = []
    weighted_sum = 0.0
    total_weight = 0.0
    for name, (items, weight) in categories.items():
        if items is None:
            # Not measured: shown as N/A and left out of the final score.
            components[name] = "N/A"
            continue
        items = [{**item, "category": name} for item in items if item["points"] > 0]
        score = max(0, 100 - sum(item["points"] for item in items))
        components[name] = score
        deductions.extend(items)
        weighted_sum += score * weight
        total_weight += weight

    final = round(weighted_sum / total_weight) if total_weight else 0
    return {
        "final": max(0, min(100, final)),
        "components": components,
        "deductions": sorted(deductions, key=lambda item: (-item["points"], item.get("line") or 0)),
        "not_checked": _not_checked_reasons(static_analysis),
        "method": (
            "Each category starts at 100 and loses points for every finding listed in deductions. "
            "The final score is the weighted average of measured categories; N/A categories are excluded."
        ),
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


def _deduction(points: float, reason: str, source: str, line: int | None = None) -> Deduction:
    return {"points": round(points), "line": line, "source": source, "reason": reason}


def _ran(tool: dict[str, Any]) -> bool:
    return bool(tool) and not tool.get("skipped") and tool.get("available", True)


def _drop_lint_overlaps(categories: dict[str, tuple[list[Deduction] | None, float]]) -> None:
    lint, weight = categories["lint"]
    if not lint:
        return
    covered = {
        (name, item.get("line"))
        for name, (items, _) in categories.items()
        if name != "lint" and items
        for item in items
        if item["points"] > 0
    }
    kept = [
        item
        for item in lint
        if (LINT_OVERLAPS.get(item["source"].removeprefix("pylint ")), item.get("line")) not in covered
    ]
    categories["lint"] = (kept, weight)


def _lint_deductions(lint: dict[str, Any]) -> list[Deduction] | None:
    if not _ran(lint):
        return None
    return [
        _deduction(
            LINT_POINTS.get(str(message.get("type", "")).lower(), 3),
            message.get("message") or "Lint finding",
            f"pylint {message.get('symbol')}",
            message.get("line"),
        )
        for message in lint.get("messages", [])
    ]


def _security_deductions(security: dict[str, Any]) -> list[Deduction] | None:
    ran = {name: security.get(name, {}) for name in ("bandit", "semgrep") if _ran(security.get(name, {}))}
    if not ran:
        return None
    deductions = []
    for name, tool in ran.items():
        for issue in tool.get("issues", []):
            severity = str(issue.get("severity", "low")).lower()
            rule = issue.get("test_id") or issue.get("check_id") or ""
            deductions.append(
                _deduction(
                    SECURITY_POINTS.get(severity, 5),
                    f"{issue.get('message') or 'Security finding'} (severity: {severity})",
                    f"{name} {rule}".strip(),
                    issue.get("line"),
                )
            )
    return deductions


def _most_complex_block(complexity: dict[str, Any]) -> dict[str, Any] | None:
    blocks = complexity.get("cyclomatic", {}).get("blocks", [])
    return max(blocks, key=lambda block: block.get("complexity", 0), default=None)


def _complexity_deductions(complexity: dict[str, Any]) -> list[Deduction]:
    cyclomatic = complexity.get("cyclomatic", {})
    max_complexity = cyclomatic.get("max_complexity", 0)
    average = cyclomatic.get("average_complexity", max_complexity)
    deductions = []
    if max_complexity > 8:
        block = _most_complex_block(complexity)
        where = f"'{block['name']}'" if block else "The most complex block"
        deductions.append(
            _deduction(
                (max_complexity - 8) * 5,
                f"{where} has cyclomatic complexity {max_complexity} (limit 8).",
                "radon" if block else "keyword estimate",
                block.get("line") if block else None,
            )
        )
    if average > 5:
        deductions.append(
            _deduction((average - 5) * 4, f"Average complexity {average} is above 5.", "radon")
        )
    return deductions


def _maintainability_deductions(complexity: dict[str, Any]) -> list[Deduction]:
    raw = complexity.get("raw", {})
    signals = complexity.get("maintainability_signals", {})
    loc = raw.get("loc", 0)
    comments = raw.get("comments", 0)
    deductions = []
    if loc > 350:
        deductions.append(_deduction((loc - 350) // 20, f"File is {loc} lines long (over 350).", "size"))
    for line in signals.get("broad_except_lines", []):
        deductions.append(_deduction(8, "Bare 'except:' catches every error, including bugs.", "ast", line))
    if loc > 80 and (comments / loc if loc else 0) < 0.02:
        deductions.append(_deduction(6, f"Only {comments} comment line(s) in {loc} lines.", "radon"))
    return deductions


def _duplication_deductions(complexity: dict[str, Any]) -> list[Deduction]:
    raw = complexity.get("raw", {})
    lines = raw.get("duplicate_lines")
    if lines is None:
        count = raw.get("duplicate_non_empty_lines", 0)
        return [_deduction(count * 4, f"{count} repeated line(s).", "duplicates")] if count else []
    return [_deduction(4, "This line repeats an earlier line.", "duplicates", line) for line in lines]


def _not_checked_reasons(static_analysis: dict[str, Any]) -> dict[str, str]:
    reasons: dict[str, str] = {}
    lint = static_analysis.get("lint", {})
    if not _ran(lint):
        reasons["lint"] = lint.get("reason") or "Linter is not available for this file."
    security = static_analysis.get("security", {})
    for name in ("bandit", "semgrep"):
        tool = security.get(name, {})
        if not _ran(tool):
            reasons[name] = tool.get("reason") or tool.get("error") or f"{name} did not run."
    # Testability used to be derived from complexity alone, which double-counted
    # the same functions. It stays unmeasured until real test-coverage data exists.
    reasons["testability"] = "Not measured yet: needs test coverage data."
    return reasons
