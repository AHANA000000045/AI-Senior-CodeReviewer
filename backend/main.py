from __future__ import annotations

import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from backend import cache
from backend.cache import is_cacheable, make_key
from backend.ai.review_client import build_review_client
from backend.ai.verify import verify_file_review
from backend.ai.summarizer import build_repository_context
from backend.analyzers.bandit_runner import run_bandit_on_content
from backend.analyzers.complexity import analyze_complexity
from backend.analyzers.dependency_mapper import map_dependencies
from backend.analyzers.pylint_runner import run_pylint_on_content
from backend.analyzers.repo_tree import generate_repo_tree
from backend.analyzers.semgrep_runner import run_semgrep_on_content
from backend.schemas import (
    API_VERSION,
    FileAnalysisRequest,
    FileAnalysisResponse,
    HealthResponse,
    RepoAnalysisRequest,
    RepoAnalysisResponse,
    RepoExplanationResponse,
)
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
    # The extension calls the API from Node (no CORS involved); only allow local pages.
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

review_client = build_review_client()


@app.get("/health", response_model=HealthResponse)
def health() -> dict:
    return {
        "status": "ok",
        "service": "ai-senior-reviewer",
        "api_version": API_VERSION,
        "read_only": True,
        "ai_provider": review_client.provider,
    }


@app.post("/analyze/file", response_model=FileAnalysisResponse)
async def analyze_file(request: FileAnalysisRequest) -> dict:
    language = request.language or detect_language(request.path, request.content)
    complexity, pylint, bandit, semgrep = await asyncio.gather(
        asyncio.to_thread(analyze_complexity, request.content, language),
        asyncio.to_thread(run_pylint_on_content, request.content, language, request.path),
        asyncio.to_thread(run_bandit_on_content, request.content, language, request.path),
        asyncio.to_thread(run_semgrep_on_content, request.content, language, request.path),
    )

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
    # "v2": the prompt now asks for line + code per issue; older cached reviews lack them.
    cache_key = make_key("file", "v2", review_client.provider, request.path, language, request.content)
    ai_review = cache.get(cache_key)
    if ai_review is None:
        ai_review = await review_client.review_file(
            path=request.path,
            language=language,
            content=request.content,
            static_analysis=static_analysis,
            score=score,
        )
        if is_cacheable(ai_review):
            cache.put(cache_key, ai_review)
    # The raw review is cached; verification is re-run so it always matches current scoring.
    ai_review = verify_file_review(ai_review, request.content, score)

    return {
        "type": "file_analysis",
        "read_only": True,
        "path": request.path,
        "language": language,
        "optimization_score": score,
        "static_analysis": static_analysis,
        "ai_review": ai_review,
    }


@app.post("/analyze/repo", response_model=RepoAnalysisResponse)
async def analyze_repo(request: RepoAnalysisRequest) -> dict:
    try:
        tree, files = await asyncio.gather(
            asyncio.to_thread(generate_repo_tree, request.workspace_root),
            asyncio.to_thread(load_prioritized_files, request.workspace_root, request.max_files),
        )
        dependencies = await asyncio.to_thread(map_dependencies, request.workspace_root, files)
        repo_context = build_repository_context(tree, files, dependencies)
        score = calculate_repo_score(files, dependencies)
        cache_key = make_key("repo", review_client.provider, repo_context, score)
        ai_review = cache.get(cache_key)
        if ai_review is None:
            ai_review = await review_client.review_repository(repo_context, score)
            if is_cacheable(ai_review):
                cache.put(cache_key, ai_review)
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


@app.post("/explain/repo", response_model=RepoExplanationResponse)
async def explain_repo(request: RepoAnalysisRequest) -> dict:
    try:
        tree, files = await asyncio.gather(
            asyncio.to_thread(generate_repo_tree, request.workspace_root, True),
            asyncio.to_thread(load_prioritized_files, request.workspace_root, request.max_files),
        )
        dependencies = await asyncio.to_thread(map_dependencies, request.workspace_root, files)
        repo_context = build_repository_context(tree, files, dependencies)
        cache_key = make_key("explain", review_client.provider, repo_context)
        explanation = cache.get(cache_key)
        if explanation is None:
            explanation = await review_client.explain_repository(repo_context)
            if is_cacheable(explanation):
                cache.put(cache_key, explanation)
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
