"""Deterministic, evidence-preserving abstraction of scientific bottlenecks.

This module makes no model/API calls. It only emits abstractions when explicit
text patterns support them; candidate method families are retrieval hints, not
claims that a method will solve the source problem.
"""
from __future__ import annotations
import re

ABSTRACTOR_VERSION = "1.0"

_PATTERNS = [
    ("irregularly_sampled_time_series", [
        r"irregular(?:ly)? sampled", r"uneven(?:ly)? sampled", r"non.?uniform sampling",
        r"irregular sampling", r"irregular time series", r"unequal time intervals",
    ], ["irregular-time inference", "state-space estimation"]),
    ("missing_or_incomplete_observations", [
        r"packet dropouts?", r"data dropouts?", r"missing (?:data|observations|measurements|segments)",
        r"intermittent (?:data|measurements|observations)", r"data loss", r"communication dropouts?",
    ], ["missing-data inference", "state estimation"]),
    ("sparse_noisy_observations", [
        r"noisy observations?", r"measurement noise", r"motion artifacts?", r"motion artefacts?",
        r"low signal.to.noise", r"sparse observations?", r"corrupted measurements?",
    ], ["robust estimation", "signal denoising", "sparse reconstruction"]),
    ("small_sample_regime", [
        r"small sample(?: size)?", r"few (?:dozen|hundred|tens of) (?:sequence )?(?:samples|observations|cases|variants)",
        r"limited (?:training )?data", r"scarce labeled data", r"data scarcity",
    ], ["regularized estimation", "Bayesian inference", "small-sample validation"]),
    ("high_dimensional_predictors", [
        r"high.dimensional", r"many more (?:features|variables|predictors) than",
        r"large feature space", r"large number of predictors",
    ], ["regularization", "dimensionality reduction"]),
    ("non_stationary_distribution_shift", [
        r"distribution shift", r"concept drift", r"non.stationary", r"changing data distribution",
        r"domain shift", r"temporal drift",
    ], ["change-point detection", "domain adaptation"]),
    ("partial_observability_latent_state", [
        r"partially observable", r"partial observability", r"latent state",
        r"hidden state", r"incomplete state information",
    ], ["state-space inference", "Bayesian filtering"]),
    ("combinatorial_constraint_satisfaction", [
        r"combinatorial explosion", r"combinatorial constraints?", r"constraint satisfaction",
        r"large discrete search space", r"combinatorial optimization",
    ], ["constraint programming", "integer optimization"]),
    ("multi_scale_coupling", [
        r"multi.scale", r"multiple spatial scales", r"cross.scale interactions?",
        r"coupled scales", r"hierarchical temporal scales",
    ], ["multiscale modelling", "hierarchical modelling"]),
]

_DOMAIN_PATTERNS = [
    r"\b(?:wearable|ecg|electrocardiogra\w*|arrhythmia|antibody|protein|sequence variant|"
    r"viscosity|patient|clinical|crop|satellite|aircraft|vessel|tumou?r|bluetooth|variants?)\b"
]
_GENERIC = {"the","and","for","with","from","into","among","using","study","analysis","effect",
 "impact","research","paper","problem","problems","challenge","challenges","remain","remains",
 "difficult","challenging","limited","data","method","methods","model","models","approach",
 "system","systems","based","novel","proposed","we","our","this","that","these","those",
 "few","dozen","small","high","large","number","many","lack","lacks","due","because"}

def _clean(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()

def _phrase_evidence(sentence, patterns):
    hits=[]
    for pattern in patterns:
        for match in re.finditer(pattern, sentence, re.I):
            phrase=match.group(0)
            if phrase.casefold() not in {x.casefold() for x in hits}:
                hits.append(phrase)
    return hits

def _query_terms(sentence, evidence):
    value=sentence.casefold()
    for phrase in sorted(evidence, key=len, reverse=True):
        value=value.replace(phrase.casefold(), " ")
    tokens=re.findall(r"[a-z][a-z0-9-]{2,}", value)
    return [x for x in dict.fromkeys(tokens) if x not in _GENERIC and not any(
        re.search(p,x,re.I) for p in _DOMAIN_PATTERNS)]

def _boolean_query(terms):
    terms=terms[:6]
    phrases=[" ".join(terms[i:i+2]) for i in range(0,min(len(terms),6),2)]
    phrases=[p for p in phrases if len(p.split())==2]
    return " OR ".join('"'+p+'"' for p in phrases[:3])

def abstract_problem(title, field, problem_sentence):
    """Return a deterministic abstraction with source evidence and conservative gates."""
    title,field,sentence=map(_clean,(title,field,problem_sentence))
    if len(sentence)<35:
        return {"is_abstractable":False,"reject_reason":"problem_sentence_too_short",
          "abstraction_version":ABSTRACTOR_VERSION}
    structural=[]
    for name,patterns,families in _PATTERNS:
        evidence=_phrase_evidence(sentence,patterns)
        if evidence:
            structural.append({"bottleneck":name,"evidence":evidence,
              "evidence_level":"explicit","candidate_method_families":families})
    # Do not infer high dimensionality from sequence data or small sample size.
    domain_terms=sorted({m.group(0).casefold() for p in _DOMAIN_PATTERNS
      for m in re.finditer(p,title+" "+sentence,re.I)})
    if not structural:
        return {"is_abstractable":False,"reject_reason":"no_supported_structural_bottleneck",
          "stripped_domain_terms":domain_terms,"abstraction_version":ABSTRACTOR_VERSION}
    evidence=[x for item in structural for x in item["evidence"]]
    terms=_query_terms(sentence,evidence)
    if len(terms)<2:
        return {"is_abstractable":False,"reject_reason":"insufficient_domain_neutral_query_terms",
          "structural_bottlenecks":structural,"stripped_domain_terms":domain_terms,
          "abstraction_version":ABSTRACTOR_VERSION}
    # The target variable is preserved separately and never fabricated.
    target_markers=("predict","prediction","estimate","estimation","detect","detection",
      "reconstruct","reconstruction","classify","classification","forecast","forecasting")
    task=[x for x in target_markers if re.search(r"\b"+x+r"\w*\b",sentence,re.I)]
    semantic=" ".join(terms[:35])[:300]
    boolean=_boolean_query(terms)
    return {"is_abstractable":True,"reject_reason":None,
      "stripped_domain_terms":domain_terms,
      "structural_bottlenecks":structural,
      "observed_bottleneck":"; ".join(x["bottleneck"].replace("_"," ") for x in structural),
      "scientific_task_cues":task,
      "semantic_query":semantic,"boolean_query":boolean,
      "query_constraints":{"semantic_word_count":len(semantic.split()),
        "semantic_max_chars":300,"boolean_max_quoted_phrases":3,
        "boolean_operator_count":max(0,len(re.findall(r"\b(?:AND|OR)\b",boolean)))},
      "source_evidence":{"title":title,"field":field,"problem_sentence":sentence,
        "evidence_spans":evidence},
      "abstraction_version":ABSTRACTOR_VERSION,
      "interpretation":"Deterministic retrieval abstraction; not a validated scientific explanation."}
