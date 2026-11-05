"use strict";
var __createBinding = (this && this.__createBinding) || (Object.create ? (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    var desc = Object.getOwnPropertyDescriptor(m, k);
    if (!desc || ("get" in desc ? !m.__esModule : desc.writable || desc.configurable)) {
      desc = { enumerable: true, get: function() { return m[k]; } };
    }
    Object.defineProperty(o, k2, desc);
}) : (function(o, m, k, k2) {
    if (k2 === undefined) k2 = k;
    o[k2] = m[k];
}));
var __setModuleDefault = (this && this.__setModuleDefault) || (Object.create ? (function(o, v) {
    Object.defineProperty(o, "default", { enumerable: true, value: v });
}) : function(o, v) {
    o["default"] = v;
});
var __importStar = (this && this.__importStar) || (function () {
    var ownKeys = function(o) {
        ownKeys = Object.getOwnPropertyNames || function (o) {
            var ar = [];
            for (var k in o) if (Object.prototype.hasOwnProperty.call(o, k)) ar[ar.length] = k;
            return ar;
        };
        return ownKeys(o);
    };
    return function (mod) {
        if (mod && mod.__esModule) return mod;
        var result = {};
        if (mod != null) for (var k = ownKeys(mod), i = 0; i < k.length; i++) if (k[i] !== "default") __createBinding(result, mod, k[i]);
        __setModuleDefault(result, mod);
        return result;
    };
})();
Object.defineProperty(exports, "__esModule", { value: true });
exports.activate = activate;
exports.deactivate = deactivate;
const vscode = __importStar(require("vscode"));
const backendManager_1 = require("./backend/backendManager");
const diagnostics_1 = require("./diagnostics");
const statusBar_1 = require("./statusBar");
let backendManager;
function activate(context) {
    backendManager = new backendManager_1.BackendManager(context.extensionPath, context.secrets);
    const manager = backendManager;
    const diagnostics = new diagnostics_1.ReviewDiagnostics();
    const provider = new ReviewerViewProvider(context.extensionUri, backendManager, diagnostics);
    const statusBar = new statusBar_1.BackendStatusBar(manager);
    if (context.extensionMode === vscode.ExtensionMode.Development) {
        // While developing (F5), warm the backend up immediately. Failures show in the
        // status bar; the analysis commands still report them to the user.
        manager.ensureRunning().catch(() => undefined);
    }
    else {
        // Installed: only check whether a backend is already up; start it on first analysis.
        manager.refreshStatus().catch(() => undefined);
    }
    context.subscriptions.push(diagnostics, statusBar, vscode.commands.registerCommand(statusBar_1.MENU_COMMAND, () => (0, statusBar_1.showBackendMenu)(manager)), vscode.window.registerWebviewViewProvider(ReviewerViewProvider.viewType, provider), vscode.commands.registerCommand('aiSeniorReviewer.analyzeFile', () => provider.runAction('analyzeFile')), vscode.commands.registerCommand('aiSeniorReviewer.analyzeRepo', () => provider.runAction('analyzeRepo')), vscode.commands.registerCommand('aiSeniorReviewer.explainRepo', () => provider.runAction('explainRepo')), vscode.commands.registerCommand('aiSeniorReviewer.setApiKey', () => setApiKey(context.secrets, manager)), vscode.commands.registerCommand('aiSeniorReviewer.clearApiKey', () => clearApiKey(context.secrets, manager)));
}
async function setApiKey(secrets, manager) {
    const key = await vscode.window.showInputBox({
        title: 'AI Senior Reviewer: Gemini API Key',
        prompt: 'Paste your Gemini API key. It is stored encrypted in VS Code secret storage, not in a file.',
        password: true,
        ignoreFocusOut: true,
        validateInput: (value) => (value.trim() ? undefined : 'The key cannot be empty.'),
    });
    if (key === undefined) {
        return;
    }
    await secrets.store(backendManager_1.API_KEY_SECRET, key.trim());
    await applyKeyChange(manager, 'Gemini API key saved.');
}
async function clearApiKey(secrets, manager) {
    await secrets.delete(backendManager_1.API_KEY_SECRET);
    await applyKeyChange(manager, 'Gemini API key removed from VS Code; the project .env file is used instead.');
}
async function applyKeyChange(manager, message) {
    if (!manager.ownsProcess) {
        vscode.window.showInformationMessage(`${message} It takes effect the next time the extension starts the backend.`);
        return;
    }
    try {
        await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title: 'Restarting AI Senior Reviewer backend…' }, () => manager.restart());
        vscode.window.showInformationMessage(`${message} The backend was restarted to use it.`);
    }
    catch (error) {
        vscode.window.showErrorMessage(`AI Senior Reviewer: ${error instanceof Error ? error.message : String(error)}`);
    }
}
async function deactivate() {
    await backendManager?.dispose();
    backendManager = undefined;
}
class ReviewerViewProvider {
    extensionUri;
    backend;
    diagnostics;
    static viewType = 'aiSeniorReviewer.sidebar';
    view;
    constructor(extensionUri, backend, diagnostics) {
        this.extensionUri = extensionUri;
        this.backend = backend;
        this.diagnostics = diagnostics;
    }
    resolveWebviewView(webviewView) {
        this.view = webviewView;
        webviewView.webview.options = {
            enableScripts: true,
            localResourceRoots: [this.extensionUri],
        };
        webviewView.webview.html = this.getHtml(webviewView.webview);
        webviewView.webview.onDidReceiveMessage(async (message) => {
            if (message?.command === 'analyzeFile') {
                await this.runAction('analyzeFile');
            }
            if (message?.command === 'analyzeRepo') {
                await this.runAction('analyzeRepo');
            }
            if (message?.command === 'explainRepo') {
                await this.runAction('explainRepo');
            }
        });
    }
    async runAction(action) {
        if (!this.view) {
            await vscode.commands.executeCommand('aiSeniorReviewer.sidebar.focus');
        }
        this.post({ type: 'loading', action });
        try {
            const result = await this.execute(action);
            this.post({ type: 'result', action, payload: result });
        }
        catch (error) {
            const message = error instanceof Error ? error.message : String(error);
            this.post({ type: 'error', action, message });
            // An installed extension cannot find the backend project on its own; offer the setting.
            const pathProblem = /backend project (path|folder)|virtual environment not found/.test(message);
            const choice = await vscode.window.showErrorMessage(`AI Senior Reviewer: ${message}`, ...(pathProblem ? ['Open Settings'] : ['Show Logs']));
            if (choice === 'Open Settings') {
                await vscode.commands.executeCommand('workbench.action.openSettings', 'aiSeniorReviewer.backendProjectPath');
            }
            else if (choice === 'Show Logs') {
                this.backend.showLogs();
            }
        }
    }
    async execute(action) {
        await this.backend.ensureRunning();
        const backendUrl = getBackendUrl();
        if (action === 'analyzeFile') {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                throw new Error('Open a file before running analysis.');
            }
            const document = editor.document;
            const version = document.version;
            const workspaceRoot = vscode.workspace.getWorkspaceFolder(document.uri)?.uri.fsPath;
            const result = await postJson(`${backendUrl}/analyze/file`, {
                path: workspaceRoot ? vscode.workspace.asRelativePath(document.uri) : document.uri.fsPath,
                language: document.languageId,
                workspace_root: workspaceRoot,
                content: document.getText(),
            });
            // Skip squiggles if the file was edited while the analysis ran: the lines no longer match.
            if (document.version === version) {
                this.diagnostics.show(document, result);
            }
            return result;
        }
        const workspaceRoot = getWorkspaceRoot();
        const endpoint = action === 'analyzeRepo' ? '/analyze/repo' : '/explain/repo';
        return postJson(`${backendUrl}${endpoint}`, {
            workspace_root: workspaceRoot,
            max_files: 80,
        });
    }
    post(message) {
        this.view?.webview.postMessage(message);
    }
    getHtml(webview) {
        const nonce = getNonce();
        return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'nonce-${nonce}';">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>AI Senior Reviewer</title>
  <style>
    :root {
      color-scheme: light dark;
      --border: color-mix(in srgb, var(--vscode-foreground) 18%, transparent);
      --muted: color-mix(in srgb, var(--vscode-foreground) 68%, transparent);
      --panel: color-mix(in srgb, var(--vscode-editor-background) 92%, var(--vscode-foreground) 8%);
      --accent: var(--vscode-textLink-foreground);
      --warn: #d97706;
      --risk: #dc2626;
    }
    body {
      margin: 0;
      padding: 12px;
      color: var(--vscode-foreground);
      background: var(--vscode-sideBar-background);
      font-family: var(--vscode-font-family);
      font-size: var(--vscode-font-size);
      line-height: 1.45;
    }
    .toolbar {
      display: grid;
      gap: 8px;
      margin-bottom: 12px;
    }
    button {
      width: 100%;
      min-height: 32px;
      border: 1px solid var(--border);
      border-radius: 6px;
      color: var(--vscode-button-foreground);
      background: var(--vscode-button-background);
      cursor: pointer;
      font: inherit;
    }
    button.secondary {
      color: var(--vscode-foreground);
      background: transparent;
    }
    button:hover {
      background: var(--vscode-button-hoverBackground);
    }
    .status {
      margin: 10px 0;
      color: var(--muted);
    }
    .score {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
      padding: 10px;
      border: 1px solid var(--border);
      border-radius: 8px;
      background: var(--panel);
      margin-bottom: 10px;
    }
    .score strong {
      font-size: 28px;
      color: var(--accent);
    }
    details {
      border: 1px solid var(--border);
      border-radius: 8px;
      margin: 8px 0;
      background: var(--panel);
    }
    summary {
      cursor: pointer;
      padding: 9px 10px;
      font-weight: 600;
    }
    .section {
      padding: 0 10px 10px;
    }
    .item {
      border-top: 1px solid var(--border);
      padding: 8px 0;
    }
    .item:first-child {
      border-top: 0;
    }
    .label {
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
    }
    pre {
      white-space: pre-wrap;
      word-break: break-word;
      font-size: 12px;
      padding: 8px;
      border-radius: 6px;
      background: var(--vscode-textCodeBlock-background);
      overflow: auto;
    }
    .error {
      color: var(--risk);
    }
    .empty {
      color: var(--muted);
      padding: 16px 2px;
    }
  </style>
</head>
<body>
  <div class="toolbar">
    <button id="analyzeFile">Analyze Current File</button>
    <button id="analyzeRepo" class="secondary">Analyze Repository</button>
    <button id="explainRepo" class="secondary">Explain Repository</button>
  </div>
  <div id="status" class="status">Ready. Reviews are advisory and read-only.</div>
  <main id="results" class="empty">Run an analysis to see engineering findings.</main>
  <script nonce="${nonce}">
    const vscode = acquireVsCodeApi();
    const results = document.getElementById('results');
    const status = document.getElementById('status');

    document.getElementById('analyzeFile').addEventListener('click', () => send('analyzeFile'));
    document.getElementById('analyzeRepo').addEventListener('click', () => send('analyzeRepo'));
    document.getElementById('explainRepo').addEventListener('click', () => send('explainRepo'));

    function send(command) {
      vscode.postMessage({ command });
    }

    window.addEventListener('message', (event) => {
      const message = event.data;
      if (message.type === 'loading') {
        status.textContent = labelFor(message.action) + ' running...';
        results.className = 'empty';
        results.textContent = 'Collecting static signals and senior-review context.';
      }
      if (message.type === 'error') {
        status.textContent = 'Review failed';
        results.className = 'error';
        results.textContent = message.message;
      }
      if (message.type === 'result') {
        status.textContent = labelFor(message.action) + ' complete';
        results.className = '';
        renderResult(message.payload);
      }
    });

    function labelFor(action) {
      return {
        analyzeFile: 'File analysis',
        analyzeRepo: 'Repository analysis',
        explainRepo: 'Repository explanation'
      }[action] || 'Review';
    }

    function renderResult(payload) {
      const score = payload.optimization_score?.final;
      const blocks = [];
      if (typeof score === 'number') {
        blocks.push('<div class="score"><span>Optimization Score</span><strong>' + escapeHtml(score) + '</strong></div>');
      }
      blocks.push(section('Score Breakdown', payload.optimization_score?.components));
      blocks.push(section('Why This Score', scoreDeductions(payload)));
      blocks.push(section('Not Checked', payload.optimization_score?.not_checked));
      blocks.push(section('Required Attention', requiredAttention(payload)));
      blocks.push(section('Complexity Hotspots', complexityHotspots(payload)));
      blocks.push(section('Security Findings', securityFindings(payload)));
      blocks.push(section('Lint Findings', lintFindings(payload)));
      if (payload.type === 'repo_explanation') {
        const explanation = payload.architecture_explanation || {};
        blocks.push(section('Architecture Summary', explanation.architecture_summary || explanation.message));
        blocks.push(section('Major Components', explanation.major_components));
        blocks.push(section('Patterns Detected', explanation.patterns_detected));
        blocks.push(section('Dependency Flow', explanation.dependency_flow));
        blocks.push(section('Potential Risks', explanation.potential_risks));
        blocks.push(section('Recommended Questions', explanation.recommended_next_questions));
        blocks.push(section('AI Provider Status', {
          provider: explanation.provider,
          model: explanation.model,
          available: explanation.available,
          message: explanation.message,
          confidence: explanation.confidence,
        }));
      }
      blocks.push(section('Summary', payload.ai_review?.executive_summary || payload.ai_review?.message || payload.architecture_explanation?.architecture_summary || payload.architecture_explanation?.message));
      blocks.push(section('Detected Issues', payload.ai_review?.detected_issues));
      blocks.push(section('Rejected AI Claims (could not be matched to the code)', payload.ai_review?.rejected_issues, false));
      blocks.push(section('Warnings And Risks', payload.ai_review?.potential_risks || payload.ai_review?.failure_predictions || payload.architecture_explanation?.potential_risks));
      blocks.push(section('Suggested Improvements', payload.ai_review?.suggested_improvements || payload.ai_review?.maintainability_notes));
      blocks.push(section('Recommended Tests', payload.ai_review?.recommended_tests));
      blocks.push(section('Architecture', payload.ai_review?.architecture || payload.architecture_explanation?.major_components || payload.architecture_explanation));
      if (payload.repo_tree) {
        blocks.push(section('Smart Repo Tree', payload.repo_tree));
      }
      blocks.push(section('Static Analysis Details', payload.static_analysis || payload.dependency_summary || payload.optimization_score, false));
      blocks.push(section('Raw Response', payload, false));
      results.innerHTML = blocks.filter(Boolean).join('') || '<div class="empty">The backend returned no displayable review data.</div>';
    }

    function scoreDeductions(payload) {
      const deductions = payload.optimization_score?.deductions;
      if (!Array.isArray(deductions)) {
        return undefined;
      }
      if (deductions.length === 0) {
        return 'No points lost: the tools found nothing to deduct.';
      }
      return deductions.map((item) => (
        '-' + item.points + '  ' + item.category + ' · ' +
        (item.line ? 'line ' + item.line : 'whole file') + ' · ' + item.source + '\\n' + item.reason
      ));
    }

    function requiredAttention(payload) {
      const items = [];
      const score = payload.optimization_score?.final;
      if (typeof score === 'number' && score < 60) {
        items.push({ severity: 'high', title: 'Low optimization score', explanation: 'Focus on the highest-complexity functions, security findings, and test gaps first.' });
      }
      const hotspots = complexityHotspots(payload);
      if (hotspots.length > 0) {
        items.push({ severity: 'high', title: 'Complexity risk', explanation: 'Functions with high cyclomatic complexity are harder to test and more likely to hide production failures.', evidence: hotspots.map((item) => item.name + ' line ' + item.line + ' complexity ' + item.complexity).join('; ') });
      }
      const security = securityFindings(payload);
      if (security.length > 0) {
        items.push({ severity: 'high', title: 'Security findings present', explanation: 'Review Bandit/Semgrep findings before changing behavior.', evidence: security.length + ' finding(s)' });
      }
      const aiMessage = payload.ai_review?.available === false ? payload.ai_review?.message : undefined;
      if (aiMessage) {
        items.push({ severity: 'medium', title: 'AI reasoning unavailable', explanation: aiMessage });
      }
      return items;
    }

    function complexityHotspots(payload) {
      const blocks = payload.static_analysis?.complexity?.cyclomatic?.blocks || [];
      return blocks
        .filter((item) => Number(item.complexity || 0) >= 10)
        .sort((a, b) => Number(b.complexity || 0) - Number(a.complexity || 0))
        .slice(0, 8)
        .map((item) => ({
          name: item.name,
          line: item.line,
          complexity: item.complexity,
          risk: Number(item.complexity || 0) >= 20 ? 'very high' : 'high',
        }));
    }

    function securityFindings(payload) {
      const bandit = payload.static_analysis?.security?.bandit?.issues || [];
      const semgrep = payload.static_analysis?.security?.semgrep?.issues || [];
      return bandit.concat(semgrep).slice(0, 12);
    }

    function lintFindings(payload) {
      return (payload.static_analysis?.lint?.messages || [])
        .filter((item) => ['fatal', 'error', 'warning'].includes(String(item.type || '').toLowerCase()))
        .slice(0, 12);
    }

    function section(title, value, open = true) {
      if (
        value === undefined ||
        value === null ||
        (Array.isArray(value) && value.length === 0) ||
        (typeof value === 'object' && !Array.isArray(value) && Object.values(value).every((item) => item === undefined || item === null || (Array.isArray(item) && item.length === 0)))
      ) {
        return '';
      }
      return '<details ' + (open ? 'open' : '') + '><summary>' + escapeHtml(title) + '</summary><div class="section">' + renderValue(value) + '</div></details>';
    }

    function renderValue(value) {
      if (typeof value === 'string') {
        return '<pre>' + escapeHtml(value) + '</pre>';
      }
      if (Array.isArray(value)) {
        return value.map((item) => '<div class="item">' + renderValue(item) + '</div>').join('');
      }
      if (typeof value === 'object') {
        return Object.entries(value).map(([key, item]) => (
          '<div class="item"><div class="label">' + escapeHtml(key.split('_').join(' ')) + '</div>' + renderValue(item) + '</div>'
        )).join('');
      }
      return escapeHtml(String(value));
    }

    function escapeHtml(value) {
      return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }
  </script>
</body>
</html>`;
    }
}
function getWorkspaceRoot() {
    const folder = vscode.workspace.workspaceFolders?.[0];
    if (!folder) {
        throw new Error('Open a workspace folder before running repository analysis.');
    }
    return folder.uri.fsPath;
}
function getBackendUrl() {
    const configured = vscode.workspace
        .getConfiguration('aiSeniorReviewer')
        .get('backendUrl', 'http://127.0.0.1:8787');
    return configured.replace(/\/$/, '');
}
async function postJson(url, body) {
    let response;
    try {
        response = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });
    }
    catch (error) {
        const cause = error instanceof Error ? error.message : String(error);
        throw new Error(`Cannot reach AI Senior Reviewer backend at ${new URL(url).origin}. ` +
            `Start it with: uvicorn backend.main:app --reload --host 127.0.0.1 --port 8787. ` +
            `Original error: ${cause}`);
    }
    const text = await response.text();
    let payload = text;
    try {
        payload = text ? JSON.parse(text) : {};
    }
    catch {
        payload = text;
    }
    if (!response.ok) {
        const detail = typeof payload === 'object' && payload && 'detail' in payload ? payload.detail : payload;
        throw new Error(`Backend ${response.status}: ${JSON.stringify(detail)}`);
    }
    return payload;
}
function getNonce() {
    const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    let value = '';
    for (let i = 0; i < 32; i += 1) {
        value += chars.charAt(Math.floor(Math.random() * chars.length));
    }
    return value;
}
//# sourceMappingURL=extension.js.map