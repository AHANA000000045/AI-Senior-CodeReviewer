FILE_REVIEW_PROMPT = """
Return only valid JSON. Do not wrap in Markdown.

You are reviewing one source file. The tool is read-only and must never suggest that it changed code.

File path: {path}
Language: {language}
Optimization score:
{score}

Static analysis:
{static_analysis}

Source content:
{content}

Produce this JSON shape:
{{
  "executive_summary": "short senior-engineer summary",
  "detected_issues": [{{"severity": "low|medium|high|critical", "title": "...", "explanation": "...", "evidence": "..."}}],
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

