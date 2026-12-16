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
ONTOLOGY_VERSION = "3.2"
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
        "representation learning", "self-supervised learning", "contrastive learning", "meta-learning", "active learning", "semi-supervised learning",
        "transformer architecture", "vision transformer", "graph attention network", "diffusion model",
        "transfer learning", "few-shot learning", "domain adaptation", "domain generalization", "domain generalisation",
        "cost-sensitive learning", "resampling methods", "anomaly detection", "ensemble learning", "model compression",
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
        "difference-in-differences", "causal identification", "instrumental variable analysis", "natural experiment", "natural experiments", "unmeasured confounding", "transportability analysis", "transportability estimation", "generalizability analysis", "generalisability analysis",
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
        "convex optimization", "convex optimisation", "approximate optimization", "approximate optimisation", "combinatorial optimization",
        "combinatorial optimisation", "stochastic optimization",
        "stochastic optimisation", "genetic algorithm", "evolutionary algorithm", "particle swarm optimization", "particle swarm optimisation", "simulated annealing", "ant colony optimization", "differential evolution", "mixed-integer programming",
        "linear programming", "integer programming",
    ),
    "operations research": (
        "operations research", "vehicle routing problem", "scheduling problem",
        "queueing theory", "queuing theory", "facility location",
        "supply chain optimization", "supply chain optimisation",
    ),
    "distributed computing": ("distributed computing", "parallel computing", "distributed optimization", "distributed optimisation", "edge computing"),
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
        "remote sensing", "remote sensing classification", "synthetic aperture radar", "interferometric sar",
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
    "sensor fusion": (
        "sensor fusion", "multi-sensor fusion", "multisensor fusion",
        "thermal-inertial fusion", "visual-inertial odometry",
        "inertial-visual odometry", "inertial navigation",
    ),
    # Additional domains and methods added in response to observed retrieval gaps.
    "nuclear energy systems": (
        "nuclear energy", "nuclear power", "nuclear reactor", "small modular reactor",
        "nuclear-renewable integration", "radioactive waste management",
    ),
    "sustainability assessment": (
        "sustainability assessment", "life cycle assessment", "life-cycle assessment",
        "environmental impact assessment", "techno-economic analysis",
        "technoeconomic analysis",
    ),
    "service quality": (
        "service quality", "customer satisfaction", "service performance",
        "customer experience", "importance-performance analysis",
        "importance performance analysis", "customer satisfaction index",
    ),
    "phytochemistry": (
        "phytochemistry", "phytochemical", "plant secondary metabolites",
        "medicinal plants", "bioactive compounds", "natural products chemistry",
    ),
    "microbial natural products": (
        "microbial natural products", "microbial metabolites", "microbial biosynthesis",
        "secondary metabolite biosynthesis", "biosynthetic gene cluster",
    ),
    # Narrow problem-domain concept observed in the live corpus. Keep the
    # phrases specific to transfusion safety rather than mapping generic health gaps.
    "hemovigilance": (
        "hemovigilance", "transfusion safety", "transfusion reaction reporting",
        "blood transfusion safety",
    ),
    "cardiovascular physiology": (
        "cardiovascular physiology", "cardiorespiratory fitness", "heart rate variability",
        "blood pressure", "cardiovascular health", "vascular function",
    ),
    "psychometrics": (
        "psychometrics", "psychometric", "measurement invariance",
        "item response theory", "rasch model", "scale validation", "psychometric validation", "measurement error model",
    ),
    "marine ecology": (
        "marine ecology", "marine ecosystem", "marine biodiversity",
        "coral reef", "marine sponge", "ocean ecosystem",
    ),
    "decision analysis": (
        "multi-criteria decision analysis", "multi-criteria decision making",
        "multi-attribute decision making", "analytic hierarchy process",
        "data envelopment analysis", "importance-performance analysis",
    ),
    "statistical modelling": (
        "structural equation modeling", "structural equation modelling",
        "principal component analysis", "factor analysis", "meta-analysis",
        "regression analysis", "linear regression",
        "logistic regression", "mixed-effects model", "mixed effects model",
        "analysis of variance", "anova", "survival analysis",
        "time-series analysis", "time series analysis", "sensitivity analysis",
        "uncertainty quantification", "conformal prediction", "calibrated prediction", "ensemble uncertainty estimation", "measurement error modelling", "measurement error modeling", "latent variable modelling", "latent variable modeling", "longitudinal data analysis", "panel data analysis", "multilevel modelling", "multilevel modeling", "external validation", "mann-whitney u test", "mann whitney u test",
        "mann-whitney u tests", "mann whitney u tests",
        "wilcoxon signed-rank test", "wilcoxon signed rank test",
        "wilcoxon signed-rank tests", "wilcoxon signed rank tests",
        "student's t-test", "student's t-tests", "t-test", "t-tests",
        "chi-square test", "chi-square tests", "chi squared test", "kruskal-wallis test",
        "kruskal-wallis tests", "friedman test", "friedman tests",
        "spearman correlation", "pearson correlation",
        "nonparametric test", "non-parametric test", "nonparametric tests",
        "non-parametric tests",
    ),
    "analytical chemistry": (
        "mass spectrometry", "liquid chromatography-mass spectrometry",
        "liquid chromatography mass spectrometry", "gas chromatography-mass spectrometry",
        "gas chromatography mass spectrometry", "ultra-performance liquid chromatography tandem mass spectrometry",
        "ultra performance liquid chromatography tandem mass spectrometry",
        "uplc-ms/ms", "lc-ms/ms", "gc-ms", "high-performance liquid chromatography",
        "high performance liquid chromatography", "hplc",
    ),
    "simulation methods": (
        "monte carlo simulation", "discrete-event simulation",
        "agent-based simulation", "system dynamics model",
        "system dynamics modelling", "system dynamics modeling",
        "computational simulation", "numerical simulation",
    ),
    "experimental design": (
        "design of experiments", "factorial design", "quasi-experimental design",
        "response surface methodology", "controlled experiment", "field experiment",
        "randomized controlled trial", "randomised controlled trial", "longitudinal study design", "prospective cohort design", "panel study design",
    ),
    "qualitative analysis": (
        "thematic analysis", "qualitative content analysis", "content analysis",
        "grounded theory", "semi-structured interview", "semi structured interview",
    ),
    # Domain-agnostic structural bottlenecks. These are problem abstractions,
    # not claims about a specific scientific domain.
    "irregularly_sampled_time_series": (
        "irregularly sampled time series", "irregularly-sampled time series",
        "irregular sampling", "unevenly sampled time series",
    ),
    "small_sample_high_dimensional": (
        "small sample high dimensional", "small-sample high-dimensional",
        "high dimensional small sample", "p greater than n", "small n large p",
    ),
    "non_stationary_distribution_shift": (
        "non-stationary distribution shift", "nonstationary distribution shift",
        "distribution shift", "concept drift", "non-stationary data",
        "nonstationary data",
    ),
    "sparse_noisy_observations": (
        "sparse noisy observations", "sparse and noisy observations",
        "noisy sparse measurements", "sparse observations",
    ),
    "combinatorial_constraint_satisfaction": (
        "combinatorial constraint satisfaction", "combinatorial constraints",
        "constraint satisfaction problem", "combinatorial optimization under constraints",
    ),
    "multi_scale_coupling": (
        "multi-scale coupling", "multiscale coupling", "cross-scale coupling",
        "coupled across multiple scales",
    ),
    "partial_observability_latent_state": (
        "partial observability", "partially observable", "latent state estimation",
        "unobserved latent state", "partially observed system",
    ),
    "survey methods": (
        "questionnaire survey", "structured questionnaire", "cross-sectional survey",
        "delphi method", "survey instrument", "likert scale",
    ),
    "cross_sectional_design_constraint": (
        "cross-sectional design", "cross sectional design", "cross-sectional study",
        "cross sectional study", "cross-sectional data", "cross sectional data",
        "lack of longitudinal follow-up", "no longitudinal follow-up",
    ),
    "self_report_measurement_bias": (
        "self-reported measures", "self reported measures", "self-reported data",
        "self reported data", "self-report bias", "self report bias", "recall bias",
        "response bias", "common method bias", "measurement error",
    ),
    "limited_external_validity": (
        "limited generalizability", "limited generalisability", "poor generalizability",
        "poor generalisability", "limited external validity", "single regional context",
        "single-site study", "single-site", "single-center", "single-centre",
        "unrepresentative sample", "narrow sample",
    ),
}

