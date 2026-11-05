# AI Senior Reviewer

Read-only code review inside VS Code. It combines static analysis tools (Pylint, Bandit, Radon) with an AI review, and never edits your code.

## Features

- **Analyze Current File**: a score where every lost point shows its reason, line and tool.
- **Underlines in the editor**: findings appear on the exact lines and in the Problems panel.
- **Checked AI findings**: each AI issue must point to real code. It is labelled "Confirmed by tool" or "AI suggestion"; claims that do not match the code are rejected.
- **Analyze Repository** and **Explain Repository**: architecture and risk overview.
- **Status bar item**: shows whether the backend is running. Click it to restart, view logs, or set the API key.

## Requirements

This extension uses the AI Senior CodeReviewer backend, which runs locally:

1. Get the AI Senior CodeReviewer project and set up its Python environment (`.venv`) as described in its README.
2. In VS Code settings, set **AI Senior Reviewer: Backend Project Path** to that project's folder.
3. Run **AI Senior Reviewer: Set Gemini API Key** from the Command Palette.

The backend then starts automatically on your first analysis.

## Settings

| Setting | Default | Purpose |
|---|---|---|
| `aiSeniorReviewer.backendProjectPath` | empty | Folder of the AI Senior CodeReviewer project (contains `backend/` and `.venv/`). |
| `aiSeniorReviewer.autoStartBackend` | `true` | Start the backend automatically when needed. |
| `aiSeniorReviewer.backendUrl` | `http://127.0.0.1:8787` | Backend address. Remote addresses are never started locally. |

## Privacy

The analyzed file's content and the tool results are sent to the configured AI provider (Google Gemini by default). Do not analyze confidential code with a free-tier API key. The API key is stored in VS Code's encrypted secret storage.
