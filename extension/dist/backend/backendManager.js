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
exports.BackendManager = exports.API_KEY_SECRET = void 0;
const vscode = __importStar(require("vscode"));
const fs = __importStar(require("fs"));
const path = __importStar(require("path"));
const child_process_1 = require("child_process");
const SERVICE_NAME = 'ai-senior-reviewer';
// Must match API_VERSION in backend/schemas.py.
const EXPECTED_API_VERSION = 1;
const HEALTH_TIMEOUT_MS = 2000;
const STARTUP_TIMEOUT_MS = 30000;
const POLL_INTERVAL_MS = 500;
const STOP_GRACE_MS = 3000;
const LOOPBACK_HOSTS = new Set(['127.0.0.1', 'localhost', '[::1]', '::1']);
exports.API_KEY_SECRET = 'aiSeniorReviewer.geminiApiKey';
/**
 * Starts the existing FastAPI backend on demand and reuses it when it is
 * already running. It only ever stops the process it started itself.
 */
class BackendManager {
    extensionPath;
    secrets;
    child;
    starting;
    output = vscode.window.createOutputChannel('AI Senior Reviewer');
    statusEmitter = new vscode.EventEmitter();
    onDidChangeStatus = this.statusEmitter.event;
    currentStatus = 'unknown';
    lastError;
    constructor(extensionPath, secrets) {
        this.extensionPath = extensionPath;
        this.secrets = secrets;
    }
    /** True when the running backend was started by this extension (and can be restarted by it). */
    get ownsProcess() {
        return this.child !== undefined;
    }
    /** Restarts the backend this extension started, e.g. so it picks up a new API key. */
    async restart() {
        await this.stop();
        await this.ensureRunning();
    }
    showLogs() {
        this.output.show(true);
    }
    get status() {
        return this.currentStatus;
    }
    /** Resolves when a healthy backend is reachable, starting one if allowed. */
    ensureRunning() {
        // Concurrent callers share one startup so only one process is ever spawned.
        if (!this.starting) {
            this.starting = this.ensure()
                .then(() => this.setStatus(this.child ? 'ready' : 'external'))
                .catch((error) => {
                this.setStatus('error', error instanceof Error ? error.message : String(error));
                throw error;
            })
                .finally(() => {
                this.starting = undefined;
            });
        }
        return this.starting;
    }
    /** Updates the status from a health check only; never starts anything. */
    async refreshStatus() {
        if (this.starting) {
            return;
        }
        const config = vscode.workspace.getConfiguration('aiSeniorReviewer');
        const state = await this.checkHealth(new URL(config.get('backendUrl', 'http://127.0.0.1:8787')).origin);
        if (state === 'ours') {
            this.setStatus(this.child ? 'ready' : 'external');
        }
        else if (state === 'down') {
            this.setStatus('stopped');
        }
        else {
            this.setStatus('error', state === 'incompatible' ? 'The running backend is a different version.' : 'Another service is using the backend port.');
        }
    }
    async dispose() {
        await this.stop();
        this.output.dispose();
        this.statusEmitter.dispose();
    }
    setStatus(status, error) {
        this.lastError = error;
        if (status !== this.currentStatus || error) {
            this.currentStatus = status;
            this.statusEmitter.fire(status);
        }
    }
    async ensure() {
        const config = vscode.workspace.getConfiguration('aiSeniorReviewer');
        const url = new URL(config.get('backendUrl', 'http://127.0.0.1:8787'));
        const baseUrl = url.origin;
        const state = await this.checkHealth(baseUrl);
        if (state === 'ours') {
            return;
        }
        if (state === 'incompatible') {
            throw new Error('The running backend is a different version from this extension. Restart the backend.');
        }
        const port = url.port || '80';
        if (state === 'other') {
            throw new Error(`Port ${port} is occupied by another service.`);
        }
        if (!config.get('autoStartBackend', true)) {
            throw new Error('Please start the backend manually before using the extension.');
        }
        if (!LOOPBACK_HOSTS.has(url.hostname)) {
            // Never launch a local process for a remote backend URL.
            throw new Error(`Cannot reach the backend at ${baseUrl}. Automatic startup only works for local backends.`);
        }
        const { projectRoot, python } = this.resolvePaths(config.get('backendProjectPath', ''));
        const apiKey = await this.secrets.get(exports.API_KEY_SECRET);
        this.setStatus('starting');
        await this.start(projectRoot, python, port, apiKey);
        await this.waitUntilHealthy(baseUrl);
    }
    resolvePaths(configuredPath) {
        const trimmed = configuredPath.trim();
        // Default: the extension lives in <project>/extension, so the project is one level up.
        // This is deliberately not the opened workspace, which may be a different project.
        const projectRoot = trimmed ? path.resolve(trimmed) : path.resolve(this.extensionPath, '..');
        if (!isDirectory(projectRoot)) {
            throw new Error('The configured backend project folder could not be found.');
        }
        if (!fs.existsSync(path.join(projectRoot, 'backend', 'main.py'))) {
            throw new Error('Configure the backend project path in VS Code settings.');
        }
        const python = process.platform === 'win32'
            ? path.join(projectRoot, '.venv', 'Scripts', 'python.exe')
            : path.join(projectRoot, '.venv', 'bin', 'python');
        if (!fs.existsSync(python)) {
            throw new Error('Python virtual environment not found. Please set up the project environment.');
        }
        return { projectRoot, python };
    }
    start(projectRoot, python, port, apiKey) {
        this.output.appendLine(`Starting backend: ${python} -m uvicorn backend.main:app --host 127.0.0.1 --port ${port}`);
        this.output.appendLine(`Working directory: ${projectRoot}`);
        // The key is passed only through the child's environment, never logged. It takes
        // priority over .env because the backend's load_dotenv() does not override it.
        this.output.appendLine(apiKey ? 'Gemini API key: from VS Code secret storage.' : 'Gemini API key: from the project .env file (if set).');
        const env = apiKey ? { ...process.env, GEMINI_API_KEY: apiKey } : process.env;
        return new Promise((resolve, reject) => {
            const child = (0, child_process_1.spawn)(python, ['-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', port], { cwd: projectRoot, env, shell: false, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
            this.child = child;
            child.stdout?.on('data', (data) => this.output.append(data.toString()));
            child.stderr?.on('data', (data) => this.output.append(data.toString()));
            child.once('spawn', () => resolve());
            child.once('error', (error) => {
                this.output.appendLine(`Backend process error: ${error.message}`);
                this.clear(child);
                reject(new Error('Backend could not start. Check the AI Senior Reviewer output logs.'));
            });
            child.once('exit', (code, signal) => {
                this.output.appendLine(`Backend exited (code=${code}, signal=${signal}).`);
                if (this.child === child) {
                    this.setStatus('stopped');
                }
                this.clear(child);
            });
        });
    }
    async waitUntilHealthy(baseUrl) {
        const deadline = Date.now() + STARTUP_TIMEOUT_MS;
        while (Date.now() < deadline) {
            if (!this.child) {
                throw new Error('Backend stopped unexpectedly. Please try again.');
            }
            if ((await this.checkHealth(baseUrl)) === 'ours') {
                return;
            }
            await delay(POLL_INTERVAL_MS);
        }
        await this.stop();
        throw new Error('Backend startup timed out.');
    }
    async checkHealth(baseUrl) {
        try {
            const response = await fetch(`${baseUrl}/health`, { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) });
            if (!response.ok) {
                return 'other';
            }
            const body = (await response.json());
            if (body.service !== SERVICE_NAME) {
                return 'other';
            }
            return body.api_version === EXPECTED_API_VERSION ? 'ours' : 'incompatible';
        }
        catch {
            return 'down';
        }
    }
    async stop() {
        const child = this.child;
        if (!child || child.exitCode !== null) {
            this.child = undefined;
            return;
        }
        const exited = new Promise((resolve) => child.once('exit', () => resolve()));
        child.kill();
        const timedOut = await Promise.race([exited.then(() => false), delay(STOP_GRACE_MS).then(() => true)]);
        if (timedOut) {
            child.kill('SIGKILL');
        }
        this.child = undefined;
    }
    clear(child) {
        if (this.child === child) {
            this.child = undefined;
        }
    }
}
exports.BackendManager = BackendManager;
function isDirectory(target) {
    try {
        return fs.statSync(target).isDirectory();
    }
    catch {
        return false;
    }
}
function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}
//# sourceMappingURL=backendManager.js.map