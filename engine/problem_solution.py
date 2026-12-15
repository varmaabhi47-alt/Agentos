"""Problem-to-method cross-paper hypothesis generation.

Evidence is limited to abstracts in this release. Extracted statements are sentence
snippets selected by transparent linguistic cues, not verified full-text findings.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from engine.discovery import concepts\nfrom engine.free_ai import analyse

PROBLEM_CUES = (
    "however", "remain challenging", "remains challenging", "remains difficult",
    "challenge", "limitation", "limitations", "gap", "lack of", "cannot",
    "unable to", "poor performance", "still difficult", "future work",
    "future research", "open problem", "unsolved", "bottleneck",
)
METHOD_CUES = (
    "we propose", "we present", "we introduce", "we develop", "we demonstrate",
    "we apply", "our method", "our approach", "our framework", "our model",
    "the proposed", "a novel", "algorithm", "framework", "approach",
)

STOP = set("""
a an the and or but if while with without in on at by for from of to into via
is are was were be been being this that these those it its we our they their
can could may might will would should have has had do does did using use used
based study paper method methods results show shows shown propose proposed
present presented develop developed demonstrate demonstrated approach
framework model models algorithm algorithms
""".split())

def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if len(s.strip()) >= 35]

def _has_cue(sentence: str, cues: tuple[str, ...]) -> bool:
    low = sentence.casefold()
    return any(cue in low for cue in cues)

def _terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9-]{2,}", (text or "").lower())
            if w not in STOP and not w.isdigit()}

def extract_statements(paper: dict) -> dict:
    abstract = paper.get("abstract") or ""
    sentences = _sentences(abstract)
    problems = [s for s in sentences if _has_cue(s, PROBLEM_CUES)]
    methods = [s for s in sentences if _has_cue(s, METHOD_CUES)]
    return {
        "problems": problems[:4],
        "methods": methods[:4],
        "abstract": abstract,\n        "evidence_scope": "open_access_full_text" if text is full_text and full_text else "abstract",
    }

def _similarity(problem: str, method: str) -> tuple[float, list[str]]:
    a, b = _terms(problem), _terms(method)
    shared = sorted(a & b)
    union = a | b
    return (len(shared) / max(1, len(union)), shared)

def find_problem_solution_candidates(papers: list[dict], limit: int = 30) -> list[dict]:
    extracted = [(p, extract_statements(p)) for p in papers]
    output = []
    for problem_paper, problem_data in extracted:
        for problem in problem_data["problems"]:
            problem_terms = _terms(problem)
            problem_concepts = concepts(problem)
            for method_paper, method_data in extracted:
                if (method_paper is problem_paper or
                    (problem_paper.get("doi") and problem_paper.get("doi") == method_paper.get("doi"))):
                    continue
                if (problem_paper.get("field") or "Unclassified").casefold() == (method_paper.get("field") or "Unclassified").casefold():
                    continue
                for method in method_data["methods"]:
                    score, shared = _similarity(problem, method)
                    method_concepts = concepts(method)
                    bridge = sorted(set(problem_concepts) & set(method_concepts))
                    # Require a visible lexical bridge or at least one shared mapped concept.
                    if len(shared) < 2 and not bridge:
                        continue
                    output.append({
                        "problem_paper": problem_paper.get("title", "Untitled"),
                        "problem_url": problem_paper.get("url", ""),
                        "problem_field": problem_paper.get("field", "Unclassified"),
                        "problem_statement": problem,
                        "method_paper": method_paper.get("title", "Untitled"),
                        "method_url": method_paper.get("url", ""),
                        "method_field": method_paper.get("field", "Unclassified"),
                        "candidate_method_statement": method,
                        "shared_terms": shared,
                        "mapped_bridges": bridge,
                        "lexical_overlap": round(score, 4),
                        "evidence_scope": problem_data["evidence_scope"] if problem_data["evidence_scope"] == method_data["evidence_scope"] else "mixed_full_text_and_abstract",
                        "interpretation": (
                            "Hypothesis only: the second paper's method may be relevant to the first "
                            "paper's stated challenge. The abstracts do not establish that it solves it."
                        ),
                        "validation_needed": [
                            "Read both full papers and verify the extracted statements in context.",
                            "Check whether the method's assumptions match the target problem.",
                            "Design a controlled experiment against the target paper's baseline.",
                        ],
                    })
    output.sort(key=lambda x: (len(x["mapped_bridges"]), len(x["shared_terms"]), x["lexical_overlap"]), reverse=True)
    # De-duplicate repeated sentence pairings.
    seen, unique = set(), []
    for item in output:
        key = (item["problem_url"], item["problem_statement"], item["method_url"], item["candidate_method_statement"])
        if key not in seen:
            seen.add(key); unique.append(item)
    return unique[:max(1, limit)]

def build_problem_solution_report(papers: list[dict], errors: list[dict], days: int) -> dict:
    candidates = find_problem_solution_candidates(papers)\n    candidates, ai_status = analyse(candidates, papers)
    extracted = [extract_statements(p) for p in papers]
    problem_count = sum(bool(x["problems"]) for x in extracted)
    method_count = sum(bool(x["methods"]) for x in extracted)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window_days": days,
        "paper_count": len(papers),
        "papers_with_problem_statements": problem_count,
        "papers_with_method_statements": method_count,
        "candidate_count": len(candidates),\n        "full_text_paper_count": sum(p.get("full_text_status") == "extracted" for p in papers),\n        "ai_reasoning": ai_status,
        "problem_solution_candidates": candidates,
        "source_counts": dict(Counter(p.get("source", "Unknown") for p in papers)),
        "source_errors": errors,
        "status": "complete" if papers and not errors else ("partial" if papers else "no_data"),
        "method": "Open-access PDF extraction when available, abstract fallback, transparent candidate matching, and optional free-model AI reasoning.",
        "evidence_policy": "No generated claims are presented as paper findings. Extracted sentences are verbatim snippets from source abstracts.",
        "limitations": [
            "Only openly linked PDFs are retrieved; paywalled papers are not bypassed. Abstracts remain fallback evidence.",\n            "PDF extraction can fail for scanned or malformed documents.",\n            "AI reasoning requires an optional free-provider API key and is quota-limited; there is no paid fallback.",
            "Problem and method extraction uses transparent phrase cues and will miss implicit statements or paraphrases.",
            "Lexical overlap is a retrieval hint, not proof of technical compatibility or a solution.",
            "No candidate is a validated scientific discovery; full-text review and experiments are required.",
        ],
    }
