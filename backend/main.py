from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from backend.ai.review_client import build_review_client
from backend.ai.summarizer import build_repository_context
from backend.analyzers.bandit_runner import run_bandit_on_content
from backend.analyzers.complexity import analyze_complexity
from backend.analyzers.dependency_mapper import map_dependencies
from backend.analyzers.pylint_runner import run_pylint_on_content
from backend.analyzers.repo_tree import generate_repo_tree
from backend.analyzers.semgrep_runner import run_semgrep_on_content
from backend.schemas import FileAnalysisRequest, RepoAnalysisRequest
from backend.scoring.score_engine import calculate_file_score, calculate_repo_score
from backend.utils.file_loader import detect_language, load_prioritized_files

load_dotenv()

app = FastAPI(
    title="AI Senior Reviewer API",
    version="0.1.0",
    description="Read-only senior engineering review API for VS Code.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

review_client = build_review_client()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "ai-senior-reviewer",
        "read_only": True,
        "ai_provider": review_client.provider,
    }


@app.post("/analyze/file")
async def analyze_file(request: FileAnalysisRequest) -> dict:
    language = request.language or detect_language(request.path, request.content)
    complexity = analyze_complexity(request.content, language)
    pylint = run_pylint_on_content(request.content, language, request.path)
    bandit = run_bandit_on_content(request.content, language, request.path)
    semgrep = run_semgrep_on_content(request.content, language, request.path)

    static_analysis = {
        "language": language,
        "complexity": complexity,
        "lint": pylint,
        "security": {
            "bandit": bandit,
            "semgrep": semgrep,
        },
    }

    score = calculate_file_score(static_analysis)
    ai_review = await review_client.review_file(
        path=request.path,
        language=language,
        content=request.content,
        static_analysis=static_analysis,
        score=score,
    )

    return {
        "type": "file_analysis",
        "read_only": True,
        "path": request.path,
        "language": language,
        "optimization_score": score,
        "static_analysis": static_analysis,
        "ai_review": ai_review,
    }


@app.post("/analyze/repo")
async def analyze_repo(request: RepoAnalysisRequest) -> dict:
    try:
        tree = generate_repo_tree(request.workspace_root)
        files = load_prioritized_files(request.workspace_root, max_files=request.max_files)
        dependencies = map_dependencies(request.workspace_root, files)
        repo_context = build_repository_context(tree, files, dependencies)
        score = calculate_repo_score(files, dependencies)
        ai_review = await review_client.review_repository(repo_context, score)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "type": "repo_analysis",
        "read_only": True,
        "workspace_root": request.workspace_root,
        "optimization_score": score,
        "repo_tree": tree,
        "dependency_summary": dependencies,
        "file_summaries": [file.model_dump() for file in files],
        "ai_review": ai_review,
    }


@app.post("/explain/repo")
async def explain_repo(request: RepoAnalysisRequest) -> dict:
    try:
        tree = generate_repo_tree(request.workspace_root, annotate=True)
        files = load_prioritized_files(request.workspace_root, max_files=request.max_files)
        dependencies = map_dependencies(request.workspace_root, files)
        repo_context = build_repository_context(tree, files, dependencies)
        explanation = await review_client.explain_repository(repo_context)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "type": "repo_explanation",
        "read_only": True,
        "workspace_root": request.workspace_root,
        "repo_tree": tree,
        "dependency_summary": dependencies,
        "architecture_explanation": explanation,
    }