# Directional, curated transfer hypotheses: a problem-domain concept may benefit
# from a method family developed elsewhere. These are retrieval bridges, not
# claims that the method is proven to solve the target problem.
TRANSFER_COMPATIBILITY = {
    "cross_sectional_design_constraint": ("causal inference","experimental design","statistical modelling"),
    "self_report_measurement_bias": ("psychometrics","statistical modelling","survey methods","bayesian inference"),
    "limited_external_validity": ("causal inference","machine learning","statistical modelling","experimental design"),
    "robotics": ("optimal control","reinforcement learning","computer vision","graph learning","bayesian inference","formal verification","sensor fusion"),
    "remote sensing": ("computer vision","graph learning","signal processing","bayesian inference","causal inference","topological data analysis","statistical modelling","simulation methods"),
    "geospatial analysis": ("graph learning","causal inference","bayesian inference","remote sensing","optimization","network science","statistical modelling","simulation methods"),
    "climate science": ("remote sensing","bayesian inference","causal inference","graph learning","optimization","signal processing","simulation methods","statistical modelling"),
    "materials engineering": ("computational chemistry","analytical chemistry","graph learning","bayesian inference","optimization","finite element analysis"),
    "energy storage": ("materials engineering","computational chemistry","bayesian inference","optimization","graph learning"),
    "fluid dynamics": ("optimal control","signal processing","graph learning","finite element analysis","digital twins","bayesian inference","simulation methods","experimental design"),
    "epidemiological modelling": ("causal inference","bayesian inference","network science","optimization","graph learning","simulation methods","experimental design","statistical modelling"),
    "ecological modelling": ("remote sensing","geospatial analysis","network science","bayesian inference","graph learning","simulation methods","statistical modelling"),
    "aerospace": ("optimal control","reinforcement learning","formal verification","signal processing","digital twins","bayesian inference","sensor fusion","simulation methods","experimental design","statistical modelling"),
    "medical imaging": ("computer vision","signal processing","bayesian inference","topological data analysis","graph learning"),
    "astrophysics": ("signal processing","bayesian inference","computer vision","topological data analysis","machine learning"),
    "molecular biology": ("graph learning","bayesian inference","causal inference","computational chemistry","analytical chemistry","optimization"),
    "multi-agent systems": ("reinforcement learning","optimal control","formal verification","optimization","network science"),
    "quantum technology": ("optimization","bayesian inference","formal verification","machine learning"),
    "nuclear energy systems": ("sustainability assessment","materials engineering","optimization","bayesian inference","remote sensing","causal inference","simulation methods","experimental design","statistical modelling"),
    "sustainability assessment": ("optimization","causal inference","bayesian inference","remote sensing","geospatial analysis","simulation methods","experimental design","statistical modelling"),
    "service quality": ("psychometrics","decision analysis","statistical modelling","causal inference","operations research","optimization","survey methods","qualitative analysis","experimental design"),
    "phytochemistry": ("computational chemistry","analytical chemistry","machine learning","bayesian inference","causal inference","graph learning","experimental design","statistical modelling","simulation methods"),
    "microbial natural products": ("computational chemistry","analytical chemistry","machine learning","graph learning","bayesian inference","optimization","experimental design","statistical modelling"),
    "hemovigilance": ("psychometrics","statistical modelling","survey methods","experimental design"),
    "cardiovascular physiology": ("signal processing","causal inference","bayesian inference","machine learning","optimization","experimental design","statistical modelling","simulation methods"),
    "psychometrics": ("bayesian inference","causal inference","optimization","statistical modelling","machine learning","survey methods","qualitative analysis","experimental design"),
    "marine ecology": ("remote sensing","geospatial analysis","network science","bayesian inference","machine learning","simulation methods","experimental design","statistical modelling"),
}

def transfer_bridges(problem_concepts: dict[str, list[str]], method_concepts: dict[str, list[str]]) -> list[dict]:
    """Return explicit phrase-grounded direct or curated directional bridges."""
    found = []
    for problem_concept, problem_phrases in problem_concepts.items():
        for method_concept, method_phrases in method_concepts.items():
            if problem_concept == method_concept:
                found.append({"problem_concept": problem_concept, "method_concept": method_concept,
                    "bridge_type": "shared_concept", "problem_phrases": problem_phrases,
                    "method_phrases": method_phrases,
                    "rationale": "Both statements explicitly mention the same mapped technical concept."})
            elif method_concept in TRANSFER_COMPATIBILITY.get(problem_concept, ()):
                found.append({"problem_concept": problem_concept, "method_concept": method_concept,
                    "bridge_type": "curated_method_transfer", "problem_phrases": problem_phrases,
                    "method_phrases": method_phrases,
                    "rationale": f"{method_concept} is a curated candidate method family for problems involving {problem_concept}; applicability requires scientific review."})
    return found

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
