"""Lightweight, provenance-preserving citation graph from OpenAlex metadata."""
from __future__ import annotations
from itertools import combinations


def build_citation_graph(papers, max_edges=400):
    """Build a bounded graph from retrieved works and their citation metadata.

    Only retrieved works become nodes. Edges retain their source relation and
    are never inferred from text similarity.
    """
    by_id={p.get("id"):p for p in papers if p.get("id")}
    nodes=[{"id":p.get("id"),"title":p.get("title","Untitled"),
      "field":p.get("field","Unclassified"),"date":p.get("date",""),
      "source":p.get("source","Unknown")} for p in papers if p.get("id")]
    edges=[]
    reference_sets={}
    related_sets={}
    for paper in papers:
        source=paper.get("id")
        if not source:
            continue
        refs=set(paper.get("referenced_works") or [])
        related=set(paper.get("related_works") or [])
        reference_sets[source]=refs
        related_sets[source]=related
        for target in refs:
            if target in by_id and target!=source and len(edges)<max_edges:
                edges.append({"source":source,"target":target,"relation":"cites"})
        for target in related:
            if target in by_id and target!=source and len(edges)<max_edges:
                edges.append({"source":source,"target":target,"relation":"related_work"})
    shared=[]
    ids=list(reference_sets)
    for left,right in combinations(ids,2):
        common=reference_sets[left] & reference_sets[right]
        if len(common)>=2:
            shared.append({"paper_a":left,"paper_b":right,
              "shared_reference_count":len(common),
              "shared_reference_ids":sorted(common)[:10]})
    shared.sort(key=lambda x:x["shared_reference_count"],reverse=True)
    expansion_count=sum(p.get("source")=="OpenAlex citation expansion" for p in papers)
    parent_links=sum(len(p.get("citation_parent_papers") or []) for p in papers)
    return {"nodes":nodes,"edges":edges,"shared_reference_pairs":shared[:20],
      "stats":{"retrieved_paper_nodes":len(nodes),
        "papers_with_reference_lists":sum(bool(p.get("referenced_works")) for p in papers),
        "internal_citation_edges":sum(e["relation"]=="cites" for e in edges),
        "internal_related_work_edges":sum(e["relation"]=="related_work" for e in edges),
        "shared_reference_pairs_with_at_least_two_ids":len(shared),
        "citation_expansion_papers":expansion_count,
        "citation_parent_links":parent_links,
        "edge_limit":max_edges}}
