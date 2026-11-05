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
exports.BackendStatusBar = exports.MENU_COMMAND = void 0;
exports.showBackendMenu = showBackendMenu;
const vscode = __importStar(require("vscode"));
exports.MENU_COMMAND = 'aiSeniorReviewer.backendMenu';
const LOOK = {
    unknown: { icon: '$(circle-outline)', tooltip: 'Backend status not checked yet.' },
    starting: { icon: '$(sync~spin)', tooltip: 'Starting the backend…' },
    ready: { icon: '$(check)', tooltip: 'Backend running (started by this extension).' },
    external: { icon: '$(check)', tooltip: 'Backend running (started outside VS Code).' },
    stopped: { icon: '$(circle-slash)', tooltip: 'Backend not running. It starts automatically when you run an analysis.' },
    error: { icon: '$(error)', tooltip: 'Backend problem.', error: true },
};
/** Shows the backend state in the status bar; clicking it opens a small action menu. */
class BackendStatusBar {
    manager;
    item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 50);
    subscription;
    constructor(manager) {
        this.manager = manager;
        this.item.command = exports.MENU_COMMAND;
        this.subscription = manager.onDidChangeStatus(() => this.render());
        this.render();
        this.item.show();
    }
    dispose() {
        this.subscription.dispose();
        this.item.dispose();
    }
    render() {
        const look = LOOK[this.manager.status];
        this.item.text = `${look.icon} AI Reviewer`;
        const detail = this.manager.status === 'error' && this.manager.lastError ? `\n${this.manager.lastError}` : '';
        this.item.tooltip = `AI Senior Reviewer: ${look.tooltip}${detail}\nClick for options.`;
        this.item.backgroundColor = look.error ? new vscode.ThemeColor('statusBarItem.errorBackground') : undefined;
    }
}
exports.BackendStatusBar = BackendStatusBar;
async function showBackendMenu(manager) {
    const running = manager.status === 'ready' || manager.status === 'external';
    const actions = [];
    if (manager.ownsProcess) {
        actions.push({ label: '$(debug-restart) Restart backend', run: () => withProgress('Restarting backend…', () => manager.restart()) });
    }
    else if (!running) {
        actions.push({ label: '$(play) Start backend', run: () => withProgress('Starting backend…', () => manager.ensureRunning()) });
    }
    actions.push({ label: '$(output) Show backend logs', run: () => manager.showLogs() }, { label: '$(key) Set Gemini API key', run: () => vscode.commands.executeCommand('aiSeniorReviewer.setApiKey') });
    const picked = await vscode.window.showQuickPick(actions, { title: 'AI Senior Reviewer backend' });
    await picked?.run();
}
async function withProgress(title, task) {
    try {
        await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title }, task);
    }
    catch (error) {
        vscode.window.showErrorMessage(`AI Senior Reviewer: ${error instanceof Error ? error.message : String(error)}`);
    }
}
//# sourceMappingURL=statusBar.js.map