"""Zero-cost AI reasoning: Gemini, Groq, then OpenRouter free tiers.

Only candidates marked AI-review-eligible by deterministic task-evidence screening
are sent to a provider; broad curated bridges remain visible but do not consume calls.

No paid model IDs, paid fallbacks, or billing activation are used. API access and
quotas depend on the user's eligibility and the provider's current free-tier limits.
"""
import json,os,time,urllib.request,urllib.error


def _post_json(req, timeout=65):
    """POST JSON and preserve a short, secret-safe provider error message."""
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            raw=response.read()
    except urllib.error.HTTPError as exc:
        body=exc.read(2000).decode("utf-8",errors="replace")
        try:
            detail=json.loads(body).get("error",{}).get("message") or body
        except Exception:
            detail=body
        raise RuntimeError(f"HTTP {exc.code}: {str(detail)[:240]}") from None
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError,json.JSONDecodeError) as exc:
        raise ValueError(f"Provider returned invalid/truncated JSON ({type(exc).__name__}); response_bytes={len(raw)}") from None
GEMINI_MODEL="gemini-3.5-flash-lite"
OPENROUTER_MODEL="openrouter/free"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_FREE_MODELS = ("openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b")

def _gemini(prompt,key):
    url="https://generativelanguage.googleapis.com/v1beta/models/"+GEMINI_MODEL+":generateContent?key="+key
    payload={"systemInstruction":{"parts":[{"text":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses; never invent findings."}]},
      "contents":[{"role":"user","parts":[{"text":prompt}]}],
      "generationConfig":{"temperature":0.1,"maxOutputTokens":1800,"responseMimeType":"application/json"}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),method="POST",headers={"Content-Type":"application/json"})
    result=_post_json(req)
    return "".join(p.get("text","") for p in result["candidates"][0]["content"]["parts"])

def _groq(prompt,key):
    requested=os.environ.get("GROQ_MODEL",GROQ_FREE_MODELS[0]).strip()
    model=requested if requested in GROQ_FREE_MODELS else GROQ_FREE_MODELS[0]
    payload={"model":model,"messages":[
      {"role":"system","content":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses; never invent findings."},
      {"role":"user","content":prompt}],"temperature":0.1,"max_completion_tokens":1800}
    req=urllib.request.Request(GROQ_URL,data=json.dumps(payload).encode(),method="POST",
      headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    result=_post_json(req)
    content=result.get("choices",[{}])[0].get("message",{}).get("content")
    if not isinstance(content,str) or not content.strip(): raise ValueError("Groq returned no text content")
    return content,model

def _openrouter(prompt,key):
    url="https://openrouter.ai/api/v1/chat/completions"
    payload={"model":OPENROUTER_MODEL,"messages":[
      {"role":"system","content":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses."},
      {"role":"user","content":prompt}],"temperature":0.1,"max_tokens":1400}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),method="POST",headers={
      "Authorization":"Bearer "+key,"Content-Type":"application/json",
      "HTTP-Referer":"https://varmaabhi47-alt.github.io/Agentos/","X-Title":"Agentos Scientific Discovery"})
    result=_post_json(req)
    content=result.get("choices",[{}])[0].get("message",{}).get("content")
    if not isinstance(content,str) or not content.strip(): raise ValueError("OpenRouter returned no text content")
    return content

def analyse(candidates,papers,max_pairs=2):
    credentials=[
      ("Gemini free tier",os.environ.get("GEMINI_API_KEY","").strip()),
      ("Groq free plan",os.environ.get("GROQ_API_KEY","").strip()),
      ("OpenRouter free router",os.environ.get("OPENROUTER_API_KEY","").strip())]
    available=[(name,key) for name,key in credentials if key]
    status={"enabled":bool(available),"provider":"None","model":"none",
      "status":"pending" if available else "not_configured",
      "fallback_order":["Gemini free tier","Groq free plan","OpenRouter free router"],
      "paid_fallback":False}
    if not available:
      status["reason"]="Add GEMINI_API_KEY, GROQ_API_KEY, or OPENROUTER_API_KEY as GitHub Actions secrets. No paid fallback."
      return candidates,status
    # Spend the small AI budget on distinct methods. Multiple methods can
    # legitimately target the same problem; excluding repeated problem papers
    # would waste the budget when one strong problem has several candidate methods.
    diversified=[]; seen_method_papers=set()
    skipped_methods=0
    skipped_low_evidence=0
    for candidate in candidates:
      if not candidate.get("ai_review_eligible",False):
        skipped_low_evidence+=1
        continue
      method_key=candidate.get("method_url") or candidate.get("method_paper")
      if method_key in seen_method_papers:
        skipped_methods+=1
        continue
      seen_method_papers.add(method_key)
      diversified.append(candidate)
    chosen=diversified[:max_pairs]
    status["candidate_pairs_available"]=len(candidates)
    status["ai_review_eligible_pairs"]=len(diversified)
    status["skipped_insufficient_task_specific_evidence"]=skipped_low_evidence
    status["skipped_reused_method_paper_pairs"]=skipped_methods
    status["skipped_reused_problem_paper_pairs"]=0
    status["skipped_by_ai_budget"]=max(0,len(diversified)-len(chosen))
    if not chosen: status["status"]="no_candidates"; return candidates,status
    by_url={p.get("url"):p for p in papers}; pairs=[]
    for i,c in enumerate(chosen):
      a=by_url.get(c.get("problem_url"),{}); b=by_url.get(c.get("method_url"),{})
      pairs.append({"id":i,"problem_paper":c.get("problem_paper"),"problem_field":c.get("problem_field"),
        "problem_sentence":c.get("problem_statement"),"problem_abstract":(a.get("abstract") or "")[:1800],
        "problem_full_text_sections":(a.get("full_text") or "")[:3500],
        "problem_sentence":c.get("problem_statement"),
        "method_paper":c.get("method_paper"),"method_field":c.get("method_field"),
        "method_sentence":c.get("candidate_method_statement"),"method_abstract":(b.get("abstract") or "")[:1800],
        "method_full_text_sections":(b.get("full_text") or "")[:3500],
        "mapped_bridges":c.get("transfer_paths",[]),"shared_task_terms":c.get("shared_problem_method_task_terms",[]),
        "title_task_terms":c.get("shared_title_task_terms",[]),"transfer_plausibility_score":c.get("transfer_plausibility_score"),
        "cross_field_distance_score":c.get("cross_field_distance_score"),"evidence_tier":c.get("transfer_evidence_tier")})
    prompt=("Act as an adversarial scientific reviewer. Assess whether each method could plausibly address "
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
      "Keep fields concise.\n"
      +json.dumps(pairs,ensure_ascii=False))
    failures=[]
    for provider,key in available:
      try:
        if provider=="Gemini free tier":
          raw=_gemini(prompt,key); model=GEMINI_MODEL
        elif provider=="Groq free plan":
          raw,model=_groq(prompt,key)
        else:
          raw=_openrouter(prompt,key); model=OPENROUTER_MODEL
        parsed=json.loads(raw.strip())
        results={x.get("id"):x for x in parsed.get("analyses",[]) if isinstance(x,dict)}
        for i,c in enumerate(chosen):
          x=results.get(i)
          if x:
            abstract_verdict=x.get("abstract_only_verdict")
            if abstract_verdict not in ("reject","investigate"):
              abstract_verdict=x.get("verdict") if x.get("verdict") in ("reject","investigate") else "unreviewed"
            full_verdict=x.get("full_text_verdict")
            has_full_text=bool(a.get("full_text") or b.get("full_text"))
            if not has_full_text:
              full_verdict=None
            elif full_verdict not in ("reject","investigate"):
              full_verdict="unreviewed"
            verdict=full_verdict if full_verdict in ("reject","investigate") else abstract_verdict
            c["abstract_only_verdict"]=abstract_verdict
            c["full_text_verdict"]=full_verdict
            c["ai_analysis"]={"verdict":verdict,"abstract_only_verdict":abstract_verdict,
              "full_text_verdict":full_verdict,"verdict_flipped_by_full_text":bool(full_verdict and full_verdict!=abstract_verdict),
              "verdict_reason":str(x.get("verdict_reason",""))[:700],
              "mechanism":str(x.get("mechanism",""))[:1000],
              "compatibility_checks":[str(v)[:250] for v in x.get("compatibility_checks",[])[:5]],
              "strongest_counterargument":str(x.get("strongest_counterargument",""))[:700],
              "hidden_assumptions":[str(v)[:250] for v in x.get("hidden_assumptions",[])[:5]],
              "risks":[str(v)[:250] for v in x.get("risks",[])[:5]],
              "experiment":str(x.get("experiment",""))[:1000],
              "kill_condition":str(x.get("kill_condition",""))[:700],
              "confidence":x.get("confidence") if x.get("confidence") in ("low","medium") else "low",
              "label":"AI-generated hypothesis and adversarial review; independently verify against both papers."}
        status.update(status="success",provider=provider,model=model,analysed_pairs=len(results))
        if failures: status["fallback_events"]=failures
        return candidates,status
      except Exception as exc:
        failures.append({"provider":provider,"error":f"{type(exc).__name__}: {str(exc)[:250]}"})
    status.update(status="error",provider="None",
      reason="All configured free providers failed; no paid fallback was attempted.",provider_errors=failures)
    return candidates,status
