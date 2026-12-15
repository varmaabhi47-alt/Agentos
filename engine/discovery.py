"""Lean specialist passes: scout ranking, connector and sceptic."""
from __future__ import annotations
import re
from collections import Counter
from datetime import date, datetime, timezone
from typing import Any

STOP = set("about above after again against along also among another any are around because been before being between both but can could data dataset different does each few from further had has have having into its itself more most other our out over same should some such than that the their them then there these they this those through under using very was were what when where which while will with within without would".split())
CONCEPTS = {
 "machine learning":{"machine learning","deep learning","neural network","representation learning"},
 "reinforcement learning":{"reinforcement learning","policy learning","reward","robot control"},
 "robotics":{"robot","robotics","manipulation","locomotion","embodied"},
 "materials":{"material","materials","polymer","alloy","crystal","composite"},
 "energy storage":{"battery","electrolyte","energy storage","lithium","sodium-ion"},
 "climate":{"climate","carbon","emissions","warming","atmospheric"},
 "space":{"astronomy","astrophysics","exoplanet","satellite","spacecraft"},
 "aerospace":{"aerodynamics","aircraft","aerospace","propulsion","flight"},
 "biology":{"protein","genome","cellular","biological","enzyme"},
 "quantum":{"quantum","qubit","entanglement","quantum computing"},
 "computer vision":{"computer vision","image recognition","visual perception","segmentation"},
 "optimization":{"optimization","optimisation","optimal control","combinatorial"},
}
def concepts(text):
    s=(text or "").lower()
    return {name for name, phrases in CONCEPTS.items() if any(p in s for p in phrases)}
def rank_papers(papers):
    today=date.today()
    for p in papers:
        abstract=p.get("abstract") or ""
        hits=len(concepts((p.get("title") or "")+" "+abstract))
        try: age=max((today-date.fromisoformat(p.get("date",""))).days,0)
        except ValueError: age=30
        p["triage_score"]=round(min(100,45/(1+age/7)+(25 if abstract else 0)+min(hits,3)*10),1)
        p["concepts"]=sorted(concepts((p.get("title") or "")+" "+abstract))
        p["evidence_status"]="abstract_available" if abstract else "metadata_only"
    return sorted(papers,key=lambda p:(p["triage_score"],p.get("date","")),reverse=True)
def find_connections(papers,max_connections=20):
    pool=papers[:80]; links=[]
    for i,left in enumerate(pool):
        lc=set(left.get("concepts") or [])
        if not lc: continue
        for right in pool[i+1:]:
            if left.get("source")==right.get("source") and left.get("field")==right.get("field"): continue
            shared=sorted(lc & set(right.get("concepts") or []))
            if not shared: continue
            different=left.get("field")!=right.get("field")
            if not different and not (set(left.get("topics") or []) & set(right.get("topics") or [])): continue
            links.append({"paper_a":left.get("title"),"url_a":left.get("url"),"field_a":left.get("field"),
              "paper_b":right.get("title"),"url_b":right.get("url"),"field_b":right.get("field"),
              "shared_concepts":shared,"connection_type":"cross_field_candidate" if different else "related_topic_candidate",
              "interpretation":"Shared mapped concepts suggest a lead to inspect; not proof of novelty, causation or a validated discovery."})
    links.sort(key=lambda x:(x["connection_type"]=="cross_field_candidate",len(x["shared_concepts"])),reverse=True)
    return links[:max_connections]
def sceptic_check(papers,connections):
    missing=sum(1 for p in papers if not p.get("abstract"))
    warnings=[]
    if missing: warnings.append(f"{missing} records have metadata only; do not draw abstract-level conclusions from them.")
    if connections: warnings.append("Cross-field links are concept matches and require full-text and domain-expert validation.")
    warnings.append("This scan cannot establish that any candidate is novel or scientifically correct.")
    return {"warnings":warnings,"metadata_only_count":missing,"novelty_verified":False,"claims_verified":False}
def build_report(papers,errors,days):
    ranked=rank_papers(papers); links=find_connections(ranked)
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"window_days":days,"paper_count":len(ranked),
      "source_counts":dict(Counter(p.get("source","Unknown") for p in ranked)),"papers":ranked[:100],
      "candidate_connections":links,"verification":sceptic_check(ranked,links),"source_errors":errors,
      "status":"complete" if ranked and not errors else ("partial" if ranked else "no_data"),
      "method":"OpenAlex/arXiv metadata + transparent recency/concept triage; novelty is not verified"}
