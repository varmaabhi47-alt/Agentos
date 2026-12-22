"""Cross-field problem-to-method hypothesis discovery."""
from __future__ import annotations
import re
from collections import Counter
from datetime import datetime,timezone
from engine.discovery import concepts, transfer_bridges, CONCEPTS, ONTOLOGY_VERSION
from engine.free_ai import analyse
from engine.opportunity import rank_candidates, _task_terms
from engine.citation_graph import build_citation_graph
from engine.sources import fetch_openalex_prior_art
from engine.structural_abstractor import abstract_problem

PROBLEM_CUES=("remain challenging","remains challenging","remain difficult","remains difficult","remain difficult to overcome",
 "limitation","limitations","limited by","is limited","are limited","restricts","restricted by","constrained by","research gap","knowledge gap","lack of","cannot","unable to",
 "poor performance","still difficult","future work","future research","open problem","unsolved",
 "bottleneck","not yet","has not been","have not been","underexplored","under-explored",
 "insufficient","inadequate","fails to","failure to","challenge remains","major challenge",
 "did not evaluate","not evaluated","not assessed","not captured","fails to capture","cannot capture","cannot distinguish","not robust","does not generalize","does not generalise",
 "key challenge","significant challenge","face challenges","faces challenges",
 "face a challenge","faces a challenge","facing challenges","remains unclear","remain unclear",
 "not well understood","poorly understood","limited understanding","not sufficient",
 "not enough","does not fully determine","does not adequately explain","cannot fully explain",
 "not been investigated","has not been investigated","have not been investigated")
METHOD_CUES=("we propose","we present","we introduce","we develop","we demonstrate","we apply",
 "our method","our approach","our framework","our model","the proposed","a novel","algorithm","framework","approach","method",
 "we used","we employ","we employed","we conducted","we performed","we implemented",
 "we estimate","we fit","we trained","we benchmark","we compare","we validate","we tested",
 "was used","were used","was applied","were applied","was conducted","were conducted",
 "was performed","were performed","was implemented","were implemented","using",
 "utilizing","utilising","employed","implemented","evaluated","tested","estimated",
 "measured","simulated","simulation","analysis using","based on")
# Only technique/method families qualify as transferable methods.
# Broad subject or material categories are intentionally excluded.
METHOD_CONCEPTS = frozenset({
    "reinforcement learning", "machine learning", "computer vision", "graph learning", "robotics", "multi-agent systems", "distributed computing",
    "bayesian inference", "causal inference", "optimal control", "control theory",
    "signal processing", "information theory", "optimization", "operations research",
    "network science", "topological data analysis", "federated learning",
    "privacy-preserving computation", "remote sensing", "geospatial analysis",
    "computational chemistry", "finite element analysis", "digital twins",
    "formal verification", "sensor fusion", "decision analysis", "statistical modelling",
    "psychometrics", "epidemiological modelling", "ecological modelling",
    "simulation methods", "experimental design", "qualitative analysis", "survey methods",
    "analytical chemistry",
})

STOP=set("""a an the and or but if while with without in on at by for from of to into via is are was were
be been being this that these those it its we our they their can could may might will would should
have has had do does did using use used based study paper method methods results show shows shown
propose proposed present presented develop developed demonstrate demonstrated approach framework model
models algorithm algorithms""".split())

def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+",text or "") if len(s.strip())>=35]

def _terms(text):
    return {w for w in re.findall(r"[a-z][a-z0-9-]{2,}",(text or "").lower()) if w not in STOP}

def _readable_english_evidence(text):
    """Reject visibly corrupted PDF text before treating it as a method/problem cue."""
    value = text or ""
    if any(ord(ch) < 32 and ch not in "\n\t\r" for ch in value):
        return False
    letters = [ch for ch in value if ch.isalpha()]
    words = re.findall(r"[A-Za-z]+", value)
    if len(letters) < 12 or len(words) < 6:
        return False
    # PDF extraction can leave sentence fragments such as "vidual ... for E."
    last_token = value.strip().split()[-1] if value.strip().split() else ""
    if len(last_token.rstrip(".")) == 1 and last_token.endswith(".") and last_token[0].isupper():
        return False
    ascii_letters = sum(ch.isascii() for ch in letters)
    return ascii_letters / len(letters) >= 0.85 and "\ufffd" not in value

def _is_result_only_problem(sentence):
    """Avoid treating a reported null/weak statistical result as an unresolved research problem."""
    value=(sentence or "").casefold()
    patterns=(
        r"lack of (?:a )?significant (?:correlation|association|difference|relationship)",
        r"no significant (?:correlation|association|difference|relationship)",
        r"(?:correlation|association|difference|relationship) was not significant",
        r"not statistically significant",
    )
    return any(re.search(pattern,value) for pattern in patterns)

