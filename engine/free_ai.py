"""Optional OpenRouter free-model reasoning. Never selects a paid model."""
import json, os, time, urllib.request, urllib.error
MODEL="openrouter/free"
URL="https://openrouter.ai/api/v1/chat/completions"

def analyse(candidates, papers, max_pairs=6):
    key=os.environ.get("OPENROUTER_API_KEY","").strip()
    status={"enabled":bool(key),"provider":"OpenRouter free-model router","model":MODEL,
            "status":"not_configured" if not key else "pending"}
    if not key:
        status["reason"]="Optional OPENROUTER_API_KEY secret absent; deterministic analysis continues. No paid fallback."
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
      "Be skeptical; do not assert a solution or invent findings.\n"+json.dumps(pairs,ensure_ascii=False))
    body=json.dumps({"model":MODEL,"messages":[
      {"role":"system","content":"You are a skeptical scientific analyst. Return valid JSON only. All conclusions are hypotheses."},
      {"role":"user","content":prompt}],"temperature":0.1,"max_tokens":1800}).encode()
    req=urllib.request.Request(URL,data=body,method="POST",headers={"Authorization":"Bearer "+key,
      "Content-Type":"application/json","HTTP-Referer":"https://varmaabhi47-alt.github.io/Agentos/",
      "X-Title":"Agentos Scientific Discovery"})
    try:
      for attempt in range(3):
        try:
          with urllib.request.urlopen(req,timeout=60) as res: raw=json.loads(res.read().decode())
          break
        except urllib.error.HTTPError as e:
          if e.code not in (429,500,502,503) or attempt==2: raise
          time.sleep(2**attempt)
      parsed=json.loads(raw["choices"][0]["message"]["content"])
      results={x.get("id"):x for x in parsed.get("analyses",[]) if isinstance(x,dict)}
      for i,c in enumerate(chosen):
        x=results.get(i)
        if x:
          c["ai_analysis"]={"mechanism":str(x.get("mechanism",""))[:1000],
            "compatibility_checks":[str(v)[:250] for v in x.get("compatibility_checks",[])[:5]],
            "risks":[str(v)[:250] for v in x.get("risks",[])[:5]],
            "experiment":str(x.get("experiment",""))[:1000],
            "confidence":x.get("confidence") if x.get("confidence") in ("low","medium") else "low",
            "label":"AI-generated hypothesis; verify against both papers."}
      status.update(status="success",analysed_pairs=len(results))
    except Exception as e:
      status.update(status="error",reason=f"{type(e).__name__}: {str(e)[:350]}",
        note="No paid fallback; deterministic candidates remain.")
    return candidates,status
