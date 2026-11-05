def number_lines(content: str) -> str:
    """Prefix each line with its 1-based number so the model can cite exact lines."""
    lines = content.splitlines()
    width = len(str(len(lines)))
    return "\n".join(f"{number:>{width}} | {line}" for number, line in enumerate(lines, start=1))


FILE_REVIEW_PROMPT = """
Return only valid JSON. Do not wrap in Markdown.

You are reviewing one source file. The tool is read-only and must never suggest that it changed code.

File path: {path}
Language: {language}
Optimization score:
{score}

Static analysis:
{static_analysis}

Source content (each line is prefixed with its line number and " | "; the prefix is not part of the code):
{content}

Rules for detected_issues:
- Report only problems you can point to in the source above.
- "line" must be the line number where the problem is.
- "code" must be copied exactly from that line, without the line-number prefix.
- Issues whose line and code do not match the source are discarded automatically.

Produce this JSON shape:
{{
  "executive_summary": "short senior-engineer summary",
  "detected_issues": [{{"severity": "low|medium|high|critical", "title": "...", "explanation": "...", "line": 1, "code": "exact code from that line"}}],
  "suggested_improvements": [{{"title": "...", "why": "...", "suggestion": "..."}}],
  "architectural_concerns": ["..."],
  "edge_cases": ["..."],
  "failure_predictions": [{{"scenario": "...", "why_it_might_fail": "...", "suggested_test": "..."}}],
  "recommended_tests": [{{"type": "unit|integration|edge|invalid-input|concurrency|performance", "name": "...", "purpose": "..."}}],
  "confidence": "low|medium|high"
}}
"""

REPOSITORY_REVIEW_PROMPT = """
Return only valid JSON. Do not wrap in Markdown.

You are reviewing a repository from compressed context. Never claim you inspected files that are not present in the context.
The tool is read-only and must never suggest that it changed code.

Repository optimization score:
{score}

Compressed repository context:
{repo_context}

Produce this JSON shape:
{{
  "architecture": ["..."],
  "patterns_detected": ["..."],
  "potential_risks": [{{"severity": "low|medium|high|critical", "risk": "...", "reason": "..."}}],
  "scaling_bottlenecks": ["..."],
  "maintainability_notes": ["..."],
  "failure_predictions": [{{"scenario": "...", "why_it_might_fail": "...", "suggested_test": "..."}}],
  "recommended_tests": [{{"type": "unit|integration|edge|invalid-input|concurrency|performance", "name": "...", "purpose": "..."}}],
  "next_review_targets": ["..."],
  "confidence": "low|medium|high"
}}
"""

ARCHITECTURE_EXPLANATION_PROMPT = """
Return only valid JSON. Do not wrap in Markdown.

Explain the repository architecture from this compressed context. Be specific, but do not hallucinate missing services or databases.

Compressed repository context:
{repo_context}

Produce this JSON shape:
{{
  "architecture_summary": ["..."],
  "major_components": [{{"name": "...", "responsibility": "...", "evidence": "..."}}],
  "patterns_detected": ["..."],
  "dependency_flow": ["..."],
  "potential_risks": ["..."],
  "recommended_next_questions": ["..."],
  "confidence": "low|medium|high"
}}
"""