def extract_named_research_sections(full_text):
    """Extract explicit research sections using normalized, conservative heading matching."""
    lines=(full_text or "").splitlines()
    boundaries=[]; inline_sections={}
    for i,line in enumerate(lines):
        candidate=line.strip()
        candidate=re.sub(r"^#{1,6}\s*","",candidate)
        candidate=re.sub(r"^\d+(?:\.\d+)*[.)]?\s*","",candidate)
        candidate=re.sub(r"^[A-Z][.)]\s*","",candidate)
        title,separator,inline=candidate.partition(":")
        if not separator:
            title=candidate
            inline=""
        name=re.sub(r"\s+"," ",title.casefold()).strip(" .-–—")
        if re.fullmatch(r"(?:(?:research|study|methodological|practical) )?limitations?(?: (?:and|&) (?:implications|future (?:work|research|directions)|recommendations))?",name):
            kind="limitations_and_future" if "future" in name else "limitations"
        elif re.fullmatch(r"future (?:work|research|directions)|directions for future research",name):
            kind="future_work"
        elif name=="discussion":
            kind="discussion"
        elif name in ("conclusion","conclusions","concluding remarks"):
            kind="conclusion"
        elif name in ("methods","materials and methods","materials methods","methodology",
          "research methodology","proposed method","proposed approach","methodological approach","approach",
          "methods and materials","materials & methods","method and materials","experimental methods",
          "experimental setup","data and methods","model development","model architecture","algorithm design","implementation details"):
            kind="methods"
        elif name in ("introduction","background","literature review","related work","results",
          "results and discussion","findings","experiments","evaluation","case study",
          "references","bibliography","works cited","literature cited","acknowledgements",
          "acknowledgments","appendix","appendices"):
            kind="stop"
        else:
            continue
        boundaries.append((i,kind))
        if inline.strip() and kind!="stop":
            inline_sections.setdefault(kind,[]).append(inline.strip())
    sections={}
    for pos,(line_start,kind) in enumerate(boundaries):
        line_end=boundaries[pos+1][0] if pos+1<len(boundaries) else len(lines)
        body="\n".join(lines[line_start+1:line_end]).strip()
        if not body or kind=="stop":
            continue
        if kind=="limitations_and_future":
            sections.setdefault("limitations",[]).append(body)
            sections.setdefault("future_work",[]).append(body)
        else:
            sections.setdefault(kind,[]).append(body)
    result={kind:"\n".join(parts) for kind,parts in sections.items()}
    for kind,parts in inline_sections.items():
        inline="\n".join(parts)
        if kind=="limitations_and_future":
            result["limitations"]="\n".join([inline,result.get("limitations","")]).strip()
            result["future_work"]="\n".join([inline,result.get("future_work","")]).strip()
        else:
            result[kind]="\n".join([inline,result.get(kind,"")]).strip()
    return result

def _is_genuine_problem_sentence(sentence, source_kind=None):
    """Require an actual unresolved limitation or actionable future-work claim."""
    value=(sentence or "").casefold()
    if len(value)<35 or _is_result_only_problem(value): return False
    if source_kind=="limitations":
        return bool(re.search(
          r"\b(?:limitation|limited by|constrain(?:ed|s|ing)?|restrict(?:ed|s|ing)?|"
          r"cannot|unable to|lack(?:s|ing)?|insufficient|inadequate|bias|remain(?:s)? challenging|remain(?:s)? difficult|not well understood|"
          r"not (?:been )?(?:validated|tested|examined|measured|addressed|captured)|"
          r"did not (?:evaluate|assess|measure|test|validate|capture)|fails? to capture|cannot capture|cannot distinguish|not robust|does not generalize|does not generalise|"
          r"single[- ](?:site|center|centre|region)|small sample|short follow[- ]up|unrepresentative sample)\b",value))
    if source_kind=="future_work":
        return bool(re.search(
          r"\b(?:future (?:work|research|stud(?:y|ies)|investigation)|"
          r"further (?:research|work|investigation|validation|study)|"
          r"should (?:be )?(?:investigated|examined|tested|validated|explored|evaluated|extended|replicated|compared)|"
          r"(?:future studies|future work|further research) (?:could|should|may|might)|"
          r"we recommend (?:that )?(?:future|further)|"
          r"need(?:s)? to (?:be )?(?:investigated|examined|tested|validated|explored|evaluated)|"
          r"remain(?:s)? (?:unclear|unknown|unresolved|underexplored)|"
          r"remain(?:s)? to be (?:determined|established|tested|validated)|"
          r"has yet to be (?:tested|validated|established)|"
          r"warrant(?:s)? further|await(?:s)? further|additional (?:studies|research|validation))\b",value))
    return any(cue in value for cue in PROBLEM_CUES) and not re.match(
      r"^(?:in this paper|this paper|this study) (?:we )?(?:propose|present|introduce|develop)",value)
