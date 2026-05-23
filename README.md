# AI Senior Reviewer

A production-minded VS Code extension plus FastAPI backend that reviews code like a senior engineer without ever modifying user code.

The extension sends the current file or workspace path to a local FastAPI service. The backend combines deterministic static analysis with AI reasoning to produce suggestions, warnings, architectural insights, failure predictions, and test recommendations.

## Safety Contract

AI Senior Reviewer is read-only by design.

- It does not edit files.
- It does not commit changes.
- It does not rewrite source code.
- Static analyzers run on file content or temporary copies.
- Results are advisory: explanations, risks, recommendations, and tests.

## Project Layout

```text
backend/
  ai/
  analyzers/
  scoring/
  utils/
  main.py
extension/
  src/
  package.json
  tsconfig.json
requirements.txt
```

## Backend Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:AI_PROVIDER="gemini"
$env:GEMINI_API_KEY="your-gemini-api-key"
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8787
```

Optional but recommended command-line analyzers are installed through `requirements.txt`: Semgrep, Pylint, Bandit, and Radon. If one is unavailable, the backend records a warning and continues.

The default development provider is Gemini using `gemini-2.5-flash`, configurable with:

```powershell
$env:GEMINI_MODEL="gemini-2.5-flash"
```

For production Anthropic/Claude, switch the provider and set the Anthropic key:

```powershell
$env:AI_PROVIDER="anthropic"
$env:ANTHROPIC_API_KEY="your-anthropic-api-key"
$env:CLAUDE_MODEL="claude-sonnet-4-20250514"
```

You can also copy `.env.example` to `.env` for local development. `.env` is ignored by git and should never be committed.

## Extension Setup

```powershell
cd extension
npm install
npm run compile
```

Open the `extension/` folder in VS Code and press `F5` to launch an Extension Development Host.

If you opened the repository root instead, use the debugger configuration **Run AI Senior Reviewer Extension** and press `F5`.

Do not run `extension/dist/extension.js` with `node`. VS Code provides the special `vscode` runtime module only inside the Extension Host, so plain Node will fail with `Cannot find module 'vscode'`.

Commands:

- `AI Senior Reviewer: Analyze Current File`
- `AI Senior Reviewer: Analyze Repository`
- `AI Senior Reviewer: Explain Repository`

The sidebar is available in the Activity Bar under **AI Senior Reviewer**.

## Troubleshooting

If VS Code shows `AI Senior Reviewer: fetch failed`, the extension cannot reach the local FastAPI backend. Start it from the repository root:

```powershell
$env:AI_PROVIDER="gemini"
$env:GEMINI_API_KEY="your-gemini-api-key"
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8787
```

Check that it is alive:

```powershell
Invoke-RestMethod http://127.0.0.1:8787/health
```

## API Routes

- `GET /health`
- `POST /analyze/file`
- `POST /analyze/repo`
- `POST /explain/repo`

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

## MVP Phases

Phase 1 is implemented:

- Analyze current file
- Static optimization score
- Improvement suggestions
- Failure prediction
- Test suggestions

Phase 2 is implemented as a focused repository summary:

- Smart repo tree
- Dependency summary
- Architecture explanation
- Prioritized file summaries instead of blindly loading every file

Phase 3 placeholders are intentionally left out of the command surface:

- Git diff analysis
- PR review mode
- CI/CD integration
