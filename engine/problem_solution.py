"""Cross-field problem-to-method hypothesis discovery."""
from __future__ import annotations
import re
from collections import Counter
from datetime import datetime,timezone
from engine.discovery import concepts, CONCEPTS, ONTOLOGY_VERSION
from engine.free_ai import analyse

PROBLEM_CUES=("however","remain challenging","remains challenging","remains difficult","challenge",
 "limitation","limitations","gap","lack of","cannot","unable to","poor performance","still difficult",
 "future work","future research","open problem","unsolved","bottleneck")
METHOD_CUES=("we propose","we present","we introduce","we develop","we demonstrate","we apply",
 "our method","our approach","our framework","our model","the proposed","a novel","algorithm","framework","approach")
STOP=set("""a an the and or but if while with without in on at by for from of to into via is are was were
be been being this that these those it its we our they their can could may might will would should
have has had do does did using use used based study paper method methods results show shows shown
propose proposed present presented develop developed demonstrate demonstrated approach framework model
models algorithm algorithms""".split())

def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+",text or "") if len(s.strip())>=35]

def _terms(text):
    return {w for w in re.findall(r"[a-z][a-z0-9-]{2,}",(text or "").lower()) if w not in STOP}

def extract_statements(paper):
    abstract=paper.get("abstract") or ""
    full=paper.get("full_text") or ""
    text=full if len(full)>=100 else abstract
    sentences=_sentences(text)
    return {"problems":[s for s in sentences if any(c in s.casefold() for c in PROBLEM_CUES)][:6],
      "methods":[s for s in sentences if any(c in s.casefold() for c in METHOD_CUES)][:6],
      "abstract":abstract,"evidence_scope":"open_access_full_text" if full and text is full else "abstract"}

def _similarity(a,b):
    x,y=_terms(a),_terms(b); shared=sorted(x&y)
    return len(shared)/max(1,len(x|y)),shared

def find_problem_solution_candidates(papers,limit=30):
    extracted=[(p,extract_statements(p)) for p in papers]; output=[]
    for pa,da in extracted:
        for problem in da["problems"]:
            pconcepts=concepts(problem)
            for pb,db in extracted:
                if pa is pb or (pa.get("doi") and pa.get("doi")==pb.get("doi")): continue
                fa=pa.get("field") or "Unclassified"; fb=pb.get("field") or "Unclassified"
                if fa.casefold()==fb.casefold() or "unclassified" in (fa.casefold(),fb.casefold()): continue
                for method in db["methods"]:
                    score,shared=_similarity(problem,method); bridge=sorted(set(pconcepts)&set(concepts(method)))
                    # Only create a candidate when both papers contain an explicit mapped concept.
                    # Generic shared words are not sufficient evidence of a cross-field bridge.
                    if not bridge: continue
                    output.append({"problem_paper":pa.get("title","Untitled"),"problem_url":pa.get("url",""),
                      "problem_field":fa,"problem_statement":problem,"method_paper":pb.get("title","Untitled"),
                      "method_url":pb.get("url",""),"method_field":fb,"candidate_method_statement":method,
                      "shared_terms":shared,"mapped_bridges":bridge,"lexical_overlap":round(score,4),
                      "evidence_scope":da["evidence_scope"] if da["evidence_scope"]==db["evidence_scope"] else "mixed_full_text_and_abstract",
                      "interpretation":"Unverified cross-field hypothesis. This method has not been shown to solve the target problem.",
                      "validation_needed":["Verify claims and assumptions in both papers.","Compare against the target paper's baseline.",
                        "Run a controlled experiment and report negative results too."]})
    output.sort(key=lambda x:(len(x["mapped_bridges"]),len(x["shared_terms"]),x["lexical_overlap"]),reverse=True)
    seen=set(); unique=[]
    for x in output:
        key=(x["problem_url"],x["problem_statement"],x["method_url"],x["candidate_method_statement"])
        if key not in seen: seen.add(key); unique.append(x)
    return unique[:max(1,limit)]

def build_problem_solution_report(papers,errors,days):
    candidates=find_problem_solution_candidates(papers)
    candidates,ai_status=analyse(candidates,papers)
    extracted=[extract_statements(p) for p in papers]
    # Snapshot metadata makes ontology coverage and version visible to the dashboard.
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"window_days":days,"paper_count":len(papers),
      "ontology_version":ONTOLOGY_VERSION,"concept_count":len(CONCEPTS),
      "mapped_paper_count":sum(bool(concepts(p.get("abstract") or "")) for p in papers),
      "full_text_paper_count":sum(p.get("full_text_status")=="extracted" for p in papers),
      "papers_with_problem_statements":sum(bool(x["problems"]) for x in extracted),
      "papers_with_method_statements":sum(bool(x["methods"]) for x in extracted),
      "candidate_count":len(candidates),"problem_solution_candidates":candidates,"ai_reasoning":ai_status,
      "source_counts":dict(Counter(p.get("source","Unknown") for p in papers)),"source_errors":errors,
      "status":"complete" if papers and not errors else ("partial" if papers else "no_data"),
      "method":"Open-access PDF extraction where available, abstract fallback, transparent cross-field candidate retrieval, optional free-model AI reasoning.",
      "evidence_policy":"Paper snippets are source text; AI analysis is separately labeled as a hypothesis.",
      "limitations":["Only openly linked PDFs are retrieved; paywalled papers are not bypassed.",
       "PDF extraction can fail for scanned or malformed documents; abstracts remain fallback.",
       "AI reasoning requires an optional free-provider API key and quota; no paid fallback exists.",
       "Phrase-cue extraction can miss implicit problems or methods.",
       "Lexical overlap is a retrieval hint, not proof of technical compatibility.",
       "No candidate is a validated discovery until independently checked and experimentally tested."]}
