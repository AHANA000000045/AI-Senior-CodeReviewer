from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas import API_VERSION

client = TestClient(app)

EVAL_FILE = '"""Runner."""\n\n\ndef run(expr):\n    """Evaluate."""\n    return eval(expr)\n'


def make_project(root):
    (root / "backend").mkdir()
    (root / "backend" / "main.py").write_text("from fastapi import FastAPI\napp = FastAPI()\n")
    (root / "requirements.txt").write_text("fastapi\n")
    return str(root)


def test_health_reports_service_and_version():
    body = client.get("/health").json()
    assert body["service"] == "ai-senior-reviewer"
    assert body["api_version"] == API_VERSION


def test_analyze_file_scores_real_findings_with_lines():
    response = client.post("/analyze/file", json={"path": "svc/run.py", "language": "python", "content": EVAL_FILE})
    assert response.status_code == 200
    body = response.json()
    assert body["type"] == "file_analysis"
    security = [d for d in body["optimization_score"]["deductions"] if d["category"] == "security"]
    assert security and security[0]["line"] == 6


def test_analyze_file_without_ai_key_still_returns_static_results():
    body = client.post("/analyze/file", json={"path": "a.py", "content": "x = 1\n"}).json()
    assert body["ai_review"]["available"] is False
    assert isinstance(body["optimization_score"]["final"], int)


def test_bad_request_is_rejected():
    assert client.post("/analyze/file", json={"path": "x.py"}).status_code == 422


def test_analyze_and_explain_repo(tmp_path):
    root = make_project(tmp_path)
    repo = client.post("/analyze/repo", json={"workspace_root": root, "max_files": 10})
    assert repo.status_code == 200 and repo.json()["type"] == "repo_analysis"
    explain = client.post("/explain/repo", json={"workspace_root": root, "max_files": 10})
    assert explain.status_code == 200 and explain.json()["type"] == "repo_explanation"


def test_missing_repo_returns_404(tmp_path):
    response = client.post("/analyze/repo", json={"workspace_root": str(tmp_path / "nope"), "max_files": 10})
    assert response.status_code == 404


def test_cors_allows_only_local_origins():
    local = client.get("/health", headers={"Origin": "http://localhost:3000"})
    remote = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert local.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in remote.headers
