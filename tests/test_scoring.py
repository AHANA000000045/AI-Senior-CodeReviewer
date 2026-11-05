from backend.schemas import Score
from backend.scoring.score_engine import calculate_file_score


def python_complexity(blocks=(), loc=10, comments=1, broad_except_lines=(), duplicate_lines=()):
    max_complexity = max((b["complexity"] for b in blocks), default=0)
    average = sum(b["complexity"] for b in blocks) / len(blocks) if blocks else 0
    return {
        "raw": {"loc": loc, "comments": comments, "duplicate_lines": list(duplicate_lines)},
        "cyclomatic": {"blocks": list(blocks), "max_complexity": max_complexity, "average_complexity": average},
        "maintainability_signals": {
            "function_count": len(blocks),
            "class_count": 0,
            "broad_except_lines": list(broad_except_lines),
        },
    }


def static(lint_messages=(), bandit_issues=(), complexity=None, language="python"):
    python = language == "python"
    return {
        "language": language,
        "complexity": complexity or python_complexity(),
        "lint": {"tool": "pylint", "available": True, "messages": list(lint_messages)}
        if python
        else {"tool": "pylint", "skipped": True, "reason": "Pylint only supports Python."},
        "security": {
            "bandit": {"tool": "bandit", "available": True, "issues": list(bandit_issues)}
            if python
            else {"tool": "bandit", "skipped": True, "reason": "Bandit only supports Python."},
            "semgrep": {"tool": "semgrep", "available": False, "error": "semgrep is not installed", "issues": []},
        },
    }


def test_clean_file_scores_100_with_no_deductions():
    score = calculate_file_score(static())
    assert score["final"] == 100
    assert score["deductions"] == []
    Score.model_validate(score)


def test_missing_tool_costs_no_points():
    # semgrep is unavailable in every case here; security must still be 100.
    assert calculate_file_score(static())["components"]["security"] == 100


def test_unmeasured_categories_are_na_and_explained():
    score = calculate_file_score(static(language="javascript"))
    assert score["components"]["lint"] == "N/A"
    assert score["components"]["security"] == "N/A"
    assert score["components"]["testability"] == "N/A"
    assert {"lint", "bandit", "semgrep", "testability"} <= score["not_checked"].keys()


def test_each_category_equals_100_minus_its_deductions():
    score = calculate_file_score(
        static(
            lint_messages=[{"type": "error", "symbol": "undefined-variable", "message": "x", "line": 3}],
            bandit_issues=[{"severity": "high", "test_id": "B602", "message": "shell", "line": 9}],
            complexity=python_complexity(
                blocks=[{"name": "f", "line": 2, "complexity": 12}],
                broad_except_lines=[5],
                duplicate_lines=[7, 8],
            ),
        )
    )
    for category, value in score["components"].items():
        if value == "N/A":
            continue
        lost = sum(d["points"] for d in score["deductions"] if d["category"] == category)
        assert value == max(0, 100 - lost), category


def test_deductions_carry_line_source_and_reason():
    score = calculate_file_score(
        static(bandit_issues=[{"severity": "medium", "test_id": "B307", "message": "eval", "line": 6}])
    )
    (deduction,) = score["deductions"]
    assert deduction == {
        "points": 12,
        "line": 6,
        "source": "bandit B307",
        "reason": "eval (severity: medium)",
        "category": "security",
    }


def test_same_problem_is_not_counted_twice():
    score = calculate_file_score(
        static(
            lint_messages=[{"type": "warning", "symbol": "eval-used", "message": "Use of eval", "line": 6}],
            bandit_issues=[{"severity": "medium", "test_id": "B307", "message": "eval", "line": 6}],
        )
    )
    assert [d["category"] for d in score["deductions"]] == ["security"]
    assert score["components"]["lint"] == 100


def test_overlap_rule_only_applies_on_the_same_line():
    score = calculate_file_score(
        static(
            lint_messages=[{"type": "warning", "symbol": "eval-used", "message": "Use of eval", "line": 20}],
            bandit_issues=[{"severity": "medium", "test_id": "B307", "message": "eval", "line": 6}],
        )
    )
    assert sorted(d["category"] for d in score["deductions"]) == ["lint", "security"]