def _problem_evidence_score(sentence, source_kind=None):
    """Rank evidence by specificity and provenance; not a probability."""
    value=(sentence or "").casefold()
    score={"limitations":7,"limitations_and_future":7,"future_work":6,"discussion":4,"conclusion":3}.get(source_kind,1)
    if re.search(r"\b(?:cannot|unable to|fails? to|lack(?:s|ing)?|insufficient|inadequate|limited by|constrain(?:ed|s|ing)?|restrict(?:ed|s|ing)?|bias|not validated|not tested)\b",value): score+=3
    if re.search(r"\b(?:because|due to|owing to|as a result of|which limits|thereby|leading to)\b",value): score+=2
    if re.search(r"\b(?:single[- ]site|single[- ]center|single[- ]centre|small sample|short follow[- ]up|low signal|missing data|sparse|noisy|unbalanced|rare events|external validation|generalizability|generalisability)\b",value): score+=2
    if 15<=len(value.split())<=55: score+=1
    if re.search(r"\b(?:this study has several limitations|there are some limitations|more research is needed)\b",value) and len(value.split())<16: score-=3
    return max(0,score)

def _method_evidence_score(sentence, source_kind=None):
    """Prioritize concrete, implemented or evaluated methods over vague mentions."""
    value=(sentence or "").casefold()
    score=5 if source_kind=="methods" else 1
    if re.search(r"\b(?:we propose|we introduce|we develop|we implement|we apply|we employ|we use|we train|we fit|we estimate|we evaluate|we validate|we compare)\b",value): score+=3
    if re.search(r"\b(?:algorithm|architecture|estimator|solver|optimizer|optimiser|filter|controller|protocol|pipeline|framework|model)\b",value): score+=1
    if re.search(r"\b(?:outperform|improv(?:e|ed|es)|reduce[sd]?|increase[sd]?|validated|benchmark|ablation|compared with|baseline)\b",value): score+=1
    if len(value.split())>=12: score+=1
    return score

def _structured_abstract_problem_kind(sentence):
    """Recognize explicit structured-abstract labels as evidence provenance."""
    value=(sentence or "").strip()
    if re.match(r"^(?:research\s+)?limitations?(?:\s*/\s*implications)?\b",value,re.I):
        return "limitations"
    if re.match(r"^(?:future\s+(?:work|research|directions)|directions\s+for\s+future\s+research)\b",value,re.I):
        return "future_work"
    return None


def extract_statements(paper):
    abstract=paper.get("abstract") or ""; full=paper.get("full_text") or ""
    used_full_text=bool(full and len(full)>=100)
    text=full if used_full_text else abstract
    if used_full_text:
        lines=text.splitlines()
        for index,line in enumerate(lines):
            if re.match(r"^\s*(?:#{1,6}\s*)?(?:\d+(?:\.\d+)*[.)]?\s*)?(?:references|bibliography|works cited|literature cited)\s*$",line.strip(),re.I):
                text="\n".join(lines[:index])
                break
    named_sections=extract_named_research_sections(full) if full else {}
    problem_candidates=[]; problem_sources={}; problem_scores={}
    for kind in ("limitations","future_work","discussion","conclusion"):
        for sentence in _sentences(named_sections.get(kind,"")):
            if not _readable_english_evidence(sentence) or not _is_genuine_problem_sentence(sentence,kind): continue
            if sentence.casefold() not in {x.casefold() for x in problem_candidates}:
                problem_candidates.append(sentence); problem_sources[sentence]="dedicated_"+kind
                problem_scores[sentence]=_problem_evidence_score(sentence,kind)
    # Abstract/full-text fallback catches limitations not placed under a formal heading.
    all_sentences=[s for s in _sentences(text) if _readable_english_evidence(s)]
    for sentence in all_sentences:
        structured_kind=_structured_abstract_problem_kind(sentence)
        if not _is_genuine_problem_sentence(sentence,structured_kind): continue
        if sentence.casefold() not in {x.casefold() for x in problem_candidates}:
            problem_candidates.append(sentence)
            section_source=next((kind for kind in ("limitations","future_work","discussion","conclusion")
              if sentence.casefold() in {x.casefold() for x in _sentences(named_sections.get(kind,""))}),None)
            evidence_kind=section_source or structured_kind
            source=("dedicated_"+section_source if section_source else
                    "structured_abstract_"+structured_kind if structured_kind else
                    "full_text_or_abstract_cue")
            problem_sources[sentence]=source
            problem_scores[sentence]=_problem_evidence_score(sentence,evidence_kind)
    # Explicit Methods sections expand coverage beyond abstract-only method cues.
    method_candidates=[]; method_sources={}; method_scores={}
    for sentence in _sentences(named_sections.get("methods","")):
        if _readable_english_evidence(sentence) and (set(concepts(sentence)) & METHOD_CONCEPTS):
            if sentence.casefold() not in {x.casefold() for x in method_candidates}:
                method_candidates.append(sentence); method_sources[sentence]="dedicated_methods"
                method_scores[sentence]=_method_evidence_score(sentence,"methods")
    method_cue_candidates=[s for s in all_sentences if any(c in s.casefold() for c in METHOD_CUES)]
    for sentence in method_cue_candidates:
        if not (set(concepts(sentence)) & METHOD_CONCEPTS): continue
        if sentence.casefold() not in {x.casefold() for x in method_candidates}:
            method_candidates.append(sentence); method_sources[sentence]="method_cue"
            method_scores[sentence]=_method_evidence_score(sentence)
    rejected_methods=[s for s in method_cue_candidates if not (set(concepts(s)) & METHOD_CONCEPTS)]
    problem_candidates=sorted(problem_candidates,key=lambda x:(-problem_scores.get(x,0),-len(x),x.casefold()))[:8]
    method_candidates=sorted(method_candidates,key=lambda x:(-method_scores.get(x,0),-len(x),x.casefold()))[:8]
    return {"problems":problem_candidates,"methods":method_candidates,
      "problem_evidence_sources":{k:problem_sources[k] for k in problem_candidates},
      "problem_evidence_scores":{k:problem_scores.get(k,0) for k in problem_candidates},
      "method_evidence_sources":{k:method_sources[k] for k in method_candidates},
      "method_evidence_scores":{k:method_scores.get(k,0) for k in method_candidates},
      "dedicated_limitations_sections_found":bool(named_sections.get("limitations")),
      "dedicated_future_work_sections_found":bool(named_sections.get("future_work")),
      "dedicated_methods_section_found":bool(named_sections.get("methods")),
      "named_research_sections_found":sorted(named_sections),
      "method_cue_sentences_seen":len(method_cue_candidates),
      "method_cues_rejected_without_method_family":len(rejected_methods),
      "method_cue_examples_rejected":rejected_methods[:3],
      "abstract":abstract,"context_text":text,"named_research_sections":named_sections,
      "evidence_scope":"open_access_full_text" if used_full_text else "abstract"}
