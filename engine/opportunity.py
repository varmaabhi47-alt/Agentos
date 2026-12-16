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
      "between","across","within","mechanism","mechanisms","driver","drivers","capability","capabilities",
      # Limitation/design vocabulary is not task-specific compatibility evidence.
      "causal","inference","limitation","limitations","limited","restrict","restricted","restriction",
      "design","cross-sectional","self-reported","measure","measures","measurement","context",
      "regional","single","sample","samples","reliance","focus","generalizability","generalisability",
      "validity","statistical","modelling","modeling","analysis","regression","correlation"}
    return {w for w in __import__("re").findall(r"[a-z][a-z0-9-]{3,}",(text or "").casefold()) if w not in ignored}

def score_candidate(candidate, papers_by_url):
    """Attach separate transfer-plausibility and cross-field-distance heuristics."""
    a=papers_by_url.get(candidate.get("problem_url"),{})
    b=papers_by_url.get(candidate.get("method_url"),{})
    paths=candidate.get("transfer_paths",[])
    bridge_count=len(candidate.get("mapped_bridges",[]))
    lexical=float(candidate.get("lexical_overlap") or 0)
    title_alignment, shared_title_terms = _title_task_alignment(
        a.get("title") or candidate.get("problem_paper"),
        b.get("title") or candidate.get("method_paper"))
    problem_terms=_task_terms(candidate.get("problem_statement",""))
    method_terms=_task_terms(candidate.get("candidate_method_statement",""))
    shared_task_terms=sorted(problem_terms & method_terms)
    direct_bridge=any(x.get("bridge_type")=="shared_concept" for x in paths)
    curated_bridge=any(x.get("bridge_type")=="curated_method_transfer" for x in paths)
    problem_evidence_score=int(candidate.get("problem_evidence_score") or 0)
    method_evidence_score=int(candidate.get("method_evidence_score") or 0)
    method_title=(candidate.get("method_paper") or "").casefold()
    review_title=bool(__import__("re").search(
      r"\b(?:systematic review|literature review|scoping review|meta-analysis|bibliometric review|"
      r"survey of|survey on|overview of|tutorial on|perspective on)\b",method_title))
    # A bridge is only a retrieval hint. AI review requires locally supported
    # problem evidence and a concrete method statement from a primary-method paper.
    evidence_gate=(problem_evidence_score>=4 and method_evidence_score>=4 and not review_title
      and candidate.get("problem_evidence_source") not in (None,"unknown")
      and candidate.get("method_evidence_source") in ("dedicated_methods","method_cue"))
    structural_names={"irregularly_sampled_time_series","small_sample_high_dimensional",
      "non_stationary_distribution_shift","sparse_noisy_observations",
      "combinatorial_constraint_satisfaction","multi_scale_coupling",
      "partial_observability_latent_state","missing_or_incomplete_observations",
      "small_sample_regime","high_dimensional_predictors","missing_or_weak_labels",
      "coarse_or_limited_resolution","single_modality_information","model_opacity_interpretability",
      "cross_sectional_design_constraint","self_report_measurement_bias","limited_external_validity",
      "causal_identification_confounding","class_imbalance_rare_events","uncertainty_calibration",
      "computational_scalability_constraint"}
    structural_paths=[x for x in paths if x.get("problem_concept") in structural_names
      and x.get("bridge_type")=="curated_method_transfer"]
    structural_bridge_present=bool(structural_paths)
    structural_ok=bool(structural_bridge_present and evidence_gate)
    task_alignment_ok=(len(shared_task_terms)>=2 or
      (len(shared_title_terms)>=2 and title_alignment>=8))
    explicit_ok=bool((direct_bridge or curated_bridge) and task_alignment_ok and evidence_gate)
    ai_review_eligible=bool(explicit_ok or structural_ok)
    bridge_strength=min(40,bridge_count*12)
    task_strength=min(20,len(shared_task_terms)*5)
    title_strength=min(15,title_alignment)
    lexical_strength=min(15,round(lexical*75))
    structural_strength=20 if structural_ok else 0
    source_evidence_strength=min(10,round((problem_evidence_score+method_evidence_score)/4))
    transfer_score=max(0,min(100,bridge_strength+task_strength+title_strength+
      lexical_strength+structural_strength+source_evidence_strength))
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
    at,bt=_topic_ids(a),_topic_ids(b)
    an,bn=_topic_names(a),_topic_names(b)
    shared_topics=bool(at & bt or an & bn)
    prior_hits=int(candidate.get("prior_art_hit_count") or 0)
    distance_penalty=(35 if direct_citation else 0)+(20 if direct_related else 0)
    distance_penalty+=min(20,len(shared_references)*5)+min(15,len(shared_related)*3)
    distance_penalty+=15 if shared_topics else 0
    distance_penalty+=min(30,prior_hits*3)
    distance_score=max(0,min(100,100-distance_penalty))
    candidate["citation_context"]={
      "direct_citation_link":direct_citation,"problem_paper_cites_method_paper":prior_art_link,
      "direct_related_work_link":direct_related,"shared_reference_count":len(shared_references),
      "shared_related_work_count":len(shared_related),"shared_openalex_topics":shared_topics,
      "support_is_context_not_proof":True}
    candidate["prior_art_warning"]={
      "status":"likely_known_transfer" if prior_hits>0 or direct_citation or parent_link or direct_related
        else "no_match_detected_in_bounded_query",
      "prior_art_hit_count":prior_hits,"top_matching_work_ids":candidate.get("prior_art_work_ids",[])[:5],
      "caveat":"A hit is a warning for manual inspection; no hits do not establish novelty."}
    candidate["novelty_audit"]={
      "status":"possible_prior_art_or_known_connection" if prior_hits>0 or prior_art_link or parent_link or direct_related
        else "no_direct_link_detected_in_bounded_graph",
      "problem_paper_cites_method_paper":prior_art_link,"citation_expansion_parent_match":parent_link,
      "related_work_link":direct_related,
      "caveat":"No detected link does not establish novelty; this bounded citation and phrase search is not proof of absence of prior art."}
    candidate["shared_title_task_terms"]=shared_title_terms
    candidate["shared_problem_method_task_terms"]=shared_task_terms
    candidate["structural_problem_abstractions"]=sorted({x.get("problem_concept") for x in structural_paths})
    candidate["source_evidence_quality"]={
      "problem_source":candidate.get("problem_evidence_source","unknown"),
      "problem_score":problem_evidence_score,
      "method_source":candidate.get("method_evidence_source","unknown"),
      "method_score":method_evidence_score,
      "ranking_bonus":source_evidence_strength,
      "score_is_heuristic_not_probability":True}
    candidate["transfer_evidence_tier"]=(
      "structural_problem_bridge" if structural_ok else
      "direct_shared_concept_with_task_alignment" if direct_bridge and ai_review_eligible else
      "curated_bridge_with_task_alignment" if curated_bridge and ai_review_eligible else
      "direct_shared_concept_only" if direct_bridge else
      "curated_bridge_only" if curated_bridge else "unclassified")
    candidate["ai_review_eligible"]=ai_review_eligible
    candidate["ai_review_gate_checks"]={
      "problem_evidence_score_minimum":4,"problem_evidence_score":problem_evidence_score,
      "method_evidence_score_minimum":4,"method_evidence_score":method_evidence_score,
      "method_paper_is_review_or_survey":review_title,
      "evidence_gate_passed":evidence_gate,
      "task_alignment_passed":task_alignment_ok,
      "structural_bridge_present":structural_bridge_present}
    candidate["ai_review_eligibility_reason"]=(
      "evidence-backed structural bridge to a concrete primary-method paper"
      if structural_ok else
      "evidence-backed bridge plus concrete task overlap"
      if ai_review_eligible else
      "retained as a retrieval lead; insufficient task-specific overlap or evidence/primary-method requirements for AI review")
    candidate["transfer_plausibility_score"]=transfer_score
    candidate["cross_field_distance_score"]=distance_score
    candidate["opportunity_score"]=transfer_score
    candidate["score_components"]={
      "phrase_grounded_bridge_strength":bridge_strength,"concrete_mechanism_overlap":task_strength,
      "specific_problem_method_title_alignment":title_strength,
      "specific_title_task_alignment":title_strength,"problem_method_sentence_alignment":lexical_strength,
      "structural_abstraction_bridge":structural_strength,
      "source_evidence_quality_bonus":source_evidence_strength,
      "distance_penalty_direct_citation":35 if direct_citation else 0,
      "distance_penalty_related_work":20 if direct_related else 0,
      "distance_penalty_shared_references":min(20,len(shared_references)*5),
      "distance_penalty_shared_topics":15 if shared_topics else 0,
      "distance_penalty_prior_art_hits":min(30,prior_hits*3)}
    candidate["open_access_full_text_available"]=bool(a.get("full_text_pdf_url") or b.get("full_text_pdf_url"))
    candidate["both_papers_open_access_pdf"]=bool(a.get("full_text_pdf_url") and b.get("full_text_pdf_url"))
    candidate["score_reasons"]=[
      f"{bridge_count} phrase-grounded bridge(s)",
      "structural bottleneck bridge" if structural_ok else "task-specific alignment evaluated",
      "prior-art/citation proximity lowers distance, not transfer plausibility"]
    candidate["score_type"]="two_axis_heuristic_not_probability"
    return candidate

