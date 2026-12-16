import argparse, json
from pathlib import Path
from engine.problem_solution import build_problem_solution_report, find_problem_solution_candidates
from engine.opportunity import rank_candidates, select_full_text_papers, opportunity_stats
from engine.sources import fetch_all, fetch_open_access_full_text

def main():
    parser=argparse.ArgumentParser(description="Find cross-field research methods that may address stated research problems.")
    parser.add_argument("--days",type=int,default=7); parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args(); days=max(1,min(args.days,30)); limit=max(1,min(args.limit,100))
    papers,errors=fetch_all(days=days,limit=limit)
    # Cheap abstract/metadata screen first: no PDF downloads and no model calls here.
    abstract_candidates=rank_candidates(find_problem_solution_candidates(papers),papers)
    selected=select_full_text_papers(abstract_candidates,papers,max_documents=5)
    if selected:
        selected_ids={id(p) for p in selected}
        selected, pdf_errors=fetch_open_access_full_text(selected,max_documents=5)
        errors.extend(pdf_errors)
    else:
        pdf_errors=[]
    # Merge extracted text back into the original records; all other papers stay abstract-only.
    by_url={p.get("url"):p for p in selected}
    for paper in papers:
        fetched=by_url.get(paper.get("url"))
        if fetched:
            paper["full_text"]=fetched.get("full_text","")
            paper["full_text_status"]=fetched.get("full_text_status","not_attempted")
    final_candidates=rank_candidates(find_problem_solution_candidates(papers),papers)
    screening=opportunity_stats(papers,abstract_candidates,selected,source_limit=limit)
    report=build_problem_solution_report(papers,errors,days,screening)
    out=Path(__file__).parent/"data"/"latest.json"; out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in (
      "generated_at","status","paper_count","full_text_paper_count","papers_with_problem_statements",
      "papers_with_method_statements","candidate_count","ai_reasoning","opportunity_screening",
      "source_counts","source_errors")},indent=2))
    return 0 if report["status"] in ("complete","partial") else 1

if __name__=="__main__": raise SystemExit(main())
