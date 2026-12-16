"""Deterministic, metadata-first triage for cross-field research opportunities.

Scores are transparent retrieval heuristics, not probabilities or scientific truth.
No model/API calls are made in this module.
"""
from __future__ import annotations

def _topic_ids(paper):
    return {t.get("id") for t in paper.get("topics",[]) if isinstance(t,dict) and t.get("id")}

def _topic_names(paper):
    return {t.get("name","").casefold() for t in paper.get("topics",[]) if isinstance(t,dict) and t.get("name")}

def _title_task_alignment(problem_title, method_title):
    """Reward concrete task overlap; ignore broad population, outcome and geography terms."""
    ignored={"the","and","for","with","from","into","among","using","study","analysis",
      "effect","impact","empirical","evidence","research","new","based","approach",
      "method","methods","model","models","paper","case","a","an","of","in","on","to",
      # Population, geography and broad outcomes are not task/mechanism alignment.
      "india","nursing","student","students","allied","health","knowledge","intervention","training","education",
      # Generic cross-domain nouns are not evidence of task equivalence.
      "mechanism","mechanisms","driver","drivers","capability","capabilities","competitive","performance","learning"}
    left={w for w in __import__("re").findall(r"[a-z][a-z0-9-]{2,}",(problem_title or "").casefold()) if w not in ignored}
    right={w for w in __import__("re").findall(r"[a-z][a-z0-9-]{2,}",(method_title or "").casefold()) if w not in ignored}
    shared=left & right
    return min(20,len(shared)*4),sorted(shared)

def _task_terms(text):
    """Extract concrete task/mechanism terms; discard generic research vocabulary."""
    ignored={"the","and","for","with","from","into","among","using","study","analysis",
      "effect","impact","empirical","evidence","research","new","based","approach",
      "method","methods","model","models","paper","case","a","an","of","in","on","to",
      "problem","problems","challenge","challenges","remain","remains","difficult",
      "challenging","lack","limited","significant","results","result","proposed",
      "used","use","using","we","our","their","this","that","these","those",
      "data","paper","study","work","also","can","may","could","would","should",
      # Broad ML vocabulary is not task/mechanism evidence by itself.
      "deep","learning","machine","neural","network","networks","algorithm","algorithms",
      "framework","approach","approaches","modeling","modelling","prediction","predictive",
      "classification","feature","features","methodology","system","systems","based",
      "application","applications","performance","effective","novel","proposed",
      "between","across","within","mechanism","mechanisms","driver","drivers","capability","capabilities"}
    return {w for w in __import__("re").findall(r"[a-z][a-z0-9-]{3,}",(text or "").casefold()) if w not in ignored}

