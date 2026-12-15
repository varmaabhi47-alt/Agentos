import argparse, json
from pathlib import Path
from engine.problem_solution import build_problem_solution_report
from engine.sources import fetch_all, fetch_open_access_full_text

def main():
    parser=argparse.ArgumentParser(description="Find cross-field research methods that may address stated research problems.")
    parser.add_argument("--days",type=int,default=7); parser.add_argument("--limit",type=int,default=100)
    args=parser.parse_args(); days=max(1,min(args.days,30)); limit=max(1,min(args.limit,100))
    papers,errors=fetch_all(days=days,limit=limit); papers,pdf_errors=fetch_open_access_full_text(papers); errors.extend(pdf_errors); report=build_problem_solution_report(papers,errors,days)
    out=Path(__file__).parent/"data"/"latest.json"; out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:report[k] for k in (
        "generated_at","status","paper_count","full_text_paper_count","papers_with_problem_statements",
        "papers_with_method_statements","candidate_count","ai_reasoning","source_counts","source_errors"
    )},indent=2))
    return 0 if report["status"] in ("complete","partial") else 1

if __name__=="__main__":
    raise SystemExit(main())
