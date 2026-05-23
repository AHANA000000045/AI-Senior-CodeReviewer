from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

from backend.schemas import FileSummary


def map_dependencies(workspace_root: str, files: list[FileSummary]) -> dict[str, Any]:
    root = Path(workspace_root)
    package_json = _load_package_json(root)
    imports_by_file = {file.path: file.imports for file in files if file.imports}
    external_imports = sorted(
        {
            import_name
            for imports in imports_by_file.values()
            for import_name in imports
            if not import_name.startswith(".")
        }
    )
    return {
        "package_json": package_json,
        "imports_by_file": imports_by_file,
        "external_imports": external_imports[:100],
        "entrypoint_candidates": _entrypoint_candidates(files),
    }


def extract_imports(path: str, content: str, language: str) -> list[str]:
    if language in {"python", "py"}:
        return _python_imports(content)
    if language in {"javascript", "typescript", "javascriptreact", "typescriptreact", "js", "ts"}:
        return _js_imports(content)
    return []


def _python_imports(content: str) -> list[str]:
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            prefix = "." * node.level
            imports.add(f"{prefix}{node.module}".strip())
    return sorted(imports)


def _js_imports(content: str) -> list[str]:
    imports = set(re.findall(r"from\s+['\"]([^'\"]+)['\"]", content))
    imports.update(re.findall(r"import\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", content))
    imports.update(re.findall(r"require\(\s*['\"]([^'\"]+)['\"]\s*\)", content))
    return sorted(imports)


def _load_package_json(root: Path) -> dict[str, Any] | None:
    path = root / "package.json"
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"present": True, "parse_error": True}
    return {
        "name": payload.get("name"),
        "scripts": payload.get("scripts", {}),
        "dependencies": sorted((payload.get("dependencies") or {}).keys()),
        "devDependencies": sorted((payload.get("devDependencies") or {}).keys()),
    }


def _entrypoint_candidates(files: list[FileSummary]) -> list[str]:
    hints = ("main.", "app.", "server.", "index.", "extension.", "manage.py", "pyproject.toml")
    return [file.path for file in files if Path(file.path).name.startswith(hints)][:30]

