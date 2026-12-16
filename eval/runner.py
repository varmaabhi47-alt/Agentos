"""Versioned, reproducible evaluation for the scientific pair-selection gate."""
from __future__ import annotations
import argparse
import json
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.problem_solution import find_problem_solution_candidates
from engine.opportunity import rank_candidates

BENCHMARK_VERSION="1.0"

def evaluate_records(records):
    """Evaluate gated pass-through against labels; return overall and stratified metrics."""
    rows=[]
    for record in records:
        if record.get("label") not in ("true_transfer","false_positive","hard_negative"):
            raise ValueError("Unsupported benchmark label: "+str(record.get("label")))
        papers=record.get("papers") or []
        candidates=rank_candidates(find_problem_solution_candidates(papers),papers)
        accepted=[c for c in candidates if c.get("ai_review_eligible")]
        predicted=bool(accepted)
        expected=record.get("label")=="true_transfer"
        rows.append({"id":record.get("id"),"label":record.get("label"),
          "predicted_transfer":predicted,"candidate_count":len(candidates),
          "pass_through_count":len(accepted),
          "evidence_tier":accepted[0].get("transfer_evidence_tier") if accepted else
            (candidates[0].get("transfer_evidence_tier") if candidates else "no_candidate"),
          "field_pair":record.get("field_pair","unknown"),
          "correct":predicted==expected})
    tp=sum(r["label"]=="true_transfer" and r["predicted_transfer"] for r in rows)
    fp=sum(r["label"]!="true_transfer" and r["predicted_transfer"] for r in rows)
    fn=sum(r["label"]=="true_transfer" and not r["predicted_transfer"] for r in rows)
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    def grouped(key):
        groups=defaultdict(list)
        for row in rows: groups[row[key]].append(row)
        out={}
        for name,items in groups.items():
            gtp=sum(x["label"]=="true_transfer" and x["predicted_transfer"] for x in items)
            gfp=sum(x["label"]!="true_transfer" and x["predicted_transfer"] for x in items)
            gfn=sum(x["label"]=="true_transfer" and not x["predicted_transfer"] for x in items)
            out[name]={"pairs":len(items),"precision":gtp/(gtp+gfp) if gtp+gfp else 0.0,
              "recall":gtp/(gtp+gfn) if gtp+gfn else 0.0,
              "pass_through_rate":sum(x["predicted_transfer"] for x in items)/len(items)}
        return out
    return {"benchmark_version":BENCHMARK_VERSION,"label_count":len(rows),
      "label_provenance":"Inspect each JSONL record; current seed labels are provisional regression fixtures, not a human gold set.",
      "precision":precision,"recall":recall,
      "pass_through_rate":sum(r["predicted_transfer"] for r in rows)/len(rows) if rows else 0.0,
      "by_evidence_tier":grouped("evidence_tier"),"by_field_pair":grouped("field_pair"),
      "records":rows}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",default="eval/benchmark_pairs.jsonl")
    parser.add_argument("--output",default="eval/latest_metrics.json")
    args=parser.parse_args()
    records=[json.loads(line) for line in Path(args.input).read_text(encoding="utf-8").splitlines() if line.strip()]
    result=evaluate_records(records)
    Path(args.output).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="records"},indent=2))
if __name__=="__main__": main()
