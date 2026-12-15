"""Zero-cost AI reasoning: Gemini free tier first, OpenRouter free router second.

No paid model IDs, paid fallbacks, or billing activation are used. API access and
quotas depend on the user's eligibility and the provider's current free-tier limits.
"""
import json,os,time,urllib.request,urllib.error
GEMINI_MODEL="gemini-3.5-flash-lite"
OPENROUTER_MODEL="openrouter/free"

def _gemini(prompt,key):
    url="https://generativelanguage.googleapis.com/v1beta/models/"+GEMINI_MODEL+":generateContent?key="+key
    payload={"systemInstruction":{"parts":[{"text":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses; never invent findings."}]},
      "contents":[{"role":"user","parts":[{"text":prompt}]}],
      "generationConfig":{"temperature":0.1,"maxOutputTokens":1800,"responseMimeType":"application/json"}}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),method="POST",headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=65) as response: result=json.loads(response.read().decode())
    return "".join(p.get("text","") for p in result["candidates"][0]["content"]["parts"])

def _openrouter(prompt,key):
    url="https://openrouter.ai/api/v1/chat/completions"
    payload={"model":OPENROUTER_MODEL,"messages":[
      {"role":"system","content":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses."},
      {"role":"user","content":prompt}],"temperature":0.1,"max_tokens":1800}
    req=urllib.request.Request(url,data=json.dumps(payload).encode(),method="POST",headers={
      "Authorization":"Bearer "+key,"Content-Type":"application/json",
      "HTTP-Referer":"https://varmaabhi47-alt.github.io/Agentos/","X-Title":"Agentos Scientific Discovery"})
    with urllib.request.urlopen(req,timeout=65) as response: result=json.loads(response.read().decode())
    return result["choices"][0]["message"]["content"]

def analyse(candidates,papers,max_pairs=6):
    gemini_key=os.environ.get("GEMINI_API_KEY","").strip()
    openrouter_key=os.environ.get("OPENROUTER_API_KEY","").strip()
    provider="Gemini free tier" if gemini_key else ("OpenRouter free router" if openrouter_key else "None")
    model=GEMINI_MODEL if gemini_key else (OPENROUTER_MODEL if openrouter_key else "none")
    status={"enabled":bool(gemini_key or openrouter_key),"provider":provider,"model":model,
      "status":"not_configured" if not (gemini_key or openrouter_key) else "pending"}
    if not (gemini_key or openrouter_key):
      status["reason"]="Add GEMINI_API_KEY (preferred) or OPENROUTER_API_KEY as a GitHub Actions secret. No paid fallback."
      return candidates,status
    by_url={p.get("url"):p for p in papers}; chosen=candidates[:max_pairs]
    if not chosen: status["status"]="no_candidates"; return candidates,status
    pairs=[]
    for i,c in enumerate(chosen):
      a=by_url.get(c.get("problem_url"),{}); b=by_url.get(c.get("method_url"),{})
      pairs.append({"id":i,"problem_paper":c.get("problem_paper"),"problem_field":c.get("problem_field"),
       "problem_sentence":c.get("problem_statement"),"problem_text":(a.get("full_text") or a.get("abstract") or "")[:4000],
       "method_paper":c.get("method_paper"),"method_field":c.get("method_field"),
       "method_sentence":c.get("candidate_method_statement"),"method_text":(b.get("full_text") or b.get("abstract") or "")[:4000]})
    prompt=("Assess whether each method could plausibly address the other paper's problem. Return JSON "
      "{\"analyses\":[{\"id\":0,\"mechanism\":\"...\",\"compatibility_checks\":[\"...\"],"
      "\"risks\":[\"...\"],\"experiment\":\"...\",\"confidence\":\"low|medium\"}]}. "
      "Be skeptical; do not assert a solution or invent results.\n"+json.dumps(pairs,ensure_ascii=False))
    try:
      raw=_gemini(prompt,gemini_key) if gemini_key else _openrouter(prompt,openrouter_key)
      if raw.strip().startswith("```"): raw=raw.strip().strip("`").replace("json","",1).strip()
      parsed=json.loads(raw)
      results={x.get("id"):x for x in parsed.get("analyses",[]) if isinstance(x,dict)}
      for i,c in enumerate(chosen):
        x=results.get(i)
        if x:
          c["ai_analysis"]={"mechanism":str(x.get("mechanism",""))[:1000],
           "compatibility_checks":[str(v)[:250] for v in x.get("compatibility_checks",[])[:5]],
           "risks":[str(v)[:250] for v in x.get("risks",[])[:5]],
           "experiment":str(x.get("experiment",""))[:1000],
           "confidence":x.get("confidence") if x.get("confidence") in ("low","medium") else "low",
           "label":"AI-generated hypothesis; independently verify against both papers."}
      status.update(status="success",analysed_pairs=len(results))
    except Exception as exc:
      status.update(status="error",reason=f"{type(exc).__name__}: {str(exc)[:350]}",
       note="No paid fallback was attempted; source-backed candidates remain.")
    return candidates,status