def score_candidate(candidate, papers_by_url):
    """Attach a 0-100 heuristic score and explicit score components."""
    a=papers_by_url.get(candidate.get("problem_url"),{})
    b=papers_by_url.get(candidate.get("method_url"),{})
    bridge_count=len(candidate.get("mapped_bridges",[]))
    lexical=float(candidate.get("lexical_overlap") or 0)
    title_alignment, shared_title_terms = _title_task_alignment(a.get("title") or candidate.get("problem_paper"),
                                                                  b.get("title") or candidate.get("method_paper"))
    problem_task_terms=_task_terms(candidate.get("problem_statement",""))
    method_task_terms=_task_terms(candidate.get("candidate_method_statement",""))
    shared_task_terms=sorted(problem_task_terms & method_task_terms)
    direct_bridge=any(path.get("bridge_type")=="shared_concept" for path in candidate.get("transfer_paths",[]))
    curated_bridge=any(path.get("bridge_type")=="curated_method_transfer" for path in candidate.get("transfer_paths",[]))
    # A broad shared ontology label (e.g. "machine learning") is not enough.
    # Require independent task-specific wording in both papers before spending
    # an AI call, regardless of whether the ontology link is direct or curated.
    task_alignment_ok=(len(shared_task_terms)>=2 or (len(shared_title_terms)>=2 and title_alignment>=8))
    grounded_bridge_points=(20 if task_alignment_ok and (direct_bridge or curated_bridge)
      else (8 if direct_bridge or curated_bridge else 0))
    ai_review_eligible=bool((direct_bridge or curated_bridge) and task_alignment_ok)
    score_parts={
      "specific_problem_method_title_alignment":title_alignment,
      "problem_method_task_term_alignment":min(15,len(shared_task_terms)*5),
      "explicit_phrase_grounded_transfer_bridge":min(35,bridge_count*grounded_bridge_points),
      "problem_method_text_alignment":min(15,round(lexical*75)),
      "cross_field_transfer":15 if candidate.get("problem_field","").casefold()!=candidate.get("method_field","").casefold() else 0,
      "problem_and_method_cues":10,
      "open_access_full_text_potential":5 if (a.get("full_text_pdf_url") and b.get("full_text_pdf_url")) else 0,
      "citation_neighbour_support":0,
      "topic_context":0}
    aid=a.get("id",""); bid=b.get("id","")
    arefs=set(a.get("referenced_works") or []); brefs=set(b.get("referenced_works") or [])
    arelated=set(a.get("related_works") or []); brelated=set(b.get("related_works") or [])
    direct_citation=bool((aid and aid in brefs) or (bid and bid in arefs))
    direct_related=bool((aid and aid in brelated) or (bid and bid in arelated))
    shared_references=arefs & brefs
    shared_related=arelated & brelated
    prior_art_link=bool(bid and bid in arefs)
    parent_titles={x.get("title","").casefold() for x in (b.get("citation_parent_papers") or [])}
    parent_urls={x.get("url","") for x in (b.get("citation_parent_papers") or [])}
    parent_link=bool(candidate.get("problem_url") and candidate.get("problem_url") in parent_urls) or bool(
      candidate.get("problem_paper","").casefold() in parent_titles)
    candidate["citation_context"]={
      "problem_paper_cites_method_paper":prior_art_link,
      "method_paper_cites_problem_paper":bool(aid and aid in brefs),
      "direct_related_work_link":direct_related,
      "shared_reference_count":len(shared_references),
      "shared_related_work_count":len(shared_related),
      "support_is_context_not_proof":True}
    candidate["novelty_audit"]={
      "status":"possible_prior_art_or_known_connection" if prior_art_link or parent_link or direct_related
        else "no_direct_link_detected_in_bounded_graph",
      "problem_paper_cites_method_paper":prior_art_link,
      "citation_expansion_parent_match":parent_link,
      "related_work_link":direct_related,
      "caveat":"This is a citation-screening warning only. No direct link does not establish novelty; the search is incomplete."}
    if direct_citation or direct_related or shared_references or shared_related:
        score_parts["citation_neighbour_support"]=12
    at,bt=_topic_ids(a),_topic_ids(b)
    an,bn=_topic_names(a),_topic_names(b)
    if at & bt or an & bn: score_parts["topic_context"]=8
    score=min(100,sum(score_parts.values()))
    reasons=[]
    if bridge_count: reasons.append(f"{bridge_count} phrase-grounded concept/transfer bridge(s)")
    transfer_count=sum(1 for path in candidate.get("transfer_paths",[]) if path.get("bridge_type")=="curated_method_transfer")
    if transfer_count: reasons.append(f"{transfer_count} curated directional method-transfer path(s); expert validation required")
    if direct_citation: reasons.append("direct citation link between the papers")
    elif shared_references: reasons.append(f"{len(shared_references)} shared cited references")
    elif direct_related or shared_related: reasons.append("OpenAlex related-work neighbourhood support (context only)")
    if score_parts["topic_context"]: reasons.append("shared OpenAlex topic context")
    if score_parts["open_access_full_text_potential"]: reasons.append("both papers expose an open PDF link")
    if not reasons: reasons.append("abstract cue and cross-field match only")
    candidate["shared_title_task_terms"]=shared_title_terms
    candidate["shared_problem_method_task_terms"]=shared_task_terms
    candidate["transfer_evidence_tier"]=(
      "direct_shared_concept_with_task_alignment" if direct_bridge and ai_review_eligible else
      "curated_bridge_with_task_alignment" if curated_bridge and ai_review_eligible else
      "direct_shared_concept_only" if direct_bridge else
      "curated_bridge_only" if curated_bridge else "unclassified")
    candidate["ai_review_eligible"]=ai_review_eligible
    candidate["ai_review_eligibility_reason"]=(
      "phrase-grounded bridge plus at least two shared concrete task terms or strong title-task alignment"
      if ai_review_eligible else
      "bridge exists, but broad method vocabulary or insufficient task-specific overlap; retain as a lead without spending an AI call")
    candidate["opportunity_score"]=score
    candidate["score_components"]=score_parts
    candidate["score_reasons"]=reasons
    candidate["score_type"]="heuristic_retrieval_score_not_probability"
    return candidate

def rank_candidates(candidates,papers):
    by_url={p.get("url"):p for p in papers if p.get("url")}
    ranked=[score_candidate(dict(c),by_url) for c in candidates]
    return sorted(ranked,key=lambda c:(bool(c.get("ai_review_eligible")),c.get("opportunity_score",0),c.get("lexical_overlap",0)),reverse=True)

def select_full_text_papers(candidates,papers,max_documents=5):
    """Select distinct OA papers participating in the best pairs, within a hard cap."""
    by_url={p.get("url"):p for p in papers if p.get("url")}
    selected=[]; seen=set()
    for candidate in candidates:
        for key in ("problem_url","method_url"):
            url=candidate.get(key); paper=by_url.get(url)
            if not paper or url in seen or not paper.get("full_text_pdf_url"): continue
            seen.add(url); selected.append(paper)
            if len(selected)>=max(0,max_documents): return selected
    return selected

def opportunity_stats(papers,candidates,selected,source_limit=100):
    cap=max(1,min(int(source_limit),100))
    return {"metadata_screened_papers":len(papers),"candidate_pairs_before_full_text":len(candidates),
      "full_text_papers_selected":len(selected),"full_text_document_budget":5,
      "retrieval_scope":{"publication_window_days":"configured per run (default 7)",
        "per_source_result_cap":cap,"sources":["OpenAlex","arXiv","Europe PMC"],
        "citation_expansion_cap":20,"is_exhaustive_global_corpus":False,
        "coverage_note":"This is a bounded recent-literature sample, not a crawl or search of hundreds of thousands of papers."},
      "ranking_method":"Deterministic heuristic: phrase-grounded problem/method concept bridge, concrete task-term alignment, cross-field status, lexical alignment, open-PDF availability, citation-neighbour and OpenAlex topic context.",
      "ai_review_gate":"A bridge plus at least two shared concrete task terms or strong title-task alignment; broad shared labels alone are not eligible.",
      "scores_are_probabilities":False}
