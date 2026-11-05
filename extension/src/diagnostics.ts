import * as vscode from 'vscode';

interface Deduction {
  category: string;
  points: number;
  line: number | null;
  source: string;
  reason: string;
}

interface AiIssue {
  severity?: string;
  title?: string;
  explanation?: string;
  line?: number;
  verification?: string;
}

interface FileAnalysis {
  optimization_score?: { deductions?: Deduction[] };
  ai_review?: { detected_issues?: AiIssue[] };
}

const SOURCE = 'AI Senior Reviewer';

/**
 * Shows file analysis findings as squiggles in the editor and the Problems panel.
 * Tool findings come from the score deductions. AI issues are only added on lines
 * no tool flagged, and never as errors, because no tool confirmed them.
 */
export class ReviewDiagnostics implements vscode.Disposable {
  private readonly collection = vscode.languages.createDiagnosticCollection('aiSeniorReviewer');
  private readonly listeners: vscode.Disposable[];

  constructor() {
    // Line numbers go stale as soon as the file changes, so drop them until the next analysis.
    this.listeners = [
      vscode.workspace.onDidChangeTextDocument((event) => {
        if (event.contentChanges.length > 0) {
          this.collection.delete(event.document.uri);
        }
      }),
      vscode.workspace.onDidCloseTextDocument((document) => this.collection.delete(document.uri)),
    ];
  }

  show(document: vscode.TextDocument, analysis: FileAnalysis): void {
    const diagnostics: vscode.Diagnostic[] = [];
    const toolLines = new Set<number>();

    for (const deduction of analysis.optimization_score?.deductions ?? []) {
      const range = lineRange(document, deduction.line);
      if (!range) {
        continue; // whole-file deductions are listed in the sidebar instead
      }
      toolLines.add(deduction.line as number);
      const diagnostic = new vscode.Diagnostic(
        range,
        `${deduction.reason} (-${deduction.points} ${deduction.category})`,
        toolSeverity(deduction),
      );
      diagnostic.source = SOURCE;
      diagnostic.code = deduction.source;
      diagnostics.push(diagnostic);
    }

    for (const issue of analysis.ai_review?.detected_issues ?? []) {
      if (issue.line === undefined || toolLines.has(issue.line)) {
        continue;
      }
      const range = lineRange(document, issue.line);
      if (!range) {
        continue;
      }
      const message = [issue.title, issue.explanation].filter(Boolean).join(': ');
      const diagnostic = new vscode.Diagnostic(range, `${message} (AI suggestion)`, aiSeverity(issue.severity));
      diagnostic.source = SOURCE;
      diagnostic.code = 'ai';
      diagnostics.push(diagnostic);
    }

    this.collection.set(document.uri, diagnostics);
  }

  dispose(): void {
    this.listeners.forEach((listener) => listener.dispose());
    this.collection.dispose();
  }
}

function lineRange(document: vscode.TextDocument, line: number | null | undefined): vscode.Range | undefined {
  if (!line || line < 1 || line > document.lineCount) {
    return undefined;
  }
  const text = document.lineAt(line - 1);
  return new vscode.Range(line - 1, text.firstNonWhitespaceCharacterIndex, line - 1, text.range.end.character);
}

function toolSeverity(deduction: Deduction): vscode.DiagnosticSeverity {
  if (deduction.points <= 2) {
    return vscode.DiagnosticSeverity.Information;
  }
  // High/critical security issues (25+) and lint errors (18+) are errors; the rest are warnings.
  const errorThreshold = deduction.category === 'security' ? 25 : 18;
  return deduction.points >= errorThreshold ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning;
}

function aiSeverity(severity: string | undefined): vscode.DiagnosticSeverity {
  return severity === 'critical' || severity === 'high'
    ? vscode.DiagnosticSeverity.Warning
    : vscode.DiagnosticSeverity.Information;
}
