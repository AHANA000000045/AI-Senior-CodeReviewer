from __future__ import annotations

from pydantic import BaseModel, Field


class FileAnalysisRequest(BaseModel):
    path: str = Field(..., description="Display path for the analyzed file.")
    content: str = Field(..., description="Current unsaved or saved file content.")
    language: str | None = Field(default=None, description="Optional VS Code language id.")
    workspace_root: str | None = Field(default=None, description="Workspace root, if available.")


class RepoAnalysisRequest(BaseModel):
    workspace_root: str = Field(..., description="Absolute workspace root path.")
    max_files: int = Field(default=80, ge=5, le=250)


class FileSummary(BaseModel):
    path: str
    language: str
    size_bytes: int
    line_count: int
    priority: int
    summary: str
    imports: list[str] = Field(default_factory=list)

