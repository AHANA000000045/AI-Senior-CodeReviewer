// Tests BackendManager against the real project backend, outside VS Code.
// Run with `npm test`. Needs the project's .venv (see README "Backend Setup").
const { test, after } = require('node:test');
const assert = require('node:assert/strict');
const Module = require('module');
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');

const EXTENSION_DIR = path.resolve(__dirname, '..');
const settings = {};
const logs = [];

class EventEmitter {
  constructor() {
    this.listeners = [];
    this.event = (fn) => (this.listeners.push(fn), { dispose() {} });
  }
  fire(value) {
    this.listeners.forEach((fn) => fn(value));
  }
  dispose() {
    this.listeners = [];
  }
}

// Minimal stand-in for the `vscode` module, which only exists inside VS Code.
const vscodeStub = {
  EventEmitter,
  window: {
    createOutputChannel: () => ({ append: (s) => logs.push(String(s)), appendLine: (s) => logs.push(String(s)), show() {}, dispose() {} }),
  },
  workspace: {
    getConfiguration: () => ({ get: (key, fallback) => (key in settings ? settings[key] : fallback) }),
  },
};
const originalLoad = Module._load;
Module._load = function (request, ...rest) {
  return request === 'vscode' ? vscodeStub : originalLoad.call(this, request, ...rest);
};
const { BackendManager } = require(path.join(EXTENSION_DIR, 'dist', 'backend', 'backendManager.js'));

const managers = [];
const noSecrets = { get: async () => undefined };
function manager(port, extra = {}, secrets = noSecrets) {
  for (const key of Object.keys(settings)) delete settings[key];
  Object.assign(settings, { backendUrl: `http://127.0.0.1:${port}`, autoStartBackend: true, backendProjectPath: '' }, extra);
  logs.length = 0;
  const instance = new BackendManager(EXTENSION_DIR, secrets);
  managers.push(instance);
  return instance;
}

async function isUp(port) {
  try {
    return (await fetch(`http://127.0.0.1:${port}/health`, { signal: AbortSignal.timeout(1500) })).ok;
  } catch {
    return false;
  }
}

function fakeServer(port, body) {
  const server = http.createServer((req, res) => {
    res.setHeader('content-type', 'application/json');
    res.end(JSON.stringify(body));
  });
  return new Promise((resolve) => server.listen(port, '127.0.0.1', () => resolve(server)));
}

const startCount = () => logs.filter((line) => line.startsWith('Starting backend')).length;

after(async () => {
  await Promise.all(managers.map((m) => m.dispose()));
});

test('starts the backend when none is running, and stops it on dispose', async () => {
  const m = manager(8791);
  const statuses = [];
  m.onDidChangeStatus((status) => statuses.push(status));
  await m.refreshStatus();
  await m.ensureRunning();
  assert.ok(await isUp(8791));
  assert.deepEqual(statuses, ['stopped', 'starting', 'ready']);
  await m.dispose();
  assert.equal(await isUp(8791), false);
});

test('reports a backend started elsewhere as external, and failures as error', async () => {
  const owner = manager(8799);
  await owner.ensureRunning();
  const other = manager(8799);
  await other.refreshStatus();
  assert.equal(other.status, 'external');
  await owner.dispose();

  const disabled = manager(8799, { autoStartBackend: false });
  await assert.rejects(disabled.ensureRunning());
  assert.equal(disabled.status, 'error');
  assert.match(disabled.lastError, /start the backend manually/);
});

test('reuses a running backend instead of starting another', async () => {
  const owner = manager(8792);
  await owner.ensureRunning();
  const second = manager(8792);
  await second.ensureRunning();
  assert.equal(startCount(), 0);
  await second.dispose();
  assert.ok(await isUp(8792), 'dispose must not stop a backend it did not start');
  await owner.dispose();
});

test('concurrent requests start exactly one process', async () => {
  const m = manager(8793);
  await Promise.all([m.ensureRunning(), m.ensureRunning(), m.ensureRunning()]);
  assert.equal(startCount(), 1);
  await m.dispose();
});

test('refuses a backend with a different API version and leaves it running', async () => {
  const server = await fakeServer(8794, { status: 'ok', service: 'ai-senior-reviewer', api_version: 0 });
  try {
    await assert.rejects(manager(8794).ensureRunning(), /different version/);
    assert.ok(server.listening);
  } finally {
    server.close();
  }
});

test('does not touch another service on the port', async () => {
  const server = await fakeServer(8795, { service: 'something-else' });
  try {
    await assert.rejects(manager(8795).ensureRunning(), /occupied by another service/);
    assert.ok(server.listening);
  } finally {
    server.close();
  }
});

test('reports a missing project folder', async () => {
  await assert.rejects(manager(8796, { backendProjectPath: path.join(os.tmpdir(), 'asr-does-not-exist') }).ensureRunning(), /could not be found/);
});

test('reports a folder that is not the backend project, then a missing .venv', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'asr-test-'));
  try {
    await assert.rejects(manager(8796, { backendProjectPath: dir }).ensureRunning(), /Configure the backend project path/);
    fs.mkdirSync(path.join(dir, 'backend'));
    fs.writeFileSync(path.join(dir, 'backend', 'main.py'), '');
    await assert.rejects(manager(8796, { backendProjectPath: dir }).ensureRunning(), /virtual environment not found/);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('starts nothing when auto start is disabled', async () => {
  await assert.rejects(manager(8796, { autoStartBackend: false }).ensureRunning(), /start the backend manually/);
  assert.equal(await isUp(8796), false);
});

test('uses the stored API key without ever logging it, and restarts on request', async () => {
  const secret = 'test-secret-key-do-not-log';
  const m = manager(8798, {}, { get: async () => secret });
  await m.ensureRunning();
  assert.ok(m.ownsProcess);
  assert.ok(logs.some((line) => line.includes('from VS Code secret storage')));
  await m.restart();
  assert.ok(await isUp(8798));
  assert.equal(startCount(), 2);
  assert.ok(!logs.join('').includes(secret), 'the API key must never appear in logs');
  await m.dispose();
  assert.equal(m.ownsProcess, false);
});

test('never starts a local process for a remote URL', async () => {
  for (const key of Object.keys(settings)) delete settings[key];
  settings.backendUrl = 'http://example.invalid:8797';
  const m = new BackendManager(EXTENSION_DIR, noSecrets);
  managers.push(m);
  await assert.rejects(m.ensureRunning(), /only works for local/);
});
