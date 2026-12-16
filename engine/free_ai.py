"""Evidence-gated, zero-cost adversarial review using Gemini and Groq free tiers.

Gemini receives the strongest eligible pair; Groq receives remaining pairs. Only
candidates marked AI-review-eligible by deterministic screening are sent to a model.
No paid model IDs, paid fallbacks, or billing activation are used.
"""
import json,os,time,urllib.request,urllib.error


RETRYABLE_HTTP_STATUS = {408, 429, 500, 502, 503, 504}

def _post_json(req, timeout=65, max_attempts=3):
    """POST JSON with bounded retries for transient failures; never retry access denials."""
    for attempt in range(max(1, max_attempts)):
        try:
            with urllib.request.urlopen(req,timeout=timeout) as response:
                raw=response.read()
            break
        except urllib.error.HTTPError as exc:
            body=exc.read(2000).decode("utf-8",errors="replace")
            try:
                detail=json.loads(body).get("error",{}).get("message") or body
            except Exception:
                detail=body
            if exc.code in RETRYABLE_HTTP_STATUS and attempt + 1 < max_attempts:
                time.sleep(2 ** attempt)
                continue
            if exc.code == 403 and "1010" in body:
                detail="Cloudflare error 1010 (request blocked by provider edge security); retrying will not resolve this denial"
            raise RuntimeError(f"HTTP {exc.code}: {str(detail)[:240]}") from None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt + 1 < max_attempts:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"Network failure after {max_attempts} attempts: {type(exc).__name__}") from None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError,json.JSONDecodeError) as exc:
        raise ValueError(f"Provider returned invalid/truncated JSON ({type(exc).__name__}); response_bytes={len(raw)}") from None
GEMINI_MODEL="gemini-3.5-flash-lite"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_FREE_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")
GROQ_ACTIVE_MODEL = None

def _gemini(prompt,key):
    url="https://generativelanguage.googleapis.com/v1beta/models/"+GEMINI_MODEL+":generateContent?key="+key
    item={"type":"OBJECT","properties":{
      "id":{"type":"INTEGER"},
      "abstract_only_verdict":{"type":"STRING","enum":["reject","investigate"]},
      "full_text_verdict":{"type":"STRING","enum":["reject","investigate","none"]},
      "verdict_reason":{"type":"STRING"},"mechanism":{"type":"STRING"},
      "compatibility_checks":{"type":"ARRAY","items":{"type":"STRING"}},
      "strongest_counterargument":{"type":"STRING"},
      "hidden_assumptions":{"type":"ARRAY","items":{"type":"STRING"}},
      "risks":{"type":"ARRAY","items":{"type":"STRING"}},
      "experiment":{"type":"STRING"},"kill_condition":{"type":"STRING"},
      "confidence":{"type":"STRING","enum":["low","medium"]}},
      "required":["id","abstract_only_verdict","full_text_verdict","verdict_reason","mechanism",
        "compatibility_checks","strongest_counterargument","hidden_assumptions","risks",
        "experiment","kill_condition","confidence"]}
    payload={"systemInstruction":{"parts":[{"text":"You are a skeptical scientific analyst. Return exactly one JSON object matching the response schema. No markdown or commentary. Never invent findings."}]},
      "contents":[{"role":"user","parts":[{"text":prompt}]}],
      "generationConfig":{"temperature":0.1,"maxOutputTokens":1800,"responseMimeType":"application/json",
        "responseSchema":{"type":"OBJECT","properties":{"analyses":{"type":"ARRAY","items":item}},"required":["analyses"]}}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),method="POST",headers={"Content-Type":"application/json","Accept":"application/json","User-Agent":"AgentOS/1.0 (+https://github.com/varmaabhi47-alt/Agentos)"})
    result=_post_json(req)
    candidates=result.get("candidates") or []
    if not candidates:
        feedback=result.get("promptFeedback") or {}
        raise ValueError("Gemini returned no candidate content: "+str(feedback.get("blockReason") or "empty response"))
    parts=(candidates[0].get("content") or {}).get("parts") or []
    content="".join(p.get("text","") for p in parts if isinstance(p,dict))
    if not content.strip():
        raise ValueError("Gemini returned no text content (finishReason="+str(candidates[0].get("finishReason","unknown"))+")")
    return content

