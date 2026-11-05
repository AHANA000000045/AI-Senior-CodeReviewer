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
exports.ReviewDiagnostics = void 0;
const vscode = __importStar(require("vscode"));
const SOURCE = 'AI Senior Reviewer';
/**
 * Shows file analysis findings as squiggles in the editor and the Problems panel.
 * Tool findings come from the score deductions. AI issues are only added on lines
 * no tool flagged, and never as errors, because no tool confirmed them.
 */
class ReviewDiagnostics {
    collection = vscode.languages.createDiagnosticCollection('aiSeniorReviewer');
    listeners;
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
    show(document, analysis) {
        const diagnostics = [];
        const toolLines = new Set();
        for (const deduction of analysis.optimization_score?.deductions ?? []) {
            const range = lineRange(document, deduction.line);
            if (!range) {
                continue; // whole-file deductions are listed in the sidebar instead
            }
            toolLines.add(deduction.line);
            const diagnostic = new vscode.Diagnostic(range, `${deduction.reason} (-${deduction.points} ${deduction.category})`, toolSeverity(deduction));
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
    dispose() {
        this.listeners.forEach((listener) => listener.dispose());
        this.collection.dispose();
    }
}
exports.ReviewDiagnostics = ReviewDiagnostics;
function lineRange(document, line) {
    if (!line || line < 1 || line > document.lineCount) {
        return undefined;
    }
    const text = document.lineAt(line - 1);
    return new vscode.Range(line - 1, text.firstNonWhitespaceCharacterIndex, line - 1, text.range.end.character);
}
function toolSeverity(deduction) {
    if (deduction.points <= 2) {
        return vscode.DiagnosticSeverity.Information;
    }
    // High/critical security issues (25+) and lint errors (18+) are errors; the rest are warnings.
    const errorThreshold = deduction.category === 'security' ? 25 : 18;
    return deduction.points >= errorThreshold ? vscode.DiagnosticSeverity.Error : vscode.DiagnosticSeverity.Warning;
}
function aiSeverity(severity) {
    return severity === 'critical' || severity === 'high'
        ? vscode.DiagnosticSeverity.Warning
        : vscode.DiagnosticSeverity.Information;
}
//# sourceMappingURL=diagnostics.js.map