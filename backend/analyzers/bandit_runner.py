from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def run_bandit_on_content(content: str, language: str, display_path: str) -> dict[str, Any]:
    if language not in {"python", "py"} and not display_path.endswith(".py"):
        return {"tool": "bandit", "skipped": True, "reason": "Bandit only supports Python."}

    with tempfile.TemporaryDirectory(prefix="ai-senior-reviewer-") as temp_dir:
        temp_path = Path(temp_dir) / (Path(display_path).name or "review.py")
        temp_path.write_text(content, encoding="utf-8")
        cmd = [sys.executable, "-m", "bandit", "-q", "-f", "json", str(temp_path)]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"tool": "bandit", "available": False, "error": str(exc), "issues": []}

    if not completed.stdout.strip():
        return {"tool": "bandit", "available": True, "issues": [], "raw_error": completed.stderr}

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {
            "tool": "bandit",
            "available": True,
            "parse_error": completed.stdout[:1000],
            "issues": [],
        }

    issues = [
        {
            "severity": item.get("issue_severity", "UNKNOWN").lower(),
            "confidence": item.get("issue_confidence", "UNKNOWN").lower(),
            "test_id": item.get("test_id"),
            "message": item.get("issue_text"),
            "line": item.get("line_number"),
        }
        for item in payload.get("results", [])
    ]
    return {
        "tool": "bandit",
        "available": True,
        "issue_count": len(issues),
        "issues": issues,
        "metrics": payload.get("metrics", {}),
    }

