// Tests how analysis results become editor squiggles, using a stand-in for `vscode`.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const Module = require('module');
const path = require('path');

const Severity = { Error: 0, Warning: 1, Information: 2, Hint: 3 };
const collections = [];
const listeners = {};

class Range {
  constructor(startLine, startChar, endLine, endChar) {
    Object.assign(this, { startLine, startChar, endLine, endChar });
  }
}
class Diagnostic {
  constructor(range, message, severity) {
    Object.assign(this, { range, message, severity });
  }
}

const vscodeStub = {
  Range,
  Diagnostic,
  DiagnosticSeverity: Severity,
  languages: {
    createDiagnosticCollection: () => {
      const entries = new Map();
      const collection = {
        set: (uri, list) => entries.set(uri, list),
        get: (uri) => entries.get(uri),
        delete: (uri) => entries.delete(uri),
        dispose() {},
      };
      collections.push(collection);
      return collection;
    },
  },
  workspace: {
    onDidChangeTextDocument: (fn) => ((listeners.change = fn), { dispose() {} }),
    onDidCloseTextDocument: (fn) => ((listeners.close = fn), { dispose() {} }),
  },
};
const originalLoad = Module._load;
Module._load = function (request, ...rest) {
  return request === 'vscode' ? vscodeStub : originalLoad.call(this, request, ...rest);
};
const { ReviewDiagnostics } = require(path.resolve(__dirname, '..', 'dist', 'diagnostics.js'));

function fakeDocument(text) {
  const lines = text.split('\n');
  return {
    uri: 'file:///sample.py',
    lineCount: lines.length,
    lineAt: (index) => ({
      firstNonWhitespaceCharacterIndex: lines[index].length - lines[index].trimStart().length,
      range: { end: { character: lines[index].length } },
    }),
  };
}

const SAMPLE = 'import os\n\ndef run(expr):\n    return eval(expr)\n\ndef rm(name):\n    os.system("rm " + name)';

function analysis(deductions, issues = []) {
  return { optimization_score: { deductions }, ai_review: { detected_issues: issues } };
}

function render(result) {
  const reviewer = new ReviewDiagnostics();
  const document = fakeDocument(SAMPLE);
  reviewer.show(document, result);
  return { list: collections.at(-1).get(document.uri), document, collection: collections.at(-1) };
}

test('tool findings become squiggles on the right line, skipping indentation', () => {
  const { list } = render(analysis([{ category: 'security', points: 12, line: 4, source: 'bandit B307', reason: 'eval' }]));
  assert.equal(list.length, 1);
  assert.deepEqual(list[0].range, new Range(3, 4, 3, 21));
  assert.equal(list[0].code, 'bandit B307');
  assert.equal(list[0].severity, Severity.Warning);
});

test('severity follows how serious the finding is', () => {
  const { list } = render(
    analysis([
      { category: 'security', points: 25, line: 7, source: 'bandit B605', reason: 'shell' },
      { category: 'lint', points: 18, line: 3, source: 'pylint undefined-variable', reason: 'undefined' },
      { category: 'lint', points: 2, line: 1, source: 'pylint convention', reason: 'naming' },
    ]),
  );
  assert.deepEqual(list.map((d) => d.severity), [Severity.Error, Severity.Error, Severity.Information]);
});

test('whole-file and out-of-range findings are not drawn', () => {
  const { list } = render(
    analysis([
      { category: 'complexity', points: 1, line: null, source: 'radon', reason: 'average' },
      { category: 'lint', points: 8, line: 99, source: 'pylint x', reason: 'bad line' },
    ]),
  );
  assert.equal(list.length, 0);
});

test('AI-only issues are shown softly and never duplicate a tool finding', () => {
  const { list } = render(
    analysis(
      [{ category: 'security', points: 12, line: 4, source: 'bandit B307', reason: 'eval' }],
      [
        { severity: 'critical', title: 'eval', line: 4 },
        { severity: 'critical', title: 'Command injection', line: 7 },
        { severity: 'low', title: 'Naming', line: 3 },
      ],
    ),
  );
  assert.equal(list.length, 3);
  const ai = list.filter((d) => d.code === 'ai');
  assert.deepEqual(ai.map((d) => d.severity), [Severity.Warning, Severity.Information]);
  assert.ok(ai.every((d) => d.message.endsWith('(AI suggestion)')));
});

test('squiggles are removed when the file is edited or closed', () => {
  const { document, collection } = render(analysis([{ category: 'lint', points: 8, line: 4, source: 'p', reason: 'r' }]));
  listeners.change({ document, contentChanges: [{}] });
  assert.equal(collection.get(document.uri), undefined);

  const second = render(analysis([{ category: 'lint', points: 8, line: 4, source: 'p', reason: 'r' }]));
  listeners.close(second.document);
  assert.equal(second.collection.get(second.document.uri), undefined);
});
