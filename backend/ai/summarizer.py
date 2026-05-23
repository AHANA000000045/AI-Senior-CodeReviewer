from __future__ import annotations

from typing import Any

from backend.schemas import FileSummary


def build_repository_context(
    tree: str,
    files: list[FileSummary],
    dependencies: dict[str, Any],
) -> dict[str, Any]:
    return {
        "tree": tree,
        "dependency_summary": dependencies,
        "prioritized_files": [file.model_dump() for file in files],
        "context_policy": {
            "full_repository_sent": False,
            "strategy": (
                "Ignored generated/vendor/binary paths, prioritized entrypoints, config, "
                "service, route, model, and test files, and summarized file content."
            ),
        },
    }