def _similarity(a,b):
    """Measure sentence overlap after removing generic ML/research vocabulary."""
    x,y=_task_terms(a),_task_terms(b); shared=sorted(x&y)
    return len(shared)/max(1,len(x|y)),shared

_ANAPHORIC_PROBLEM_CUES = (
    "these challenges", "these issues", "these limitations", "these problems",
    "such challenges", "such issues", "this challenge", "this limitation",
    "this problem", "this gap", "this bottleneck", "these gaps",
)

def _grounded_problem_concepts(context, problem):
    """Map a problem using its own wording, or one explicitly linked antecedent sentence.

    A neighbouring sentence is admitted only when the cue sentence contains an
    anaphoric reference. This recovers concise statements such as 'these
    limitations remain unresolved' without importing unrelated abstract topics.
    """
    sentences = _sentences(context)
    try:
        index = next(i for i, sentence in enumerate(sentences)
                     if sentence.casefold() == problem.casefold())
    except StopIteration:
        index = -1
    statement_terms = _terms(problem)
    mapped = {}
    for concept, phrases in concepts(context).items():
        grounded = [phrase for phrase in phrases if (_terms(phrase) & statement_terms)]
        if not grounded and index >= 0 and any(cue in problem.casefold() for cue in _ANAPHORIC_PROBLEM_CUES):
            neighbours = sentences[max(0, index - 1):index] + sentences[index + 1:index + 2]
            for phrase in phrases:
                phrase_terms = _terms(phrase)
                if any(phrase_terms & _terms(sentence) for sentence in neighbours):
                    grounded.append(phrase)
        if grounded:
            mapped[concept] = grounded
    return mapped

