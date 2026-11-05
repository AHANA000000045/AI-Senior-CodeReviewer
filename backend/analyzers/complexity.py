from __future__ import annotations

import ast
from typing import Any

from radon.complexity import cc_visit
from radon.metrics import h_visit
from radon.raw import analyze


def analyze_complexity(content: str, language: str) -> dict[str, Any]:
    raw = _safe_raw_metrics(content)
    if language in {"python", "py"}:
        return {
            "tool": "radon",
            "language": "python",
            "raw": raw,
            "cyclomatic": _python_cyclomatic(content),
            "halstead": _safe_halstead(content),
            "maintainability_signals": _python_ast_signals(content),
        }
    return {
        "tool": "basic",
        "language": language,
        "raw": raw,
        "cyclomatic": _generic_complexity(content),
        "maintainability_signals": _generic_signals(content),
    }


def _safe_raw_metrics(content: str) -> dict[str, int]:
    try:
        metrics = analyze(content)
        result = {
            "loc": metrics.loc,
            "lloc": metrics.lloc,
            "sloc": metrics.sloc,
            "comments": metrics.comments,
            "multi": metrics.multi,
            "blank": metrics.blank,
        }
    except Exception:
        lines = content.splitlines()
        result = {
            "loc": len(lines),
            "lloc": len([line for line in lines if line.strip()]),
            "sloc": len([line for line in lines if line.strip() and not line.strip().startswith("#")]),
            "comments": len([line for line in lines if line.strip().startswith("#")]),
            "multi": 0,
            "blank": len([line for line in lines if not line.strip()]),
        }
    duplicate_lines = _duplicate_line_numbers(content)
    result["duplicate_non_empty_lines"] = len(duplicate_lines)
    result["duplicate_lines"] = duplicate_lines
    return result


def _python_cyclomatic(content: str) -> dict[str, Any]:
    try:
        blocks = cc_visit(content)
    except Exception as exc:
        return {"available": False, "error": str(exc), "blocks": [], "max_complexity": 0}

    normalized = [
        {
            "name": block.name,
            "line": block.lineno,
            "complexity": block.complexity,
            "rank": block.letter,
        }
        for block in blocks
    ]
    max_complexity = max((block["complexity"] for block in normalized), default=0)
    return {
        "available": True,
        "blocks": normalized,
        "max_complexity": max_complexity,
        "average_complexity": round(
            sum(block["complexity"] for block in normalized) / len(normalized), 2
        )
        if normalized
        else 0,
    }


def _safe_halstead(content: str) -> dict[str, Any]:
    try:
        report = h_visit(content).total
        return {
            "h1": report.h1,
            "h2": report.h2,
            "N1": report.N1,
            "N2": report.N2,
            "vocabulary": report.vocabulary,
            "length": report.length,
            "volume": round(report.volume, 2),
            "difficulty": round(report.difficulty, 2),
            "effort": round(report.effort, 2),
            "bugs": round(report.bugs, 4),
        }
    except Exception as exc:
        return {"available": False, "error": str(exc)}


def _python_ast_signals(content: str) -> dict[str, Any]:
    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        return {"syntax_error": str(exc)}

    functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    broad_excepts = [
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.ExceptHandler) and node.type is None
    ]
    return {
        "function_count": len(functions),
        "class_count": len(classes),
        "broad_except_lines": broad_excepts,
        "async_function_count": len([node for node in functions if isinstance(node, ast.AsyncFunctionDef)]),
    }


def _generic_complexity(content: str) -> dict[str, Any]:
    keywords = [" if ", " for ", " while ", " case ", " catch ", "&&", "||", "?"]
    count = sum(content.count(keyword) for keyword in keywords)
    return {
        "available": True,
        "estimated_decision_points": count,
        "max_complexity": min(1 + count, 50),
    }


def _generic_signals(content: str) -> dict[str, Any]:
    lines = content.splitlines()
    return {
        "long_lines": len([line for line in lines if len(line) > 120]),
        "todo_count": content.lower().count("todo"),
        "console_log_count": content.count("console.log"),
        "throw_count": content.count("throw "),
    }


def _duplicate_line_numbers(content: str) -> list[int]:
    seen: set[str] = set()
    duplicates: list[int] = []
    for number, line in enumerate(content.splitlines(), start=1):
        normalized = line.strip()
        if not normalized or len(normalized) < 12:
            continue
        if normalized in seen:
            duplicates.append(number)
        else:
            seen.add(normalized)
    return duplicates
