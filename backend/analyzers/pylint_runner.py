from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def run_pylint_on_content(content: str, language: str, display_path: str) -> dict[str, Any]:
    if language not in {"python", "py"} and not display_path.endswith(".py"):
        return {"tool": "pylint", "skipped": True, "reason": "Pylint only supports Python."}

    # Pylint names __init__.py modules after their folder, so the prefix must be
    # snake_case or every package file gets a false invalid-name warning.
    with tempfile.TemporaryDirectory(prefix="ai_senior_reviewer_") as temp_dir:
        temp_path = Path(temp_dir) / (Path(display_path).name or "review.py")
        temp_path.write_text(content, encoding="utf-8")
        cmd = [
            sys.executable,
            "-m",
            "pylint",
            "--output-format=json",
            "--reports=n",
            str(temp_path),
        ]
        try:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"tool": "pylint", "available": False, "error": str(exc), "messages": []}

    stdout = completed.stdout.strip()
    if not stdout:
        return {
            "tool": "pylint",
            "available": True,
            "messages": [],
            "returncode": completed.returncode,
            "raw_error": completed.stderr[:1000],
        }

    try:
        messages = json.loads(stdout)
    except json.JSONDecodeError:
        return {
            "tool": "pylint",
            "available": True,
            "parse_error": stdout[:1000],
            "messages": [],
        }

    normalized = [
        {
            "type": item.get("type"),
            "symbol": item.get("symbol"),
            "message": item.get("message"),
            "line": item.get("line"),
            "column": item.get("column"),
        }
        for item in messages
    ]
    return {
        "tool": "pylint",
        "available": True,
        "message_count": len(normalized),
        "messages": normalized,
    }