def find_problem_solution_candidates(papers,limit=30):
    extracted=[(p,extract_statements(p)) for p in papers]; output=[]
    for pa,da in extracted:
        for problem in da["problems"]:
            # Cue sentences can be generic. Use same-paper context only when a
            # matched technical phrase is anchored to wording in this specific
            # problem sentence; otherwise unrelated abstract topics leak into
            # the problem side (for example, "medicinal plants" beside a
            # generic "knowledge gap" statement).
            pconcepts=_grounded_problem_concepts(da["context_text"], problem)
            for pb,db in extracted:
                if pa is pb or (pa.get("doi") and pa.get("doi")==pb.get("doi")): continue
                fa=pa.get("field") or "Unclassified"; fb=pb.get("field") or "Unclassified"
                if fa.casefold()==fb.casefold() or "unclassified" in (fa.casefold(),fb.casefold()): continue
                for method in db["methods"]:
                    score,shared=_similarity(problem,method)
                    mconcepts={k:v for k,v in concepts(method).items() if k in METHOD_CONCEPTS}
                    bridges=transfer_bridges(pconcepts,mconcepts)
                    # Limitation-specific bridges are allowed only when the
                    # problem phrase and the solution method family are both
                    # explicitly present in their respective source sentences.
                    structural=abstract_problem(pa.get("title",""),fa,problem)
                    if structural.get("is_abstractable"):
                        for bottleneck in structural.get("structural_bottlenecks",[]):
                            for family in bottleneck.get("candidate_method_families",[]):
                                if re.search(r"(?<![a-z0-9])"+re.escape(family)+r"(?![a-z0-9])",method,re.I):
                                    bridges.append({"problem_concept":bottleneck["bottleneck"],
                                      "method_concept":family,"bridge_type":"curated_method_transfer",
                                      "problem_phrases":bottleneck.get("evidence",[]),
                                      "method_phrases":[family],
                                      "rationale":"Explicit limitation cue and explicit candidate method-family phrase; applicability requires scientific review."})
                    if not bridges: continue
                    bridge=sorted({x["problem_concept"]+" → "+x["method_concept"] for x in bridges})
                    output.append({"problem_paper":pa.get("title","Untitled"),"problem_url":pa.get("url",""),
                      "problem_field":fa,"problem_date":pa.get("date",""),"problem_source":pa.get("source","Unknown"),
                      "problem_statement":problem,"problem_evidence_source":da.get("problem_evidence_sources",{}).get(problem,"unknown"),
                      "problem_evidence_score":da.get("problem_evidence_scores",{}).get(problem,0),
                      "structural_abstraction":structural,"method_paper":pb.get("title","Untitled"),
                      "method_url":pb.get("url",""),"method_field":fb,"method_date":pb.get("date",""),
                      "method_source":pb.get("source","Unknown"),
                      "method_citation_parents":pb.get("citation_parent_papers",[]),
                      "candidate_method_statement":method,
                      "method_evidence_source":db.get("method_evidence_sources",{}).get(method,"unknown"),
                      "method_evidence_score":db.get("method_evidence_scores",{}).get(method,0),
                      "shared_terms":shared,"mapped_bridges":bridge,"transfer_paths":bridges,
                      "problem_concepts":sorted(pconcepts),"method_concepts":sorted(mconcepts),
                      "problem_concept_evidence":{k:v for k,v in pconcepts.items()},
                      "method_concept_evidence":{k:v for k,v in mconcepts.items()},
                      "concept_evidence_scope":"same_paper_abstract_or_extracted_full_text",
                      "lexical_overlap":round(score,4),
                      "evidence_scope":da["evidence_scope"] if da["evidence_scope"]==db["evidence_scope"] else "mixed_full_text_and_abstract",
                      "interpretation":"Unverified cross-field hypothesis. This method has not been shown to solve the target problem.",
                      "validation_needed":["Verify claims and assumptions in both papers.","Compare against the target paper's baseline.",
                        "Run a controlled experiment and report negative results too."]})
    # One discovery per distinct source-paper pair. Multiple cue sentences from
    # the same two papers must not consume the candidate or AI-analysis budget.
    ranked=rank_candidates(output,papers)
    unique=[]; seen_pairs=set()
    for item in ranked:
        key=(item["problem_url"] or item["problem_paper"],item["method_url"] or item["method_paper"])
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        unique.append(item)
    # Balance candidate coverage across distinct problem papers. One source
    # paper may contribute no more than two method leads to a single scan.
    buckets={}; order=[]
    for item in unique:
        key=item["problem_url"] or item["problem_paper"]
        if key not in buckets: buckets[key]=[]; order.append(key)
        if len(buckets[key])<2: buckets[key].append(item)
    balanced=[]
    while len(balanced)<max(1,limit):
        added=False
        for key in order:
            if buckets[key]:
                balanced.append(buckets[key].pop(0)); added=True
                if len(balanced)>=max(1,limit): break
        if not added: break
    return balanced

