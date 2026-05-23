from __future__ import annotations

from pathlib import Path

from backend.utils.file_loader import read_small_text
from backend.utils.ignore_rules import IgnoreMatcher, is_binary_or_generated

MAX_TREE_ENTRIES = 700


def generate_repo_tree(workspace_root: str, annotate: bool = False) -> str:
    root = Path(workspace_root).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Workspace root does not exist: {workspace_root}")
    if not root.is_dir():
        raise ValueError(f"Workspace root is not a directory: {workspace_root}")

    matcher = IgnoreMatcher(root)
    lines = [f"{root.name}/"]
    counter = 0

    def walk(directory: Path, prefix: str = "") -> None:
        nonlocal counter
        if counter >= MAX_TREE_ENTRIES:
            return

        children = [
            child
            for child in sorted(directory.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
            if not matcher.ignored(child) and not is_binary_or_generated(child)
        ]
        for index, child in enumerate(children):
            if counter >= MAX_TREE_ENTRIES:
                lines.append(f"{prefix}... truncated")
                return
            counter += 1
            connector = "└── " if index == len(children) - 1 else "├── "
            child_prefix = "    " if index == len(children) - 1 else "│   "
            suffix = "/" if child.is_dir() else ""
            lines.append(f"{prefix}{connector}{child.name}{suffix}")
            if annotate and child.is_file():
                annotation = _annotation_for_file(child)
                if annotation:
                    lines.append(f"{prefix}{child_prefix}→ {annotation}")
            if child.is_dir():
                walk(child, prefix + child_prefix)

    walk(root)
    return "\n".join(lines)


def _annotation_for_file(path: Path) -> str | None:
    name = path.name.lower()
    if name in {"main.py", "app.py"}:
        return "Likely Python application entrypoint"
    if name == "package.json":
        return "Node package manifest and scripts"
    if name == "requirements.txt":
        return "Python dependency list"
    if name in {"dockerfile", "docker-compose.yml"}:
        return "Deployment/runtime configuration"

    content = read_small_text(path, max_bytes=12000)
    if not content:
        return None
    lowered = content.lower()
    if "fastapi(" in lowered:
        return "Defines a FastAPI application"
    if "anthropic" in lowered or "claude" in lowered:
        return "Handles Claude/AI interactions"
    if "router" in lowered and "@router" in lowered:
        return "Defines API routes"
    if "pytest" in lowered or "unittest" in lowered:
        return "Contains automated tests"
    return None

