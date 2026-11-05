# AI Senior Reviewer

A VS Code extension plus FastAPI backend that reviews code like a senior engineer without ever modifying user code.

The extension sends the current file, or the workspace path, to a local FastAPI service. The backend combines static analysis tools with AI reasoning to produce a score, findings, architectural insights, failure predictions and test recommendations. Every lost point and every AI finding points to a real line of code.

## Safety Contract

AI Senior Reviewer is read-only by design.

- It does not edit files.
- It does not commit changes.
- It does not rewrite source code.
- Static analyzers run on file content or temporary copies.
- Results are advisory: explanations, risks, recommendations, and tests.

## Features

- **Analyze Current File:** a score from 0 to 100. Every lost point shows its reason, line and tool (for example `-12 security · line 6 · bandit B307`). Each problem is counted once.
- **Underlines in the editor:** findings appear on the exact lines and in the Problems panel.
- **Checked AI findings:** each AI issue must cite a real line and quote its code. Issues are labelled **Confirmed by tool** or **AI suggestion**; claims that do not match the code are rejected.
- **Honest N/A:** categories a tool could not measure (for example lint on a JavaScript file) show N/A with the reason, instead of a made-up number.
- **Analyze Repository / Explain Repository:** architecture, risks and a smart file tree, skipping `node_modules`, `.venv` and other ignored folders.
- **Automatic backend:** the extension starts the backend when needed. The **AI Reviewer** status bar item shows whether it is running.
- **Caching:** repeat analyses of unchanged code return almost instantly.

Language support: Python gets full analysis (Pylint, Bandit, Radon). Other languages get basic complexity and duplication checks plus the AI review.

## Project Layout

```text
backend/
  ai/            AI clients, prompts, AI finding verification
  analyzers/     Pylint, Bandit, Semgrep, Radon, repo tree, dependencies
  scoring/       Score and deductions
  utils/         File loading and ignore rules
  cache.py       Local review cache
  main.py        FastAPI app
  schemas.py     Request/response formats and API version
extension/
  src/           Extension code (backend manager, diagnostics, status bar)
  test/          Extension tests
tests/           Backend tests
docs/            Development notes
```

## Setup

Requires Python 3.10+ and Node.js 18+ (Node.js 21+ to run the extension tests). Developed and tested with Python 3.14 and Node.js 24.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd extension
npm install
```

On Windows, remove the `semgrep` line from `requirements.txt` first: Semgrep does not support Windows. The backend skips it and reports it under **Not Checked**.

Then set your Gemini API key in one of two ways:

- **Recommended:** in VS Code, run **AI Senior Reviewer: Set Gemini API Key** from the Command Palette. The key is stored encrypted in VS Code and takes priority over `.env`.
- **Alternative:** copy `.env.example` to `.env` and set `GEMINI_API_KEY`. `.env` is git-ignored and must never be committed.

## Running During Development

1. Open the `AI-Senior-CodeReviewer` folder in VS Code.
2. Press **F5** (choose **Run AI Senior Reviewer Extension** if asked).
3. A second VS Code window opens with the project loaded, and the backend starts automatically.
4. Open a file and run **AI Senior Reviewer: Analyze Current File** (`Ctrl+Shift+P`).

After code changes, press `Ctrl+Shift+F5` in the main window.

Do not run `extension/dist/extension.js` with `node`. The `vscode` module only exists inside VS Code, so plain Node fails with `Cannot find module 'vscode'`.

To run the backend on its own instead:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8787 --reload
```

The extension reuses a backend that is already running.

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for how the parts work and what is still open.

## Commands

- `AI Senior Reviewer: Analyze Current File`
- `AI Senior Reviewer: Analyze Repository`
- `AI Senior Reviewer: Explain Repository`
- `AI Senior Reviewer: Set Gemini API Key`
- `AI Senior Reviewer: Clear Gemini API Key`

The sidebar is in the Activity Bar under **AI Senior Reviewer**. Click **AI Reviewer** in the status bar to restart the backend, view its logs or set the API key.

## Configuration

### VS Code settings

