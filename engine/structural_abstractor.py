"""Deterministic, evidence-preserving abstraction of scientific bottlenecks.

This module makes no model/API calls. It only emits abstractions when explicit
text patterns support them; candidate method families are retrieval hints, not
claims that a method will solve the source problem.
"""
from __future__ import annotations
import re

ABSTRACTOR_VERSION = "1.1"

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
    ("missing_or_weak_labels", [
        r"missing labels?", r"lack of labels?", r"lack of label information", r"limited label information",
        r"limited labels?", r"lack of labeled data", r"limited labeled data", r"scarce labeled data",
        r"label scarcity", r"insufficient annotations?", r"annotation bottleneck",
        r"few labeled (?:examples|samples|observations)",
    ], ["semi-supervised learning", "weak supervision", "active learning"]),
    ("coarse_or_limited_resolution", [
        r"coarse[- ]resolution", r"low[- ]resolution", r"insufficient spatial resolution",
        r"limited temporal resolution", r"resolution is too coarse", r"coarse spatial scale",
    ], ["super-resolution", "multiscale modelling", "spatiotemporal modelling"]),
    ("single_modality_information", [
        r"single[- ]modality", r"unimodal", r"single[- ]sensor", r"single modality",
        r"limited to one modality",
    ], ["multimodal fusion", "sensor fusion", "representation learning"]),
    ("model_opacity_interpretability", [
        r"black[- ]box", r"opaque model", r"lack of interpretability",
        r"poor interpretability", r"uninterpretable model", r"difficult to interpret",
    ], ["interpretable modelling", "explainable machine learning", "model transparency"]),
    ("cross_sectional_design_constraint", [
        r"cross[- ]sectional (?:design|study|data)", r"lack of longitudinal follow[- ]up",
        r"no longitudinal follow[- ]up", r"absence of temporal ordering",
    ], ["longitudinal study design", "panel data analysis", "quasi-experimental design"]),
    ("self_report_measurement_bias", [
        r"self[- ]reported (?:measures|data|outcomes)", r"self[- ]report bias",
        r"recall bias", r"response bias", r"common method bias", r"measurement error",
    ], ["psychometric validation", "measurement invariance", "measurement error modelling"]),
    ("limited_external_validity", [
        r"limited generalisability", r"limited generalizability", r"poor generalisability",
        r"poor generalizability", r"limited external validity", r"single[- ]regional context",
        r"single[- ]site", r"single[- ]center", r"single[- ]centre",
        r"unrepresentative sample", r"narrow sample",
    ], ["transportability analysis", "domain adaptation", "external validation"]),
    ("causal_identification_confounding", [
        r"unmeasured confounding", r"residual confounding", r"endogeneity",
        r"reverse causality", r"causal identification", r"confounding bias",
    ], ["causal inference", "instrumental variable analysis", "natural experiments"]),
    ("class_imbalance_rare_events", [
        r"class imbalance", r"highly imbalanced", r"rare event prediction",
        r"rare events", r"long[- ]tail distribution", r"minority class",
    ], ["cost-sensitive learning", "resampling methods", "anomaly detection"]),
    ("uncertainty_calibration", [
        r"poorly calibrated", r"miscalibrated", r"overconfident predictions",
        r"uncertainty is not quantified", r"lack of uncertainty quantification",
        r"unreliable confidence estimates",
    ], ["Bayesian inference", "conformal prediction", "ensemble uncertainty estimation"]),
    ("computational_scalability_constraint", [
        r"does not scale", r"poor scalability", r"computationally expensive",
        r"prohibitive computational cost", r"memory constraints", r"high computational burden",
    ], ["distributed computing", "approximate optimization", "model compression"]),
]

_DOMAIN_PATTERNS = [
    r"\b(?:wearable|ecg|electrocardiogra\w*|arrhythmia|antibody|protein|sequence variant|"
    r"viscosity|patient|clinical|crop|satellite|aircraft|vessel|tumou?r|bluetooth|variants?)\b"
]
_SEMANTIC_DESCRIPTORS = {
 "irregularly_sampled_time_series":"irregularly sampled temporal observations",
 "missing_or_incomplete_observations":"missing or incomplete observations",
 "sparse_noisy_observations":"sparse or noisy measurements",
 "small_sample_regime":"small-sample inference",
 "high_dimensional_predictors":"high-dimensional predictor spaces",
 "non_stationary_distribution_shift":"non-stationary data and distribution shift",
 "partial_observability_latent_state":"partially observed latent states",
 "combinatorial_constraint_satisfaction":"combinatorial constraints",
 "multi_scale_coupling":"coupled multi-scale systems",
 "missing_or_weak_labels":"missing or weak labels and limited annotations",
 "coarse_or_limited_resolution":"coarse or limited spatial and temporal resolution",
 "single_modality_information":"single-modality observations and limited information sources",
 "model_opacity_interpretability":"opaque models and limited interpretability",
 "cross_sectional_design_constraint":"cross-sectional study designs and limited temporal identification",
 "self_report_measurement_bias":"self-reported measurements and measurement bias",
 "limited_external_validity":"limited external validity and poor transportability across populations",
 "causal_identification_confounding":"causal identification under unmeasured confounding and endogeneity",
 "class_imbalance_rare_events":"learning and inference under severe class imbalance and rare events",
 "uncertainty_calibration":"reliable uncertainty quantification and calibrated predictive confidence",
 "computational_scalability_constraint":"computational and memory scalability constraints",
}
_BOOLEAN_PHRASES = {
 "irregularly_sampled_time_series":["irregular sampling","state estimation"],
 "missing_or_incomplete_observations":["missing observations","incomplete data"],
 "sparse_noisy_observations":["measurement noise","robust estimation","sparse reconstruction"],
 "small_sample_regime":["small sample","Bayesian inference","regularized estimation"],
 "high_dimensional_predictors":["high dimensional","dimensionality reduction","regularization"],
 "non_stationary_distribution_shift":["distribution shift","change point detection","domain adaptation"],
 "partial_observability_latent_state":["partial observability","latent state","Bayesian filtering"],
 "combinatorial_constraint_satisfaction":["constraint satisfaction","integer optimization"],
 "multi_scale_coupling":["multiscale modelling","hierarchical modelling"],
 "missing_or_weak_labels":["missing labels","weak supervision","active learning"],
 "coarse_or_limited_resolution":["coarse resolution","super resolution","multiscale modelling"],
 "single_modality_information":["single modality","multimodal fusion","sensor fusion"],
 "model_opacity_interpretability":["black box","model interpretability","explainable machine learning"],
 "cross_sectional_design_constraint":["cross-sectional design","longitudinal study design","panel data analysis"],
 "self_report_measurement_bias":["self-report bias","measurement invariance","measurement error"],
 "limited_external_validity":["limited external validity","transportability analysis","domain adaptation"],
 "causal_identification_confounding":["unmeasured confounding","causal identification","instrumental variable analysis"],
 "class_imbalance_rare_events":["class imbalance","cost-sensitive learning","rare event prediction"],
 "uncertainty_calibration":["uncertainty quantification","conformal prediction","calibrated prediction"],
 "computational_scalability_constraint":["computational cost","distributed computing","model compression"],
}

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


