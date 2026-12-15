"""Map concepts and surface evidence-backed cross-field candidate connections.

This module does not score scientific quality or claim discovery. A candidate
requires abstracts from distinct classified disciplines and at least one
explicit phrase mapped to the same carefully scoped concept.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone

# Versioned, phrase-based ontology. Keep entries specific enough to avoid
# generic word collisions. Add synonyms only when they refer to the same
# technical concept; do not infer concepts from isolated broad words.
ONTOLOGY_VERSION = "2.0"
CONCEPTS = {
    "robotics": (
        "robotics", "robotic manipulation", "robot manipulation",
        "robot locomotion", "robot grasping", "embodied robotics",
        "robot motion planning",
    ),
    "reinforcement learning": (
        "reinforcement learning", "deep reinforcement learning",
        "policy gradient", "q-learning", "multi-agent reinforcement learning",
        "actor-critic",
    ),
    "machine learning": (
        "machine learning", "deep learning", "neural network",
        "representation learning", "self-supervised learning",
        "transfer learning", "few-shot learning",
    ),
    "computer vision": (
        "computer vision", "visual perception", "image segmentation",
        "object detection", "image recognition", "semantic segmentation",
        "instance segmentation",
    ),
    "graph learning": (
        "graph neural network", "graph neural networks", "graph convolutional network",
        "message passing neural network", "graph representation learning",
        "geometric deep learning",
    ),
    "bayesian inference": (
        "bayesian inference", "bayesian estimation", "bayesian optimization",
        "bayesian optimisation", "markov chain monte carlo", "variational inference",
        "probabilistic graphical model",
    ),
    "causal inference": (
        "causal inference", "causal discovery", "causal effect estimation",
        "structural causal model", "potential outcomes framework",
        "difference-in-differences",
    ),
    "optimal control": (
        "optimal control", "model predictive control", "linear quadratic regulator",
        "pontryagin maximum principle", "trajectory optimization",
        "trajectory optimisation",
    ),
    "control theory": (
        "control theory", "robust control", "adaptive control",
        "feedback control", "nonlinear control", "distributed control",
    ),
    "signal processing": (
        "signal processing", "digital signal processing", "time-frequency analysis",
        "wavelet transform", "spectral analysis", "kalman filter",
        "kalman filtering",
    ),
    "information theory": (
        "information theory", "mutual information", "rate-distortion theory",
        "information bottleneck", "entropy coding", "channel capacity",
    ),
    "optimization": (
        "convex optimization", "convex optimisation", "combinatorial optimization",
        "combinatorial optimisation", "stochastic optimization",
        "stochastic optimisation", "mixed-integer programming",
        "linear programming", "integer programming",
    ),
    "operations research": (
        "operations research", "vehicle routing problem", "scheduling problem",
        "queueing theory", "queuing theory", "facility location",
        "supply chain optimization", "supply chain optimisation",
    ),
    "network science": (
        "network science", "complex network", "complex networks",
        "network topology", "community detection", "network centrality",
        "epidemic spreading on networks",
    ),
    "topological data analysis": (
        "topological data analysis", "persistent homology",
        "persistent cohomology", "mapper algorithm", "topological feature",
    ),
    "federated learning": (
        "federated learning", "federated averaging", "decentralized learning",
        "decentralised learning", "cross-device federated",
    ),
    "privacy-preserving computation": (
        "differential privacy", "homomorphic encryption",
        "secure multiparty computation", "secure multi-party computation",
        "privacy-preserving machine learning",
    ),
    "materials engineering": (
        "polymer", "alloy", "crystal structure", "composite material",
        "ceramic", "metamaterial", "thin film", "materials informatics",
        "molecular dynamics simulation",
    ),
    "energy storage": (
        "battery", "lithium-ion", "sodium-ion", "solid-state electrolyte",
        "energy storage", "supercapacitor", "redox flow battery",
    ),
    "climate science": (
        "climate change", "greenhouse gas", "carbon dioxide emissions",
        "atmospheric warming", "climate modelling", "climate modeling",
        "regional climate model",
    ),
    "aerospace": (
        "aerodynamics", "aircraft", "spacecraft", "rocket propulsion",
        "flight dynamics", "unmanned aerial vehicle", "computational aerodynamics",
    ),
    "astrophysics": (
        "astrophysics", "exoplanet", "gravitational wave", "dark matter",
        "stellar evolution", "gravitational lensing",
    ),
    "molecular biology": (
        "protein folding", "gene expression", "genome editing",
        "single-cell sequencing", "enzyme kinetics", "protein-protein interaction",
    ),
    "quantum technology": (
        "quantum computing", "quantum algorithm", "qubit",
        "quantum error correction", "quantum machine learning",
    ),
    "medical imaging": (
        "magnetic resonance imaging", "computed tomography",
        "medical image analysis", "radiology imaging", "positron emission tomography",
    ),
    "fluid dynamics": (
        "computational fluid dynamics", "turbulence", "fluid-structure interaction",
        "navier-stokes", "large eddy simulation", "lattice boltzmann method",
    ),
    "remote sensing": (
        "remote sensing", "synthetic aperture radar", "interferometric sar",
        "multispectral imagery", "hyperspectral imaging", "lidar point cloud",
        "earth observation",
    ),
    "geospatial analysis": (
        "geospatial analysis", "geographic information system",
        "geographic information systems", "spatial autocorrelation",
        "spatial point process", "geostatistical model",
    ),
    "epidemiological modelling": (
        "epidemiological model", "epidemiological modelling",
        "epidemiological modeling", "compartmental model", "sir model",
        "seir model", "reproduction number",
    ),
    "ecological modelling": (
        "ecological model", "ecological modelling", "ecological modeling",
        "species distribution model", "population dynamics",
        "ecosystem services", "biodiversity monitoring",
    ),
    "computational chemistry": (
        "density functional theory", "ab initio molecular dynamics",
        "quantum chemistry", "molecular docking", "free energy perturbation",
    ),
    "finite element analysis": (
        "finite element method", "finite element analysis",
        "boundary element method", "discrete element method",
        "finite volume method",
    ),
    "digital twins": (
        "digital twin", "digital twins", "physics-informed neural network",
        "physics informed neural network", "physics-informed machine learning",
    ),
    "multi-agent systems": (
        "multi-agent system", "multi-agent systems", "multiagent system",
        "multiagent systems", "agent-based model", "agent-based modelling",
        "agent-based modeling",
    ),
    "formal verification": (
        "formal verification", "model checking", "theorem proving",
        "formal methods", "runtime verification",
    ),
}

def _contains(text: str, phrase: str) -> bool:
    pattern = r"(?<![a-z0-9])" + re.escape(phrase.lower()) + r"(?![a-z0-9])"
    return re.search(pattern, text.lower()) is not None

def concepts(text: str) -> dict[str, list[str]]:
    """Return concept -> exact matched phrases; broad isolated words are excluded."""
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
                "ontology_version": ONTOLOGY_VERSION,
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
        "ontology_version": ONTOLOGY_VERSION,
        "concept_count": len(CONCEPTS),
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
            "Concept mapping is a transparent phrase-based heuristic; it can miss synonyms and context.",
            "Ontology expansion improves recall but may introduce ambiguous phrase matches.",
            "Every candidate needs domain-expert review; shared concepts do not prove scientific relevance or novelty.",
        ],
    }