| Setting | Default | Purpose |
|---|---|---|
| `aiSeniorReviewer.backendProjectPath` | empty | Project folder containing `backend/` and `.venv/`. Empty means the folder above `extension/`, which works during development. Set it when using an installed `.vsix`. |
| `aiSeniorReviewer.autoStartBackend` | `true` | Start the backend automatically when needed. |
| `aiSeniorReviewer.backendUrl` | `http://127.0.0.1:8787` | Backend address. A remote address is never started locally. |

### Backend environment (`.env`)

| Variable | Default | Purpose |
|---|---|---|
| `AI_PROVIDER` | `gemini` | `gemini` or `anthropic` |
| `GEMINI_API_KEY` | none | Gemini key (the VS Code secret overrides it) |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model |
| `ANTHROPIC_API_KEY` | none | Anthropic key, when `AI_PROVIDER=anthropic` |
| `CLAUDE_MODEL` | `claude-sonnet-4-20250514` | Claude model |
| `REVIEW_CACHE_PATH` | `.review_cache.sqlite` | Location of the review cache |

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest        # backend, from the project root
cd extension; npm test                      # extension
```

Backend tests never call the AI provider. Extension tests start temporary backends on ports 8791–8799 and stop them afterwards.

## Packaging

```powershell
cd extension
npm run package
```

This creates `ai-senior-reviewer-<version>.vsix`. Install it with **Extensions → … → Install from VSIX**, then set `aiSeniorReviewer.backendProjectPath` to this project's folder.

## Troubleshooting

| Problem | What to do |
|---|---|
| The status bar shows an error | Hover over **AI Reviewer** for the reason, or click it and choose **Show backend logs**. |
| "Configure the backend project path" | Set `aiSeniorReviewer.backendProjectPath` to this project's folder (the error offers **Open Settings**). |
| "Python virtual environment not found" | Create `.venv` and install requirements (see Setup). |
| "The running backend is a different version" | Restart the backend: click **AI Reviewer** → **Restart backend**, or stop the backend you started by hand. |
| "Port 8787 is occupied by another service" | Another program uses the port. Free it, or change `aiSeniorReviewer.backendUrl`. |
| Gemini `429 RESOURCE_EXHAUSTED` | The daily free-tier limit is used up. Wait for the reset or use a paid key. |
| Gemini `503 UNAVAILABLE` | Google is busy. Try again shortly. |
| F5 asks to debug Markdown | Pick the launch configuration in **Run and Debug** (`Ctrl+Shift+D`). |

Check the backend directly:

```powershell
Invoke-RestMethod http://127.0.0.1:8787/health
```

## API

| Route | Purpose |
|---|---|
| `GET /health` | Service name, `api_version`, AI provider |
| `POST /analyze/file` | Score, deductions, static analysis and checked AI review for one file |
| `POST /analyze/repo` | Repository score, tree, dependencies, file summaries and AI review |
| `POST /explain/repo` | Architecture explanation |

Full request and response formats are at http://127.0.0.1:8787/docs while the backend runs.

Example file analysis request:

```json
{
  "path": "src/service.py",
  "language": "python",
  "workspace_root": "C:/repo",
  "content": "def hello():\n    return 'world'\n"
}
```

Example repository request:

```json
{
  "workspace_root": "C:/repo",
  "max_files": 80
}
```

## Privacy

The analyzed file's content and tool results are sent to the AI provider (Google Gemini by default). On the free tier Google may use this data, so do not analyze confidential code with a free key. Cached AI answers are stored locally in `.review_cache.sqlite`, which is git-ignored.

## Roadmap

Done: file and repository review, speed fixes and caching, automatic backend, evidence-based scoring, checked AI findings, editor underlines, status bar, secure API key storage, tests and `.vsix` packaging.

Next:

- Faster backend startup (currently about 15 seconds).
- Retry on Gemini busy errors and cache cleanup.
- Real testability score from test coverage.
- ESLint for JavaScript/TypeScript.
- Git diff review of changed lines only.
- Later, by the server/DevOps team: hosted backend, login, Docker, CI/CD, Marketplace publishing.