def select_diverse_structural_abstractions(candidates, max_items=3):
    """Choose a small, deterministic, bottleneck-diverse sample for retrieval."""
    valid=[x for x in candidates if isinstance(x,dict) and x.get("is_abstractable")]
    def key(item):
        types=tuple(sorted({x.get("bottleneck","") for x in item.get("structural_bottlenecks",[])}))
        evidence=item.get("source_evidence") or {}
        return (-len(types), -len(item.get("source_evidence",{}).get("evidence_spans",[])),
          types, str(evidence.get("title","")).casefold(),
          str(evidence.get("problem_sentence","")).casefold())
    ordered=sorted(valid,key=key)
    selected=[]; covered=set(); seen=set()
    for item in ordered:
        evidence=item.get("source_evidence") or {}
        identity=(str(evidence.get("title","")).casefold(),
          str(evidence.get("problem_sentence","")).casefold())
        if identity in seen: continue
        types={x.get("bottleneck") for x in item.get("structural_bottlenecks",[]) if x.get("bottleneck")}
        if not types or not (types-covered): continue
        selected.append(item); seen.add(identity); covered.update(types)
        if len(selected)>=max(1,int(max_items)): return selected
    for item in ordered:
        evidence=item.get("source_evidence") or {}
        identity=(str(evidence.get("title","")).casefold(),
          str(evidence.get("problem_sentence","")).casefold())
        if identity in seen: continue
        selected.append(item); seen.add(identity)
        if len(selected)>=max(1,int(max_items)): break
    return selected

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
    # Task wording is retained only when explicit; otherwise use the neutral
    # umbrella term "scientific inference". No target variable is invented.
    task_map=(("prediction",r"predict"),("estimation",r"estim"),("detection",r"detect"),
      ("reconstruction",r"reconstruct"),("classification",r"classif"),("forecasting",r"forecast"))
    task=[label for label,pattern in task_map if re.search(r"\b"+pattern+r"\w*\b",sentence,re.I)]
    task_label=", ".join(task[:2]) if task else "scientific inference"
    descriptors=[_SEMANTIC_DESCRIPTORS[x["bottleneck"]] for x in structural[:2]]
    families=[]
    for position in range(max((len(x["candidate_method_families"]) for x in structural),default=0)):
        for item in structural:
            options=item["candidate_method_families"]
            if position<len(options) and options[position] not in families:
                families.append(options[position])
            if len(families)>=3: break
        if len(families)>=3: break
    semantic=("Methods for "+ " and ".join(descriptors)+
      "; candidate methods: "+", ".join(families)+
      "; support "+task_label+" under these constraints.")
    semantic=" ".join(semantic.split())
    if len(semantic.split())<15:
        semantic=" ".join((semantic+" across varied scientific measurement and modelling settings").split())
    semantic=semantic[:300]
    boolean_phrases=[]
    for position in range(max((len(_BOOLEAN_PHRASES[x["bottleneck"]]) for x in structural),default=0)):
        for item in structural:
            options=_BOOLEAN_PHRASES[item["bottleneck"]]
            if position<len(options) and options[position] not in boolean_phrases:
                boolean_phrases.append(options[position])
            if len(boolean_phrases)>=3: break
        if len(boolean_phrases)>=3: break
    boolean=" OR ".join('"'+phrase+'"' for phrase in boolean_phrases[:3])
    return {"is_abstractable":True,"reject_reason":None,
      "stripped_domain_terms":domain_terms,
      "structural_bottlenecks":structural,
      "observed_bottleneck":"; ".join(x["bottleneck"].replace("_"," ") for x in structural),
      "scientific_task_cues":task,
      "semantic_query":semantic,"boolean_query":boolean,
      "query_constraints":{"semantic_word_count":len(semantic.split()),
        "semantic_min_words":15,"semantic_max_words":35,"semantic_max_chars":300,"boolean_max_quoted_phrases":3,
        "boolean_operator_count":max(0,len(re.findall(r"\b(?:AND|OR)\b",boolean)))},
      "source_evidence":{"title":title,"field":field,"problem_sentence":sentence,
        "evidence_spans":evidence},
      "abstraction_version":ABSTRACTOR_VERSION,
      "interpretation":"Deterministic retrieval abstraction; not a validated scientific explanation."}