def _groq(prompt,key):
    """Try the configured free Groq model, then rotate through free models on quota/service/model errors."""
    global GROQ_ACTIVE_MODEL
    requested=(GROQ_ACTIVE_MODEL or os.environ.get("GROQ_MODEL",GROQ_FREE_MODELS[0])).strip()
    configured=[m.strip() for m in os.environ.get("GROQ_MODELS","").split(",") if m.strip()]
    order=[]
    for model in [requested]+configured+list(GROQ_FREE_MODELS):
        if model in GROQ_FREE_MODELS and model not in order:
            order.append(model)
    errors=[]
    for model in order:
        payload={"model":model,"messages":[
          {"role":"system","content":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses; never invent findings."},
          {"role":"user","content":prompt}],"temperature":0.1,"max_completion_tokens":1800}
        req=urllib.request.Request(GROQ_URL,data=json.dumps(payload).encode(),method="POST",
          headers={"Authorization":"Bearer "+key,"Content-Type":"application/json","Accept":"application/json","User-Agent":"AgentOS/1.0 (+https://github.com/varmaabhi47-alt/Agentos)"})
        try:
            result=_post_json(req)
            content=result.get("choices",[{}])[0].get("message",{}).get("content")
            if not isinstance(content,str) or not content.strip(): raise ValueError("Groq returned no text content")
            GROQ_ACTIVE_MODEL=model
            return content,model
        except Exception as exc:
            message=str(exc)
            errors.append(f"{model}: {type(exc).__name__}: {message[:180]}")
            if not any(code in message for code in ("HTTP 429","HTTP 500","HTTP 502","HTTP 503","HTTP 504","HTTP 404")):
                raise
    raise RuntimeError("All configured free Groq models failed: "+" | ".join(errors))

def _parse_review(raw):
    """Parse provider JSON and normalize common schema variants."""
    value=(raw or "").strip()
    if value.startswith("```"):
        value=value.split("\n",1)[-1]
        if value.rstrip().endswith("```"):
            value=value.rstrip()[:-3].strip()
    try:
        parsed=json.loads(value)
    except json.JSONDecodeError:
        decoder=json.JSONDecoder()
        start=value.find("{")
        if start<0: raise ValueError("Provider response contained no JSON object")
        parsed,_=decoder.raw_decode(value[start:])
    if isinstance(parsed,list):
        analyses=parsed
    elif isinstance(parsed,dict):
        analyses=parsed.get("analyses") or parsed.get("reviews") or parsed.get("results")
        if analyses is None and ("id" in parsed or "verdict" in parsed): analyses=[parsed]
    else:
        analyses=None
    if not isinstance(analyses,list):
        raise ValueError("Provider response did not match review schema: expected analyses array")
    normalized={}
    for item in analyses:
        if not isinstance(item,dict) or not isinstance(item.get("id"),int): continue
        review=dict(item)
        if review.get("abstract_only_verdict") not in ("reject","investigate"):
            review["abstract_only_verdict"]=review.get("verdict")
        if not review.get("verdict_reason"): review["verdict_reason"]=review.get("reason","")
        if review.get("full_text_verdict") in ("none","null",""): review["full_text_verdict"]=None
        for field in ("compatibility_checks","hidden_assumptions","risks"):
            if not isinstance(review.get(field),list): review[field]=[]
        normalized[review["id"]]=review
    if not normalized: raise ValueError("Provider returned no usable pair reviews with integer IDs")
    return normalized

def _review_prompt(pairs):
    return ("Act as an adversarial scientific reviewer. Assess whether each method could plausibly address "
      "the other paper's problem and actively look for failure conditions. Return concise JSON only. "
      "For every pair, first provide abstract_only_verdict using only the abstract fields and source sentences. "
      "Then, if either targeted full-text field is non-empty, independently provide full_text_verdict using "
      "Methods, Limitations and Discussion evidence; otherwise set full_text_verdict to null. Explain any flip. "
      "Schema: {\"analyses\":[{\"id\":0,\"abstract_only_verdict\":\"reject|investigate\","
      "\"full_text_verdict\":\"reject|investigate|null\",\"verdict_reason\":\"...\","
      "\"mechanism\":\"...\",\"compatibility_checks\":[\"...\"],"
      "\"strongest_counterargument\":\"...\",\"hidden_assumptions\":[\"...\"],"
      "\"risks\":[\"...\"],\"experiment\":\"...\","
      "\"kill_condition\":\"...\",\"confidence\":\"low|medium\"}]}. "
      "Treat bridge labels and heuristic scores as retrieval clues, not proof. Check input/output fit, "
      "assumptions, mechanism, scale, data requirements and target outcome. Reject generic matches based on "
      "broad ML vocabulary unless a specific task/mechanism transfer is supported by paper text. "
      "Do not claim novelty or invent citations, results, datasets or facts. Label unsupported points unknown. "
      "Keep fields concise.\n"+json.dumps(pairs,ensure_ascii=False))

def _apply_review(candidate, review, papers_by_url):
    """Attach one provider's review while preserving abstract/full-text provenance."""
    if not isinstance(review,dict):
        return False
    abstract_verdict=review.get("abstract_only_verdict")
    if abstract_verdict not in ("reject","investigate"):
        abstract_verdict=review.get("verdict") if review.get("verdict") in ("reject","investigate") else "unreviewed"
    a=papers_by_url.get(candidate.get("problem_url"),{})
    b=papers_by_url.get(candidate.get("method_url"),{})
    has_full_text=bool(a.get("full_text") or b.get("full_text"))
    full_verdict=review.get("full_text_verdict")
    if not has_full_text:
        full_verdict=None
    elif full_verdict not in ("reject","investigate"):
        full_verdict="unreviewed"
    verdict=full_verdict if full_verdict in ("reject","investigate") else abstract_verdict
    candidate["abstract_only_verdict"]=abstract_verdict
    candidate["full_text_verdict"]=full_verdict
    candidate["ai_analysis"]={"verdict":verdict,"abstract_only_verdict":abstract_verdict,
      "full_text_verdict":full_verdict,"verdict_flipped_by_full_text":bool(full_verdict and full_verdict!=abstract_verdict),
      "verdict_reason":str(review.get("verdict_reason",""))[:700],
      "mechanism":str(review.get("mechanism",""))[:1000],
      "compatibility_checks":[str(v)[:250] for v in review.get("compatibility_checks",[])[:5]],
      "strongest_counterargument":str(review.get("strongest_counterargument",""))[:700],
      "hidden_assumptions":[str(v)[:250] for v in review.get("hidden_assumptions",[])[:5]],
      "risks":[str(v)[:250] for v in review.get("risks",[])[:5]],
      "experiment":str(review.get("experiment",""))[:1000],
      "kill_condition":str(review.get("kill_condition",""))[:700],
      "confidence":review.get("confidence") if review.get("confidence") in ("low","medium") else "low",
      "label":"AI-generated hypothesis and adversarial review; independently verify against both papers."}
    return True

def analyse(candidates,papers,max_pairs=None):
    gemini_key=os.environ.get("GEMINI_API_KEY","").strip()
    groq_key=os.environ.get("GROQ_API_KEY","").strip()
    status={"enabled":bool(gemini_key or groq_key),"provider":"None","model":"none",
      "status":"pending" if (gemini_key or groq_key) else "not_configured",
      "routing_policy":"Gemini reviews up to the two strongest eligible pairs; Groq reviews every remaining selected pair. Failed Gemini pairs fall back to Groq. Groq rotates across configured free models on quota/service/model errors. Free-tier keys only.",
      "providers_configured":[name for name,key in (("Gemini",gemini_key),("Groq",groq_key)) if key],
      "providers_used":[],"provider_by_pair":{},"provider_errors":[],"paid_fallback":False,
      "gemini_attempted":False,"gemini_reviewed":False,"gemini_failed":False,"gemini_fallback_used":False}
    if not (gemini_key or groq_key):
      status["reason"]="Add GEMINI_API_KEY and/or GROQ_API_KEY as GitHub Actions secrets. Only these free-tier providers are used; no paid fallback."
      return candidates,status

    # Spend the small review budget on distinct, evidence-eligible method papers.
    diversified=[]; seen_method_papers=set(); seen_problem_papers=set(); skipped_methods=0; skipped_problems=0; skipped_low_evidence=0
    eligible=[c for c in candidates if c.get("ai_review_eligible",False)]
    eligible.sort(key=lambda c:(c.get("transfer_plausibility_score",c.get("opportunity_score",0)),
      c.get("cross_field_distance_score",0),len(c.get("shared_problem_method_task_terms",[]))),reverse=True)
    for candidate in eligible:
      method_key=candidate.get("method_url") or candidate.get("method_paper")
      problem_key=candidate.get("problem_url") or candidate.get("problem_paper")
      if method_key in seen_method_papers:
        skipped_methods+=1
        continue
      if problem_key in seen_problem_papers:
        skipped_problems+=1
        continue
      seen_method_papers.add(method_key); seen_problem_papers.add(problem_key)
      diversified.append(candidate)
    skipped_low_evidence=sum(not c.get("ai_review_eligible",False) for c in candidates)
    chosen=diversified if max_pairs is None else diversified[:max(0,max_pairs)]
    status.update(candidate_pairs_available=len(candidates),ai_review_eligible_pairs=len(diversified),
      skipped_insufficient_task_specific_evidence=skipped_low_evidence,
      skipped_reused_method_paper_pairs=skipped_methods,skipped_reused_problem_paper_pairs=skipped_problems,
      skipped_by_ai_budget=max(0,len(diversified)-len(chosen)),gemini_strongest_pair_budget=min(2,len(chosen)),groq_remaining_pair_budget=max(0,len(chosen)-2))
    if not chosen:
      status["status"]="no_candidates"
      return candidates,status

    by_url={p.get("url"):p for p in papers}; pairs=[]
    for i,c in enumerate(chosen):
      a=by_url.get(c.get("problem_url"),{}); b=by_url.get(c.get("method_url"),{})
      pairs.append({"id":i,"problem_paper":c.get("problem_paper"),"problem_field":c.get("problem_field"),
        "problem_sentence":c.get("problem_statement"),"problem_abstract":(a.get("abstract") or "")[:1800],
        "problem_full_text_sections":(a.get("full_text") or "")[:3500],
        "method_paper":c.get("method_paper"),"method_field":c.get("method_field"),
        "method_sentence":c.get("candidate_method_statement"),"method_abstract":(b.get("abstract") or "")[:1800],
        "method_full_text_sections":(b.get("full_text") or "")[:3500],
        "mapped_bridges":c.get("transfer_paths",[]),"shared_task_terms":c.get("shared_problem_method_task_terms",[]),
        "title_task_terms":c.get("shared_title_task_terms",[]),"transfer_plausibility_score":c.get("transfer_plausibility_score"),
        "cross_field_distance_score":c.get("cross_field_distance_score"),"evidence_tier":c.get("transfer_evidence_tier")})
    prompt=_review_prompt(pairs)
    reviewed=0; providers_used=[]; failures=[]

    def call_provider(provider, indexes):
      nonlocal reviewed
      if not indexes:
        return
      subset=[dict(pairs[i],id=0) for i in indexes]
      try:
        if provider=="Gemini":
          status["gemini_attempted"]=True
          raw=_gemini(_review_prompt(subset),gemini_key); model=GEMINI_MODEL
        else:
          raw,model=_groq(_review_prompt(subset),groq_key)
        results=_parse_review(raw)
        if 0 not in results:
          raise ValueError("Provider omitted the requested pair review")
        target=chosen[indexes[0]]
        if _apply_review(target,results[0],by_url):
          target["ai_analysis"]["provider"]=provider
          target["ai_analysis"]["model"]=model
          status["provider_by_pair"][str(indexes[0])]={"provider":provider,"model":model}
          reviewed+=1
          if provider=="Gemini": status["gemini_reviewed"]=True
          if provider not in providers_used: providers_used.append(provider)
      except Exception as exc:
        if provider=="Gemini": status["gemini_failed"]=True
        failures.append({"provider":provider,"pair_index":indexes[0],
          "error":f"{type(exc).__name__}: {str(exc)[:250]}"})

    # Reserve Gemini for at most the two strongest candidates; send the rest to Groq.
    # If either Gemini review fails, retry that exact pair with Groq.
    gemini_indexes=list(range(min(2,len(chosen)))) if gemini_key else []
    for idx in gemini_indexes:
      call_provider("Gemini",[idx])
    groq_indexes=[idx for idx in range(len(chosen)) if str(idx) not in status["provider_by_pair"]]
    if groq_key:
      if any(idx in gemini_indexes for idx in groq_indexes):
        status["gemini_fallback_used"]=True
      for idx in groq_indexes:
        call_provider("Groq",[idx])
    status.update(status="success" if reviewed else ("error" if failures else "no_candidates"),
      provider="+".join(providers_used) if providers_used else "None",
      model="mixed" if len(providers_used)>1 else (GEMINI_MODEL if providers_used==["Gemini"] else (GROQ_FREE_MODELS[0] if providers_used==["Groq"] else "none")),
      analysed_pairs=reviewed,providers_used=providers_used,provider_errors=failures)
    if failures and reviewed:
      status["partial_provider_failures"]=True
    if not reviewed and failures:
      status["reason"]="All configured free-provider review attempts failed; no paid fallback was attempted."
    return candidates,status
