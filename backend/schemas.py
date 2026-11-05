from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

# Bump when a response shape changes in a way existing extensions cannot read.
API_VERSION = 1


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


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    api_version: int
    read_only: bool
    ai_provider: str


class Deduction(BaseModel):
    category: str
    points: int
    line: int | None = Field(default=None, description="1-based line, or null when the deduction applies to the whole file.")
    source: str = Field(..., description="Tool and rule that produced the finding, e.g. \"bandit B307\".")
    reason: str


class Score(BaseModel):
    final: int = Field(..., ge=0, le=100)
    components: dict[str, int | str] = Field(..., description="Score per category, or \"N/A\" when not measured.")
    deductions: list[Deduction] = Field(default_factory=list, description="Every point lost, with its reason and line.")
    not_checked: dict[str, str] = Field(default_factory=dict, description="Why each N/A category was not measured.")
    method: str


class FileAnalysisResponse(BaseModel):
    type: Literal["file_analysis"]
    read_only: bool
    path: str
    language: str
    optimization_score: Score
    static_analysis: dict[str, Any]
    ai_review: dict[str, Any]


class RepoAnalysisResponse(BaseModel):
    type: Literal["repo_analysis"]
    read_only: bool
    workspace_root: str
    optimization_score: Score
    repo_tree: str
    dependency_summary: dict[str, Any]
    file_summaries: list[FileSummary]
    ai_review: dict[str, Any]


class RepoExplanationResponse(BaseModel):
    type: Literal["repo_explanation"]
    read_only: bool
    workspace_root: str
    repo_tree: str
    dependency_summary: dict[str, Any]
    architecture_explanation: dict[str, Any]