def rank_candidates(candidates,papers):
    by_url={p.get("url"):p for p in papers if p.get("url")}
    ranked=[score_candidate(dict(c),by_url) for c in candidates]
    return sorted(ranked,key=lambda c:(bool(c.get("ai_review_eligible")),c.get("opportunity_score",0),c.get("lexical_overlap",0)),reverse=True)

def select_full_text_papers(candidates,papers,max_documents=5):
    """Select distinct OA papers participating in the best pairs, within a hard cap."""
    by_url={p.get("url"):p for p in papers if p.get("url")}
    selected=[]; seen=set()
    ordered=sorted(candidates,key=lambda c:(c.get("transfer_plausibility_score",c.get("opportunity_score",0)),
      bool(c.get("both_papers_open_access_pdf"))),reverse=True)
    for candidate in ordered:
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
      "retrieval_scope":{"problem_paper_window_days":"configured per run (default 7, maximum 30)",
        "per_source_result_cap":cap,"problem_sources":["OpenAlex","arXiv","Europe PMC"],
        "historical_method_index":{"age_range_days":[180,1095],"per_run_backfill_cap":100,"persistent_jsonl":True},
        "citation_expansion_cap":20,"is_exhaustive_global_corpus":False,
        "coverage_note":"This is a bounded recent-literature sample, not a crawl or search of hundreds of thousands of papers."},
      "ranking_method":"Two axes: transfer_plausibility_score measures phrase-grounded transfer fit; cross_field_distance_score is a novelty/distance proxy reduced by citations, shared references/topics and prior-art hits. Open PDF availability is operational metadata only.",
      "ai_review_gate":"Requires problem evidence score >=4, concrete method evidence score >=4, a primary-method paper (not a labelled review/survey), and a phrase-grounded bridge plus task alignment or structural method-family link. Structural bridges cannot bypass evidence checks.",
      "scores_are_probabilities":False}
