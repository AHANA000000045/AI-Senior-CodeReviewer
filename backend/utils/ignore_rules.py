from __future__ import annotations

from pathlib import Path

import pathspec

DEFAULT_IGNORE_PATTERNS = [
    ".git/",
    "node_modules/",
    "dist/",
    "build/",
    "coverage/",
    ".next/",
    "venv/",
    ".venv/",
    "__pycache__/",
    ".pytest_cache/",
    ".mypy_cache/",
    ".ruff_cache/",
    "*.pyc",
    "*.pyo",
    "*.log",
    "*.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "*.min.js",
    "*.map",
    "*.generated.*",
    "*.gen.*",
]

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".class",
    ".jar",
    ".woff",
    ".woff2",
    ".ttf",
    ".mp4",
    ".mp3",
    ".wav",
}


class IgnoreMatcher:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        patterns = list(DEFAULT_IGNORE_PATTERNS)
        gitignore = self.root / ".gitignore"
        if gitignore.exists():
            try:
                patterns.extend(gitignore.read_text(encoding="utf-8").splitlines())
            except OSError:
                pass
        self.spec = pathspec.PathSpec.from_lines("gitwildmatch", patterns)

    def ignored(self, path: Path) -> bool:
        try:
            relative = path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return True
        if path.is_dir():
            relative += "/"
        return self.spec.match_file(relative)


def is_binary_or_generated(path: Path) -> bool:
    name = path.name.lower()
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return True
    if name.endswith(".generated") or ".generated." in name or ".gen." in name:
        return True
    return False

