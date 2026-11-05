from __future__ import annotations

import os
import re
from pathlib import Path

from backend.analyzers.dependency_mapper import extract_imports
from backend.schemas import FileSummary
from backend.utils.ignore_rules import IgnoreMatcher, is_binary_or_generated

TEXT_EXTENSIONS = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascriptreact",
    ".ts": "typescript",
    ".tsx": "typescriptreact",
    ".json": "json",
    ".md": "markdown",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".ini": "ini",
    ".cfg": "ini",
    ".html": "html",
    ".css": "css",
    ".scss": "scss",
    ".sql": "sql",
    ".sh": "shellscript",
    ".ps1": "powershell",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".cs": "csharp",
}

IMPORTANT_NAME_HINTS = {
    "main",
    "app",
    "server",
    "index",
    "extension",
    "router",
    "routes",
    "service",
    "controller",
    "model",
    "schema",
    "config",
    "settings",
    "auth",
    "security",
    "database",
    "db",
}


def load_prioritized_files(workspace_root: str, max_files: int = 80) -> list[FileSummary]:
    root = Path(workspace_root).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Workspace root does not exist: {workspace_root}")
    matcher = IgnoreMatcher(root)
    candidates: list[tuple[int, Path]] = []

    # Prune ignored directories in place so os.walk never descends into
    # node_modules, .venv, .git, etc.
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = [name for name in dirnames if not matcher.ignored(current / name)]
        for filename in filenames:
            path = current / filename
            if matcher.ignored(path) or is_binary_or_generated(path):
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS and path.name.lower() not in {"dockerfile", "makefile"}:
                continue
            priority = _priority_for_path(path.relative_to(root))
            candidates.append((priority, path))

    selected = [path for _, path in sorted(candidates, key=lambda item: (item[0], str(item[1]).lower()))[:max_files]]
    summaries: list[FileSummary] = []
    for path in selected:
        relative = path.relative_to(root).as_posix()
        content = read_small_text(path, max_bytes=50000) or ""
        language = detect_language(relative, content)
        summaries.append(
            FileSummary(
                path=relative,
                language=language,
                size_bytes=path.stat().st_size,
                line_count=len(content.splitlines()),
                priority=_priority_for_path(path.relative_to(root)),
                summary=summarize_content(content),
                imports=extract_imports(relative, content, language),
            )
        )
    return summaries


def read_small_text(path: Path, max_bytes: int = 50000) -> str | None:
    try:
        if path.stat().st_size > max_bytes:
            raw = path.read_bytes()[:max_bytes]
        else:
            raw = path.read_bytes()
        if b"\x00" in raw:
            return None
        return raw.decode("utf-8", errors="replace")
    except OSError:
        return None


def detect_language(path: str, content: str = "") -> str:
    suffix = Path(path).suffix.lower()
    if suffix in TEXT_EXTENSIONS:
        return TEXT_EXTENSIONS[suffix]
    name = Path(path).name.lower()
    if name == "dockerfile":
        return "dockerfile"
    if content.lstrip().startswith("#!/usr/bin/env python"):
        return "python"
    return "plaintext"


def summarize_content(content: str) -> str:
    lines = content.splitlines()
    interesting: list[str] = []
    patterns = [
        r"^\s*(class|def|async def)\s+",
        r"^\s*(export\s+)?(function|class|const)\s+",
        r"^\s*@(?:app|router)\.",
        r"^\s*(import|from)\s+",
        r"^\s*(CREATE|ALTER)\s+",
    ]
    combined = re.compile("|".join(f"(?:{pattern})" for pattern in patterns), re.IGNORECASE)
    for line in lines:
        stripped = line.strip()
        if stripped and combined.search(line):
            interesting.append(stripped[:180])
        if len(interesting) >= 35:
            break
    if interesting:
        return "\n".join(interesting)
    return "\n".join(line.strip()[:180] for line in lines[:30] if line.strip())


def _priority_for_path(relative: Path) -> int:
    parts = [part.lower() for part in relative.parts]
    name = relative.name.lower()
    stem = relative.stem.lower()
    score = 50
    if stem in IMPORTANT_NAME_HINTS or any(hint in stem for hint in IMPORTANT_NAME_HINTS):
        score -= 25
    if any(part in {"src", "app", "backend", "server", "api", "services", "routes"} for part in parts):
        score -= 12
    if any(part in {"test", "tests", "__tests__"} or "test" in name or "spec" in name for part in parts):
        score -= 4
    if name in {"package.json", "pyproject.toml", "requirements.txt", "dockerfile", "docker-compose.yml"}:
        score -= 18
    if relative.suffix.lower() in {".md", ".json", ".yml", ".yaml"}:
        score += 5
    return max(0, score)