def candidate_generation_diagnostics(papers):
    """Expose where the deterministic retrieval funnel gains or loses candidates."""
    problem_total=method_total=bridge_statement_pairs=cross_field_paper_pairs=0
    problem_statements_without_grounded_concept=0
    problem_statements_with_grounded_concept=0
    method_statements_without_method_family=0
    method_cue_sentences_seen=method_cues_rejected=0
    pairs_rejected_without_problem_concept=0
    pairs_rejected_without_compatible_bridge=0
    pairs_with_compatible_bridge=0
    problem_counts=Counter(); method_counts=Counter()
    topic_counts=Counter(); unmapped_problem_examples=[]; unmapped_method_examples=[]
    extracted=[(p,extract_statements(p)) for p in papers]
    for paper,data in extracted:
        for topic in (paper.get("topics") or []):
            if isinstance(topic,dict) and topic.get("name"):
                topic_counts[topic["name"]]+=1
        for statement in data["problems"]:
            problem_total+=1
            mapped=_grounded_problem_concepts(data["context_text"], statement)
            problem_counts.update(mapped.keys())
            if mapped:
                problem_statements_with_grounded_concept+=1
            else:
                problem_statements_without_grounded_concept+=1
            if not mapped and len(unmapped_problem_examples)<50:
                unmapped_problem_examples.append({
                  "paper":paper.get("title","Untitled"),
                  "field":paper.get("field","Unclassified"),
                  "statement":statement[:500],
                  "abstract_context":data["context_text"][:900]
                })
        method_cue_sentences_seen+=data.get("method_cue_sentences_seen",0)
        method_cues_rejected+=data.get("method_cues_rejected_without_method_family",0)
        for statement in data.get("method_cue_examples_rejected",[]):
            if len(unmapped_method_examples)<50:
                unmapped_method_examples.append({"paper":paper.get("title","Untitled"),
                  "field":paper.get("field","Unclassified"),"statement":statement[:500]})
        for statement in data["methods"]:
            method_total+=1
            mapped_methods=set(concepts(statement)) & METHOD_CONCEPTS
            method_counts.update(mapped_methods)
            if not mapped_methods:
                method_statements_without_method_family+=1
    for pa,da in extracted:
        if not da["problems"]: continue
        for pb,db in extracted:
            if pa is pb: continue
            fa=(pa.get("field") or "Unclassified").casefold()
            fb=(pb.get("field") or "Unclassified").casefold()
            if fa==fb or "unclassified" in (fa,fb) or not db["methods"]: continue
            cross_field_paper_pairs+=1
            found=False
            pair_had_grounded_problem=False
            for problem in da["problems"]:
                pc=_grounded_problem_concepts(da["context_text"], problem)
                if not pc:
                    continue
                pair_had_grounded_problem=True
                for method in db["methods"]:
                    mc={k:v for k,v in concepts(method).items() if k in METHOD_CONCEPTS}
                    if transfer_bridges(pc,mc):
                        found=True
                        break
                if found:
                    break
            if found:
                bridge_statement_pairs+=1
                pairs_with_compatible_bridge+=1
            elif not pair_had_grounded_problem:
                pairs_rejected_without_problem_concept+=1
            else:
                pairs_rejected_without_compatible_bridge+=1
    return {
      "problem_statements_checked":problem_total,
      "problem_statements_with_grounded_concept":problem_statements_with_grounded_concept,
      "problem_statements_without_grounded_concept":problem_statements_without_grounded_concept,
      "method_statements_checked":method_total,
      "method_statements_without_method_family":method_statements_without_method_family,
      "method_cue_sentences_seen":method_cue_sentences_seen,
      "method_cues_rejected_without_mapped_method_family":method_cues_rejected,
      "cross_field_paper_pairs_considered":cross_field_paper_pairs,
      "pairs_rejected_without_grounded_problem_concept":pairs_rejected_without_problem_concept,
      "pairs_rejected_without_compatible_transfer_bridge":pairs_rejected_without_compatible_bridge,
      "pairs_with_compatible_transfer_bridge":pairs_with_compatible_bridge,
      "cross_field_pairs_with_phrase_grounded_bridge":bridge_statement_pairs,
      "problem_concept_frequency":dict(problem_counts.most_common(12)),
      "method_concept_frequency":dict(method_counts.most_common(12)),
      "top_openalex_topics":dict(topic_counts.most_common(15)),
      "unmapped_problem_examples":unmapped_problem_examples,
      "unmapped_method_examples":unmapped_method_examples,
      "concept_mapping_scope":"Same-paper abstract or extracted full text; exact cue sentences remain separately displayed.",
      "interpretation":"Counts diagnose retrieval coverage; they are not measures of scientific quality."
    }


