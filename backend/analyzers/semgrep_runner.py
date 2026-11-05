from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def run_semgrep_on_content(content: str, language: str, display_path: str) -> dict[str, Any]:
    if importlib.util.find_spec("semgrep") is None:
        return {"tool": "semgrep", "available": False, "error": "semgrep is not installed", "issues": []}

    suffix = Path(display_path).suffix or _suffix_for_language(language)
    with tempfile.TemporaryDirectory(prefix="ai-senior-reviewer-") as temp_dir:
        temp_path = Path(temp_dir) / f"review{suffix}"
        temp_path.write_text(content, encoding="utf-8")
        cmd = [sys.executable, "-m", "semgrep", "--config", "auto", "--json", "--quiet", str(temp_path)]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"tool": "semgrep", "available": False, "error": str(exc), "issues": []}

    if "No module named semgrep" in completed.stderr:
        return {"tool": "semgrep", "available": False, "error": completed.stderr.strip(), "issues": []}

    if not completed.stdout.strip():
        return {"tool": "semgrep", "available": True, "issues": [], "raw_error": completed.stderr[:1000]}

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {
            "tool": "semgrep",
            "available": True,
            "parse_error": completed.stdout[:1000],
            "issues": [],
        }

    issues = [
        {
            "severity": (item.get("extra", {}).get("severity") or "INFO").lower(),
            "check_id": item.get("check_id"),
            "message": item.get("extra", {}).get("message"),
            "line": item.get("start", {}).get("line"),
            "path": item.get("path"),
        }
        for item in payload.get("results", [])
    ]
    return {
        "tool": "semgrep",
        "available": True,
        "issue_count": len(issues),
        "issues": issues,
        "errors": payload.get("errors", []),
    }


def _suffix_for_language(language: str) -> str:
    return {
        "python": ".py",
        "javascript": ".js",
        "typescript": ".ts",
        "typescriptreact": ".tsx",
        "javascriptreact": ".jsx",
    }.get(language, ".txt")
