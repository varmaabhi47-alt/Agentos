import argparse, json
from datetime import datetime, timezone
from pathlib import Path
from engine.problem_solution import build_problem_solution_report, find_problem_solution_candidates
from engine.opportunity import rank_candidates, select_full_text_papers, opportunity_stats
from engine.sources import fetch_all, fetch_openalex_method_backfill, fetch_openalex_structural_methods, fetch_open_access_full_text, select_limitations_full_text_papers
from engine.structural_abstractor import abstract_problem, select_diverse_structural_abstractions
from engine.method_index import load_method_index, refresh_method_index, write_method_index, load_method_index_state, write_method_index_state
from engine.problem_solution import extract_statements
from engine.historical_problem_library import (load_library, load_state, write_library, write_state,
    next_historical_slice, fetch_historical_problem_slice, refresh_problem_library,\n    select_problem_papers_for_matching)

def write_checkpoint(root, stage, papers, errors, **extra):
    """Persist a small, source-grounded progress marker for interrupted scans."""
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "paper_count": len(papers),
        "source_counts": {
            source: sum(1 for paper in papers if paper.get("source") == source)
            for source in sorted({paper.get("source", "Unknown") for paper in papers})
        },
        "error_count": len(errors),
        "errors": errors[-20:],
        **extra,
    }
    (root / ".run-checkpoint.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main():
    parser=argparse.ArgumentParser(description="Find cross-field research methods that may address stated research problems.")
    parser.add_argument("--days",type=int,default=7); parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args(); days=max(1,min(args.days,30)); limit=max(1,min(args.limit,100))
    papers,errors=fetch_all(days=days,limit=limit)
    root=Path(__file__).parent
    write_checkpoint(root, "sources_fetched", papers, errors, days=days, limit=limit)
    index_path=root/"data"/"method_index.jsonl"
    state_path=root/"data"/"method_index_state.json"
    indexed=load_method_index(index_path)
    index_state=load_method_index_state(state_path)
    try:
        historical=fetch_openalex_method_backfill(limit=100,min_age_days=180,max_age_days=1095,page=index_state["page"])
        indexed,index_stats=refresh_method_index(indexed,historical,extract_statements)
        write_method_index(index_path,indexed)
        index_state["page"]=1 if not historical else (index_state["page"]%100)+1
        write_method_index_state(state_path,index_state)
    except Exception as exc:
        index_stats={"indexed_method_papers":len(indexed),"added":0,"updated":0,
          "error":f"{type(exc).__name__}: {str(exc)[:300]}"}
        write_method_index(index_path,indexed)
        write_method_index_state(state_path,index_state)
        errors.append({"source":"OpenAlex historical method index","error":index_stats["error"]})
    recent_keys={(p.get("doi") or p.get("id") or p.get("url")) for p in papers}
    for method_paper in indexed:
        key=method_paper.get("doi") or method_paper.get("id") or method_paper.get("url")
        if key and key not in recent_keys:
            papers.append(method_paper)
            recent_keys.add(key)
    # Historical problem discovery is a separate, rotating, evidence-gated library.
    # It does not change the established method/solution discovery path above.
    problem_library_path=root/"data"/"problem_library.jsonl"
    problem_state_path=root/"data"/"problem_library_state.json"
    problem_library=load_library(problem_library_path)
    problem_state=load_state(problem_state_path)
    problem_slice_stats={"problem_library_records":len(problem_library),"added":0,"updated":0,
                         "rejected_without_strong_evidence":0}
    try:
        start_year,end_year,search_term,next_state=next_historical_slice(problem_state)
        historical_problem_hits=[]
        if search_term:
            historical_problem_hits=fetch_historical_problem_slice(
                start_year,end_year,search_term,limit=100)
            problem_library,problem_slice_stats=refresh_problem_library(
                problem_library,historical_problem_hits,max_records=500)
        write_library(problem_library_path,problem_library)
        write_state(problem_state_path,next_state)
        problem_slice_stats.update({"searched_start_year":start_year,
          "searched_end_year":end_year,"search_term":search_term,
          "records_returned":len(historical_problem_hits),
          "status":"exhausted" if not search_term else "completed"})
    except Exception as exc:
        problem_slice_stats["error"]=f"{type(exc).__name__}: {str(exc)[:250]}"
        problem_slice_stats["status"]="error"
        errors.append({"source":"OpenAlex historical problem library",
                       "error":problem_slice_stats["error"]})
        write_library(problem_library_path,problem_library)
        write_state(problem_state_path,problem_state)
    # Keep the complete library on disk, but inject only a small diverse
    # subset into this run's quadratic pair-generation pool.
    matching_problem_papers=select_problem_papers_for_matching(problem_library,max_papers=30)
    existing_keys={(p.get("doi") or p.get("id") or p.get("url")) for p in papers}
    injected_problem_papers=0
    for problem_paper in matching_problem_papers:
        key=problem_paper.get("doi") or problem_paper.get("id") or problem_paper.get("url")
        if key and key not in existing_keys:
            papers.append(problem_paper)
            existing_keys.add(key)
            injected_problem_papers+=1
    problem_slice_stats["historical_problem_papers_added_to_matching_pool"]=injected_problem_papers
    problem_slice_stats["historical_problem_papers_selected_for_matching"]=len(matching_problem_papers)
    problem_slice_stats["matching_pool_cap"]=30
    problem_slice_stats["library_target"]=500
    problem_slice_stats["selection_policy"]="Historical year-slice retrieval; local limitation/future-work evidence extraction; structural bottleneck required; no AI review during library curation."
    # Recent problem retrieval remains 7 days by default; established methods
    # are supplied by the separately persisted 6-36 month method index.
    # Limitations-first: spend the bounded PDF budget before generic pair ranking.
    selected=select_limitations_full_text_papers(papers,max_documents=5)
    if selected:
        selected, pdf_errors=fetch_open_access_full_text(selected,max_documents=5)
        errors.extend(pdf_errors)
    else:
        pdf_errors=[]
    # Merge section evidence back into the original records.
    by_url={p.get("url"):p for p in selected}
    for paper in papers:
        fetched=by_url.get(paper.get("url"))
        if fetched:
            paper["full_text"]=fetched.get("full_text","")
            paper["full_text_status"]=fetched.get("full_text_status","not_attempted")
            paper["full_text_sections"]=fetched.get("full_text_sections",{})
            paper["full_text_extraction_mode"]=fetched.get("full_text_extraction_mode","")
    write_checkpoint(root, "full_text_extraction_finished", papers, errors,
      full_text_selected=len(selected), full_text_extracted=sum(1 for p in selected if p.get("full_text_status")=="extracted"))
    # Structural retrieval runs only for explicitly abstractable problem cues.
    # Semantic and Boolean queries are separate OpenAlex requests, capped at
    # three problem sentences (six requests maximum) and eight records/request.
    structural_candidates=[]
    structural_examined=0
    structural_rejections={}
    # Only recent problem-paper sources feed this route. Historical method-index
    # and citation-expansion records must not crowd out current problem statements.
    recent_problem_sources={"OpenAlex","arXiv","Europe PMC"}
    for paper in papers:
        if paper.get("source") not in recent_problem_sources:
            continue
        extracted=extract_statements(paper)
        for statement in extracted.get("problems",[]):
            structural_examined+=1
            abstraction=abstract_problem(paper.get("title",""),paper.get("field",""),statement)
            if abstraction.get("is_abstractable"):
                evidence=abstraction.setdefault("source_evidence",{})
                evidence["paper_source"]=paper.get("source","")
                evidence["paper_url"]=paper.get("url","")
                structural_candidates.append(abstraction)
            else:
                reason=abstraction.get("reject_reason","unknown")
                structural_rejections[reason]=structural_rejections.get(reason,0)+1
    structural_abstractions=select_diverse_structural_abstractions(
        structural_candidates,max_items=3)
    structural_records,structural_stats=fetch_openalex_structural_methods(
        structural_abstractions,per_query=8,max_problem_queries=3)
    structural_stats.update({
      "problem_sentences_examined":structural_examined,
      "abstractable_sentences_found":len(structural_candidates),
      "selected_problem_sentences":len(structural_abstractions),
      "selected_bottleneck_types":sorted({b.get("bottleneck") for item in structural_abstractions
        for b in item.get("structural_bottlenecks",[]) if b.get("bottleneck")}),
      "rejections_by_reason":structural_rejections,
      "selection_policy":"Recent problem sources only; deterministic bottleneck-diverse selection, maximum three sentences."
    })
    existing_keys={(p.get("doi") or p.get("id") or p.get("url")) for p in papers}
    accepted_structural=[]
    for record in structural_records:
        key=record.get("doi") or record.get("id") or record.get("url")
        if key in existing_keys:
            continue
        # Search hits enter the method pool only if the existing deterministic
        # extractor finds a method statement in the returned title/abstract.
        if not extract_statements(record).get("methods"):
            continue
        record["retrieval_role"]="structural_method_candidate"
        papers.append(record)
        accepted_structural.append(record)
        existing_keys.add(key)
    structural_stats["method_statement_records_accepted"]=len(accepted_structural)
    structural_stats["returned_records_rejected_without_method_statement"]=(
      structural_stats["records_returned"]-len(accepted_structural))
    write_checkpoint(root, "structural_retrieval_finished", papers, errors,
      structural_method_records=len(accepted_structural),
      selected_problem_sentences=len(structural_abstractions))
    # Only after full-text extraction do we construct problem/method pairs.
    # Generate this expensive cross-field candidate set once and reuse it.
    generated_candidates=find_problem_solution_candidates(papers)
    abstract_candidates=rank_candidates(generated_candidates,papers)
    final_candidates=abstract_candidates
    screening=opportunity_stats(papers,abstract_candidates,selected,source_limit=limit)
    section_audits=[extract_statements(p) for p in selected]
    screening["limitations_first"]={
      "selection_policy":"Open-access full-text problem papers are selected before pair ranking; explicit abstract limitation cues rank first.",
      "full_text_candidates_available":sum(1 for p in papers if p.get("source") in {"OpenAlex","arXiv","Europe PMC"} and (p.get("full_text_pdf_url") or p.get("full_text_xml_url"))),
      "pdf_candidates_available":sum(1 for p in papers if p.get("source") in {"OpenAlex","arXiv","Europe PMC"} and p.get("full_text_pdf_url")),
      "pdf_documents_selected":len(selected),
      "full_text_documents_selected":len(selected),
      "full_text_extracted":sum(1 for p in selected if p.get("full_text_status")=="extracted"),
      "dedicated_limitations_sections_found":sum(1 for x in section_audits if x.get("dedicated_limitations_sections_found")),
      "dedicated_limitations_statements_found":sum(1 for x in section_audits for source in x.get("problem_evidence_sources",{}).values() if source=="dedicated_limitations"),
      "future_work_sections_found":sum(1 for x in section_audits if "future_work" in x.get("named_research_sections_found",[])),
      "discussion_sections_found":sum(1 for x in section_audits if "discussion" in x.get("named_research_sections_found",[])),
      "papers_without_targeted_sections":sum(1 for p in selected if p.get("full_text_status")=="extracted_no_target_sections"),
      "pdf_errors":len(pdf_errors),
      "hard_pdf_budget":5
    }
    screening["persistent_method_index"]=index_stats
    screening["historical_problem_library"]=problem_slice_stats
    screening["structural_query_retrieval"]=structural_stats
    screening["recent_problem_source_records"]=max(0,len(papers)-len(indexed)-len(accepted_structural))
    report=build_problem_solution_report(papers,errors,days,screening,generated_candidates)
    report["historical_problem_library"]=problem_slice_stats
    report["selection_scope"]["description"]=("Recent problem-paper retrieval is retained, supplemented by a persistent, evidence-gated historical problem library. "
      "The existing historical method index, structural method searches, survey-to-primary-method expansion and AI routing remain unchanged.")
    write_checkpoint(root, "report_generated", papers, errors,
      candidate_count=len(report.get("problem_solution_candidates", [])),
      ontology_version=report.get("ontology_version"))
    out=root/"data"/"latest.json"; out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    audit={"generated_at":report.get("generated_at"),"ontology_version":report.get("ontology_version"),
      "sample_policy":"Deterministic capped audit sample; records are source-derived and not AI-reviewed unless stated.",
      "unresolved_problem_cues":report.get("candidate_generation_diagnostics",{}).get("unmapped_problem_examples",[])[:50],
      "rejected_method_cue_sentences":report.get("candidate_generation_diagnostics",{}).get("unmapped_method_examples",[])[:50],
      "gated_out_pairs":[{"problem_paper":c.get("problem_paper"),"method_paper":c.get("method_paper"),
        "problem_field":c.get("problem_field"),"method_field":c.get("method_field"),
        "evidence_tier":c.get("transfer_evidence_tier"),"reason":c.get("ai_review_eligibility_reason"),
        "problem_statement":c.get("problem_statement"),"method_statement":c.get("candidate_method_statement")}
        for c in report.get("problem_solution_candidates",[]) if not c.get("ai_review_eligible")][:50]}
    audit_path=root/"data"/"audit"/"latest.json"; audit_path.parent.mkdir(parents=True,exist_ok=True)
    audit_path.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in (
      "generated_at","status","paper_count","full_text_paper_count","papers_with_problem_statements",
      "papers_with_method_statements","candidate_count","ai_reasoning","opportunity_screening",
      "source_counts","source_errors","selection_funnel")},indent=2))
    return 0 if report["status"] in ("complete","partial") else 1

if __name__=="__main__": raise SystemExit(main())
