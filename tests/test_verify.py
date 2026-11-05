from backend.ai.prompts import number_lines
from backend.ai.verify import verify_file_review

CONTENT = '"""Runner."""\n\n\ndef run(expr):\n    """Evaluate."""\n    return eval(expr)\n'
SCORE = {"deductions": [{"line": 6, "source": "bandit B307"}]}


def verify(*issues):
    result = verify_file_review({"detected_issues": list(issues)}, CONTENT, SCORE)
    return result["detected_issues"], result["rejected_issues"]


def test_issue_on_tool_flagged_line_is_confirmed():
    (kept,), _ = verify({"title": "eval", "line": 6, "code": "return eval(expr)"})
    assert kept["verification"] == "Confirmed by tool (bandit B307)"


def test_issue_without_tool_finding_is_ai_suggestion():
    (kept,), _ = verify({"title": "naming", "line": 4, "code": "def run(expr):"})
    assert kept["verification"] == "AI suggestion"


def test_slightly_wrong_line_is_corrected():
    (kept,), _ = verify({"title": "eval", "line": 5, "code": "return eval(expr)"})
    assert kept["line"] == 6


def test_copied_line_number_prefix_is_tolerated():
    (kept,), _ = verify({"title": "def", "line": 4, "code": "4 | def run(expr):"})
    assert kept["line"] == 4


def test_invented_or_unlocatable_issues_are_rejected():
    kept, rejected = verify(
        {"title": "missing line", "line": 99, "code": "return eval(expr)"},
        {"title": "invented code", "line": 6, "code": "os.system(cmd)"},
        {"title": "no line", "code": "return eval(expr)"},
        {"title": "no code", "line": 6},
    )
    assert kept == []
    assert [r["title"] for r in rejected] == ["missing line", "invented code", "no line", "no code"]
    assert all(r["rejected_because"] for r in rejected)


def test_reviews_without_issue_list_pass_through():
    review = {"available": False, "message": "AI unavailable"}
    assert verify_file_review(review, CONTENT, SCORE) == review


def test_number_lines():
    assert number_lines("a\nb") == "1 | a\n2 | b"
