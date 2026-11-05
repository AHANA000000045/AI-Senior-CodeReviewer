import * as vscode from 'vscode';
import { BackendManager, BackendStatus } from './backend/backendManager';

export const MENU_COMMAND = 'aiSeniorReviewer.backendMenu';

const LOOK: Record<BackendStatus, { icon: string; tooltip: string; error?: boolean }> = {
  unknown: { icon: '$(circle-outline)', tooltip: 'Backend status not checked yet.' },
  starting: { icon: '$(sync~spin)', tooltip: 'Starting the backend…' },
  ready: { icon: '$(check)', tooltip: 'Backend running (started by this extension).' },
  external: { icon: '$(check)', tooltip: 'Backend running (started outside VS Code).' },
  stopped: { icon: '$(circle-slash)', tooltip: 'Backend not running. It starts automatically when you run an analysis.' },
  error: { icon: '$(error)', tooltip: 'Backend problem.', error: true },
};

/** Shows the backend state in the status bar; clicking it opens a small action menu. */
export class BackendStatusBar implements vscode.Disposable {
  private readonly item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 50);
  private readonly subscription: vscode.Disposable;

  constructor(private readonly manager: BackendManager) {
    this.item.command = MENU_COMMAND;
    this.subscription = manager.onDidChangeStatus(() => this.render());
    this.render();
    this.item.show();
  }

  dispose(): void {
    this.subscription.dispose();
    this.item.dispose();
  }

  private render(): void {
    const look = LOOK[this.manager.status];
    this.item.text = `${look.icon} AI Reviewer`;
    const detail = this.manager.status === 'error' && this.manager.lastError ? `\n${this.manager.lastError}` : '';
    this.item.tooltip = `AI Senior Reviewer: ${look.tooltip}${detail}\nClick for options.`;
    this.item.backgroundColor = look.error ? new vscode.ThemeColor('statusBarItem.errorBackground') : undefined;
  }
}

export async function showBackendMenu(manager: BackendManager): Promise<void> {
  const running = manager.status === 'ready' || manager.status === 'external';
  const actions: { label: string; run: () => unknown }[] = [];
  if (manager.ownsProcess) {
    actions.push({ label: '$(debug-restart) Restart backend', run: () => withProgress('Restarting backend…', () => manager.restart()) });
  } else if (!running) {
    actions.push({ label: '$(play) Start backend', run: () => withProgress('Starting backend…', () => manager.ensureRunning()) });
  }
  actions.push(
    { label: '$(output) Show backend logs', run: () => manager.showLogs() },
    { label: '$(key) Set Gemini API key', run: () => vscode.commands.executeCommand('aiSeniorReviewer.setApiKey') },
  );

  const picked = await vscode.window.showQuickPick(actions, { title: 'AI Senior Reviewer backend' });
  await picked?.run();
}

async function withProgress(title: string, task: () => Promise<void>): Promise<void> {
  try {
    await vscode.window.withProgress({ location: vscode.ProgressLocation.Notification, title }, task);
  } catch (error) {
    vscode.window.showErrorMessage(`AI Senior Reviewer: ${error instanceof Error ? error.message : String(error)}`);
  }
}
