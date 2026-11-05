# Development Notes

How AI Senior Reviewer is developed and run, what has been fixed, and what is still open.

## 1. Daily development routine

1. Open the project in VS Code: either the `AI-Senior-CodeReviewer` folder, or its parent `Code Re viewer` folder.
2. Press **F5**. If asked, choose **Run AI Senior Reviewer Extension** (project folder) or **Start AI Senior Reviewer** (parent folder).
3. A second VS Code window opens with the project loaded. The extension starts the backend by itself; watch the **AI Reviewer** item at the bottom left change to ✓.
4. Open a file and run **AI Senior Reviewer: Analyze Current File** from the Command Palette (`Ctrl+Shift+P`).

After changing extension or Python code, press `Ctrl+Shift+F5` in the main window. This recompiles the extension and restarts the backend it manages.

If F5 shows "You don't have an extension for debugging Markdown", VS Code is not using the launch configuration: pick it in the **Run and Debug** panel (`Ctrl+Shift+D`), or check that the right folder is open.

## 2. First-time setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt   # remove the semgrep line on Windows first
cd extension
npm install
```

Then set the Gemini API key, either:
- **Preferred:** run **AI Senior Reviewer: Set Gemini API Key** in VS Code. It is stored encrypted in VS Code's secret storage and takes priority over `.env`.
- **Alternative:** copy `.env.example` to `.env` and set `GEMINI_API_KEY`. `.env` is git-ignored.

Never commit, paste or share real keys.

## 3. Tests

| Part | Command | Covers |
|---|---|---|
| Backend | `.\.venv\Scripts\python.exe -m pytest` (project root) | Scoring and deductions, AI verification, API formats, ignored folders, cache, JSON parsing, CORS |
| Extension | `npm test` (in `extension/`) | Backend auto-start and safety rules, API key handling, status changes, editor underlines |

Backend tests never call the AI provider: `tests/conftest.py` blanks the API keys and uses a throwaway cache. Extension tests start real backends on ports 8791–8799 and stop them afterwards; they need the project `.venv`.

## 4. How the main parts work

### 4.1 Backend auto-start (`extension/src/backend/backendManager.ts`)

- Checks `GET /health` first. It reuses a backend whose `service` is `ai-senior-reviewer` and whose `api_version` matches.
- Otherwise starts `.venv` Python with `uvicorn backend.main:app --host 127.0.0.1 --port 8787` (no shell, localhost only), and waits up to 30 seconds.
- Concurrent requests share one startup, so only one process is ever started.
- Only stops the process it started. It never kills a process because of its port, and never starts a local process for a remote `backendUrl`.
- Logs go to **View → Output → AI Senior Reviewer**. The API key is never logged.

Settings: `aiSeniorReviewer.backendProjectPath` (empty means the folder above `extension/`), `aiSeniorReviewer.autoStartBackend`, `aiSeniorReviewer.backendUrl`.

### 4.2 API format (`backend/schemas.py`)

Every endpoint has a fixed response model, and `/health` reports `api_version` (currently 1). Bump `API_VERSION` and `EXPECTED_API_VERSION` in `backendManager.ts` together when a response changes in a way older extensions cannot read. While the backend runs, the full format is documented at http://127.0.0.1:8787/docs.

### 4.3 Scoring (`backend/scoring/score_engine.py`)

- Each category starts at 100 and loses points for findings. Every lost point is listed in `deductions` with its category, points, line, tool and reason.
- Each problem is counted once. Pylint rules that repeat another category's finding on the same line (for example `eval-used` alongside Bandit B307) are dropped from lint.
- Categories that were not measured show `N/A`, are left out of the final score, and are explained in `not_checked`. A missing tool costs no points.
- Testability is `N/A` for now: it used to be derived from complexity alone, which double-counted the same functions.

### 4.4 AI review checking (`backend/ai/verify.py`)

- The AI receives the code with line numbers and must give a `line` and the exact `code` for each issue.
- Issues whose line does not exist, or whose code is not found on or within 2 lines of the cited line, are moved to `rejected_issues`.
- Kept issues are labelled **Confirmed by tool (…)** when a tool deduction exists on the same line, otherwise **AI suggestion**.
- This proves an issue points at real code. It cannot prove the AI's reasoning about that code is correct.

### 4.5 Editor features (`extension/src/`)

| File | Feature |
|---|---|
| `diagnostics.ts` | Findings as underlines and in the Problems panel. AI-only issues are never shown as errors. Underlines are cleared when the file is edited. |
| `statusBar.ts` | **AI Reviewer** status item; click to restart the backend, show logs or set the API key. |
| `extension.ts` | Sidebar, commands, and the **Set/Clear Gemini API Key** commands. |

## 5. Packaging

```powershell
cd extension
npm run package
```

This produces `ai-senior-reviewer-<version>.vsix` (git-ignored). Install it with **Extensions → … → Install from VSIX**. An installed extension does not live inside the project, so set **AI Senior Reviewer: Backend Project Path** to the project folder; the error message offers an **Open Settings** button when it is missing.

## 6. Where data is stored

| Data | Location |
|---|---|
| Cached AI reviews | `.review_cache.sqlite` in the project root (git-ignored). Contains AI answers, which may quote short lines of code and file paths. Delete it to force fresh reviews. |
| API key | VS Code secret storage, or `.env` (git-ignored) |
| Temporary file copies for Pylint and Bandit | System temp folder, deleted right after each run |

The analyzed file's content and tool results are sent to the AI provider (Google Gemini by default). On the free tier Google may use this data, so do not analyze confidential code with a free key.

## 7. History of fixes

### 7.1 Speed and reliability

| Problem | Fix |
|---|---|
| Repo analysis walked `.venv` and `node_modules` before ignoring them | Ignored folders are pruned while walking (`os.walk`) |
| Analyzers ran one after another and blocked the server | They run in parallel in worker threads |
| Every run repeated the AI call | AI answers are cached by input hash; failures are never cached |
| Gemini's hidden "thinking" tokens cut the JSON reply short | Thinking disabled, output cap raised to 8192 |
| Semgrep was launched even though it cannot install on Windows | Skipped instantly when not installed |

| Test | Before | After |
|---|---|---|
| Repo analysis, first run | 50s | 14.4s |
| Repo analysis, repeat run | 50s | 0.3s |
| Single file, first run | 19s | 11s |
| Single file, repeat run | 19s | 3.2s |

### 7.2 Accuracy

| Problem | Fix |
|---|---|
| Non-Python files got a fixed lint 85 and security 96 | Unmeasured categories are N/A |
| Missing Semgrep cost 4 security points | Missing tools cost nothing |
| Every `__init__.py` got a false Pylint naming warning from the temporary folder name | Temporary folder renamed to snake_case |
| The same problem lost points in two categories | Counted once, in the most relevant category |
| AI issues could name lines or code that do not exist | Checked and rejected (section 4.4) |

### 7.3 Developer experience and security

- The backend starts automatically; one F5 launches everything.
- CORS limited to `localhost` and `127.0.0.1` origins (was `*`).
- API key in VS Code secret storage.
- Permanent backend and extension tests.

## 8. Still open

- **Backend startup takes about 15 seconds**, so the first analysis after opening VS Code waits. Not yet investigated.
- **Retry on Gemini 503 "high demand" errors**, and clearer messages for quota errors.
- **Cache cleanup:** the review cache never expires.
- **Real testability score** from test coverage data.
- **Other languages:** only Python gets lint and security tools. ESLint for JavaScript/TypeScript is the next candidate.
- **Semgrep on Windows** needs WSL or Docker.
- **Server and DevOps (later, separate team):** hosting the backend, login, Docker, CI/CD, Marketplace publishing.

## 9. Environment limits

- Gemini free tier: a small daily request limit per project, and `503` errors at busy times.
- Semgrep does not install on Windows.