def build_problem_solution_report(papers,errors,days,opportunity=None,candidates=None):
    candidates=rank_candidates(candidates if candidates is not None else find_problem_solution_candidates(papers),papers)
    # Survey/review method papers are discovery hubs, not terminal candidates.
    # Expand their named techniques into primary-study leads, then rerun the
    # ordinary phrase-grounded candidate pipeline on the enlarged corpus.
    from engine.sources import fetch_openalex_underlying_methods
    survey_expansion={"surveys_detected":0,"primary_method_records_returned":0,"surveys":[],
      "errors":[],"interpretation":"No survey expansion attempted."}
    by_url={p.get("url"):p for p in papers if p.get("url")}
    survey_candidates=[]
    survey_leads=[]
    for candidate in candidates:
        method_paper=by_url.get(candidate.get("method_url"),{})
        descriptor=" ".join((candidate.get("method_paper") or "",method_paper.get("title") or ""))
        if re.search(r"\b(review|survey|systematic review|meta-analysis|bibliometric)\b",descriptor,re.I):
            survey_candidates.append(method_paper)
            survey_leads.append(dict(candidate))
    if survey_candidates:
        survey_expansion.update(surveys_detected=len(survey_candidates),interpretation=
          "Survey papers triggered bounded named-method searches; retrieved records are leads, not validated methods.")
        expanded=list(papers); seen_urls={p.get("url") for p in papers}
        for survey in survey_candidates[:3]:
            try:
                primary,diag=fetch_openalex_underlying_methods(survey,max_methods=5,per_method=4)
                survey_expansion["surveys"].append(diag)
                for paper in primary:
                    if paper.get("url") and paper["url"] not in seen_urls:
                        expanded.append(paper); seen_urls.add(paper["url"])
                survey_expansion["primary_method_records_returned"]+=len(primary)
                survey_expansion["errors"].extend(diag.get("errors",[]))
            except Exception as exc:
                survey_expansion["errors"].append({"survey":survey.get("title",""),
                  "error":f"{type(exc).__name__}: {str(exc)[:200]}"})
        if len(expanded)>len(papers):
            papers=expanded
            regenerated=rank_candidates(find_problem_solution_candidates(papers),papers)
            regenerated_keys={(x.get("problem_url"),x.get("method_url")) for x in regenerated}
            for lead in survey_leads:
                key=(lead.get("problem_url"),lead.get("method_url"))
                if key not in regenerated_keys:
                    regenerated.append(lead)
            candidates=rank_candidates(regenerated,papers)
        for candidate in candidates:
            if candidate.get("method_url") in {paper.get("url") for paper in survey_candidates}:
                candidate["survey_expansion_status"]="primary_methods_searched"
                candidate["ai_review_eligible"]=False
                candidate["ai_review_eligibility_reason"]=(
                  "Survey/review retained as a lead; named underlying methods searched. "
                  "Do not reject the survey-level connection without primary-method evidence.")
    prior_art_errors=[]
    # Prior-art retrieval remains independently capped at two queries per run;
    # this does not cap adversarial AI reviews, which cover every eligible pair.
    checked=0
    for candidate in candidates:
        if not candidate.get("ai_review_eligible") or checked>=2: continue
        checked+=1
        try:
            prior=fetch_openalex_prior_art(candidate.get("problem_statement","")[:180],
              candidate.get("candidate_method_statement","")[:180],limit=5)
            candidate["prior_art_hit_count"]=prior.get("count",0)
            candidate["prior_art_work_ids"]=prior.get("work_ids",[])
            candidate["prior_art_query_status"]="completed"
        except Exception as exc:
            candidate["prior_art_query_status"]="error"
            candidate["prior_art_query_error"]=f"{type(exc).__name__}: {str(exc)[:200]}"
            prior_art_errors.append(candidate["prior_art_query_error"])
    candidates=rank_candidates(candidates,papers)
    # Review every eligible, diversified pair: analyse() routes the two strongest
    # to Gemini and all remaining selected pairs to Groq (with Groq fallback).
    candidates,ai_status=analyse(candidates,papers,max_pairs=None)
    reviewed=[c for c in candidates if c.get("ai_analysis")]
    rejected=sum(1 for c in reviewed if c.get("ai_analysis",{}).get("verdict")=="reject")
    investigate=sum(1 for c in reviewed if c.get("ai_analysis",{}).get("verdict")=="investigate")
    extracted=[extract_statements(p) for p in papers]
    diagnostics=candidate_generation_diagnostics(papers)
    eligible_ai=sum(1 for c in candidates if c.get("ai_review_eligible"))
    problem_papers=sum(1 for item in extracted if item["problems"])
    method_papers=sum(1 for item in extracted if item["methods"])
    abstract_papers=sum(1 for p in papers if (p.get("abstract") or "").strip())
    mapped_papers=sum(bool(concepts(p.get("abstract") or "")) for p in papers)
    selection_funnel={
      "retrieved_records":len(papers),
      "survey_method_expansion":survey_expansion,
      "records_with_abstract":abstract_papers,
      "records_with_ontology_phrases":mapped_papers,
      "papers_with_unresolved_problem_cues":problem_papers,
      "papers_with_dedicated_limitations_sections":sum(bool(x.get("dedicated_limitations_sections_found")) for x in extracted),
      "problem_statements_from_dedicated_limitations_or_future_work":sum(1 for x in extracted for source in x.get("problem_evidence_sources",{}).values() if source in ("dedicated_limitations","dedicated_future_work")),
      "papers_with_dedicated_future_work_sections":sum(bool(x.get("dedicated_future_work_sections_found")) for x in extracted),
      "papers_with_dedicated_methods_sections":sum(bool(x.get("dedicated_methods_section_found")) for x in extracted),
      "method_statements_from_dedicated_methods_sections":sum(1 for x in extracted for source in x.get("method_evidence_sources",{}).values() if source=="dedicated_methods"),
      "high_specificity_problem_statements":sum(1 for x in extracted for score in x.get("problem_evidence_scores",{}).values() if score>=10),
      "high_evidence_method_statements":sum(1 for x in extracted for score in x.get("method_evidence_scores",{}).values() if score>=8),
      "problem_statements_from_dedicated_discussion_or_conclusion":sum(1 for x in extracted for source in x.get("problem_evidence_sources",{}).values() if source in ("dedicated_discussion","dedicated_conclusion")),
      "papers_with_eligible_method_statements":method_papers,
      "method_index_papers":(opportunity or {}).get("persistent_method_index",{}).get("indexed_method_papers",0),
      "structural_queries_attempted":(opportunity or {}).get("structural_query_retrieval",{}).get("queries_attempted",0),
      "structural_search_records_returned":(opportunity or {}).get("structural_query_retrieval",{}).get("records_returned",0),
      "structural_method_records_accepted":(opportunity or {}).get("structural_query_retrieval",{}).get("method_statement_records_accepted",0),
      "historical_method_index_added":(opportunity or {}).get("persistent_method_index",{}).get("added",0),
      "problem_statements_checked":diagnostics["problem_statements_checked"],
      "problem_statements_grounded_to_concepts":diagnostics["problem_statements_with_grounded_concept"],
      "rejected_method_cue_sentences":diagnostics["method_cues_rejected_without_mapped_method_family"],
      "cross_field_paper_pairs_considered":diagnostics["cross_field_paper_pairs_considered"],
      "pairs_without_grounded_problem_concept":diagnostics["pairs_rejected_without_grounded_problem_concept"],
      "pairs_without_compatible_bridge":diagnostics["pairs_rejected_without_compatible_transfer_bridge"],
      "pairs_with_phrase_grounded_bridge":diagnostics["pairs_with_compatible_transfer_bridge"],
      "unique_candidate_pairs":len(candidates),
      "eligible_for_ai_review":eligible_ai,
      "actually_ai_reviewed":len(reviewed),
      "prior_art_queries_completed":sum(c.get("prior_art_query_status")=="completed" for c in candidates),
      "prior_art_queries_failed":sum(c.get("prior_art_query_status")=="error" for c in candidates),
      "prior_art_query_budget":2,
      "gated_out_pairs":sum(not c.get("ai_review_eligible") for c in candidates),
      "open_access_full_text_selected":(opportunity or {}).get("full_text_papers_selected",0),
      "full_text_verdict_flips":sum(bool(c.get("ai_analysis",{}).get("verdict_flipped_by_full_text")) for c in reviewed),
      "abstract_only_investigate_full_text_reject":sum(c.get("abstract_only_verdict")=="investigate" and c.get("full_text_verdict")=="reject" for c in reviewed),
      "interpretation":"Stage counts are retrieval funnel diagnostics, not scientific quality or discovery rates."
    }
    return {"generated_at":datetime.now(timezone.utc).isoformat(),"window_days":days,"paper_count":len(papers),
      "ontology_version":ONTOLOGY_VERSION,"concept_count":len(CONCEPTS),
      "mapped_paper_count":mapped_papers,
      "full_text_paper_count":sum(p.get("full_text_status")=="extracted" for p in papers),
      "papers_with_problem_statements":sum(bool(x["problems"]) for x in extracted),
      "papers_with_method_statements":sum(bool(x["methods"]) for x in extracted),
      "candidate_count":len(candidates),
      "candidate_count_after_adversarial_review":len(candidates)-rejected,
      "adversarial_review":{"reviewed_candidates":len(reviewed),"rejected_candidates":rejected,
        "investigate_candidates":investigate,"unreviewed_candidates":len(candidates)-len(reviewed)},
      "problem_solution_candidates":candidates,"ai_reasoning":ai_status,
      "prior_art_query_errors":prior_art_errors,
      "opportunity_screening":opportunity or {},
      "selection_funnel":selection_funnel,
      "candidate_generation_diagnostics":diagnostics,
      "citation_graph":build_citation_graph(papers),
      "source_counts":dict(Counter(p.get("source","Unknown") for p in papers)),
      "source_errors":errors,"status":"complete" if papers and not errors else ("partial" if papers else "no_data"),
      "method":"Bounded recent-paper retrieval, phrase-grounded problem/method extraction, cross-field screening, evidence-gated primary-method matching, capped open-access full-text review, then free-model adversarial review of all eligible distinct pairs (two strongest with Gemini; remaining pairs with Groq).",
      "selection_scope":{"is_exhaustive_global_search":False,
        "description":"The workflow queries bounded recent problem-paper windows from three public APIs and pairs them with a bounded persistent 6-36 month method index. It does not crawl or search hundreds of thousands of records per run.",
        "scale_path":"To cover hundreds of thousands of papers, add paginated historical ingestion, persistent metadata indexing, incremental updates and inverted-index candidate retrieval before increasing AI review."},
      "evidence_policy":"Paper snippets are source text; heuristic scores rank retrieval opportunities only; AI analysis is separately labeled as a hypothesis.",
      "limitations":["Scores are deterministic retrieval heuristics, not calibrated probabilities or scientific quality estimates.",
       "Only openly linked PDFs are retrieved; paywalled papers are not bypassed.",
       "PDF extraction can fail for scanned or malformed documents; abstracts remain fallback.",
       "AI reasoning reviews every eligible distinct pair using configured free providers; the two strongest go to Gemini and remaining pairs go to Groq. Eligibility requires problem evidence score >=4, method evidence score >=4, a primary-method source (not a labelled review/survey), and a phrase-grounded bridge plus task alignment or structural method-family link. Provider failures remain visible.",
        "The current scan is a bounded sample (up to the configured per-source cap), not a comprehensive search of the global literature.",
       "Phrase-cue extraction can miss implicit problems or methods; citation and topic metadata are supporting context, not proof.",
       "No candidate is a validated discovery until independently checked and experimentally tested."]}
