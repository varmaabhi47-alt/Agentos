"""Map concepts and surface evidence-backed cross-field candidate connections.

This module deliberately does not score scientific quality or claim discovery.
A connection requires abstracts from two distinct OpenAlex/arXiv disciplines and
at least one explicit shared mapped concept.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone

# Specific phrases only: avoid generic terms such as "data", "model", "control"
# and "material", which create large numbers of meaningless matches.
CONCEPTS = {
    "robotics": ("robotics", "robotic", "robot manipulation", "robot locomotion",
                 "robot grasping", "embodied robotics"),
    "reinforcement learning": ("reinforcement learning", "deep reinforcement learning",
                               "policy gradient", "q-learning"),
    "machine learning": ("machine learning", "deep learning", "neural network",
                         "representation learning", "self-supervised learning"),
    "computer vision": ("computer vision", "visual perception", "image segmentation",
                        "object detection", "image recognition"),
    "materials engineering": ("polymer", "alloy", "crystal structure", "composite material",
                               "ceramic", "metamaterial", "thin film"),
    "energy storage": ("battery", "lithium-ion", "sodium-ion", "solid-state electrolyte",
                       "energy storage", "supercapacitor"),
    "climate science": ("climate change", "greenhouse gas", "carbon dioxide emissions",
                        "atmospheric warming", "climate modelling", "climate modeling"),
    "aerospace": ("aerodynamics", "aircraft", "spacecraft", "rocket propulsion",
                  "flight dynamics", "unmanned aerial vehicle"),
    "astrophysics": ("astrophysics", "exoplanet", "gravitational wave", "dark matter",
                     "stellar evolution"),
    "molecular biology": ("protein folding", "gene expression", "genome editing",
                          "single-cell sequencing", "enzyme kinetics"),
    "quantum technology": ("quantum computing", "quantum algorithm", "qubit",
                           "quantum error correction"),
    "medical imaging": ("magnetic resonance imaging", "computed tomography",
                        "medical image analysis", "radiology imaging"),
    "fluid dynamics": ("computational fluid dynamics", "turbulence", "fluid-structure interaction",
                       "Navier-Stokes"),
}

def _contains(text: str, phrase: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None

def concepts(text: str) -> dict[str, list[str]]:
    """Return mapped concept -> exact matching phrases found in the text."""
    source = text or ""
    return {
        concept: [phrase for phrase in phrases if _contains(source, phrase)]
        for concept, phrases in CONCEPTS.items()
        if any(_contains(source, phrase) for phrase in phrases)
    }

def _field(paper: dict) -> str:
    return (paper.get("field") or "Unclassified").strip()

def _paper_concepts(paper: dict) -> dict[str, list[str]]:
    # Abstract-only evidence is intentional: titles and broad metadata alone
    # are too weak to support a useful cross-disciplinary connection.
    return concepts(paper.get("abstract") or "")

def find_connections(papers: list[dict], max_connections: int = 30) -> list[dict]:
    eligible = [
        p for p in papers
        if (p.get("abstract") or "").strip()
        and _field(p).lower() != "unclassified"
        and _paper_concepts(p)
    ]
    links = []
    for i, left in enumerate(eligible):
        left_concepts = _paper_concepts(left)
        for right in eligible[i + 1:]:
            field_a, field_b = _field(left), _field(right)
            if field_a.casefold() == field_b.casefold():
                continue
            right_concepts = _paper_concepts(right)
            shared = sorted(set(left_concepts) & set(right_concepts))
            if not shared:
                continue
            evidence = {
                concept: {
                    "phrases_a": left_concepts[concept],
                    "phrases_b": right_concepts[concept],
                }
                for concept in shared
            }
            links.append({
                "paper_a": left.get("title") or "Untitled",
                "url_a": left.get("url") or "",
                "field_a": field_a,
                "paper_b": right.get("title") or "Untitled",
                "url_b": right.get("url") or "",
                "field_b": field_b,
                "shared_concepts": shared,
                "concept_evidence": evidence,
                "connection_type": "cross_field_candidate",
                "evidence_basis": "The abstracts contain the listed phrases mapped to the same concept.",
                "interpretation": (
                    "A research lead for human review. Shared terminology does not establish "
                    "a transferable method, causal link, novelty, or a validated discovery."
                ),
            })
    links.sort(key=lambda x: (
        len(x["shared_concepts"]),
        sum(len(v["phrases_a"]) + len(v["phrases_b"])
            for v in x["concept_evidence"].values()),
        x["field_a"], x["field_b"],
    ), reverse=True)
    return links[:max(1, max_connections)]

def build_report(papers: list[dict], errors: list[dict], days: int) -> dict:
    links = find_connections(papers)
    mapped_count = sum(bool(_paper_concepts(p)) for p in papers)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "window_days": days,
        "paper_count": len(papers),
        "mapped_paper_count": mapped_count,
        "candidate_connection_count": len(links),
        "candidate_connections": links,
        "source_counts": dict(Counter(p.get("source", "Unknown") for p in papers)),
        "source_errors": errors,
        "status": "complete" if papers and not errors else ("partial" if papers else "no_data"),
        "method": (
            "Cross-field pairing from explicit mapped phrases in abstracts; "
            "unverified candidates, not discovery claims."
        ),
        "limitations": [
            "Only papers with abstracts and a classified discipline can form connections.",
            "Concept mapping is a transparent lexical heuristic; it can miss synonyms and context.",
            "Every candidate needs domain-expert review; shared concepts do not prove scientific relevance or novelty.",
        ],
    }
