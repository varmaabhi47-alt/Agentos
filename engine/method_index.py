"""Persistent, bounded JSONL index of validated established method papers."""
from __future__ import annotations
import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path

def _key(paper):
    return (paper.get("doi") or "").casefold() or paper.get("id") or paper.get("url") or ""

def _payload_hash(paper):
    stable={k:v for k,v in paper.items() if k not in ("method_index_validated_at","payload_sha256","validated_method_statements")}
    raw=json.dumps(stable,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def load_method_index(path):
    """Load valid JSONL records; malformed lines are skipped, never fabricated."""
    target=Path(path)
    if not target.exists(): return []
    rows=[]
    for line in target.read_text(encoding="utf-8").splitlines():
        try:
            item=json.loads(line)
            if isinstance(item,dict) and item.get("index_key"): rows.append(item)
        except (ValueError,TypeError):
            continue
    return rows

def refresh_method_index(existing,candidates,validator,max_records=2000):
    """Upsert only papers with a real method cue and an age between 6 and 36 months."""
    today=date.today()
    lower=today-timedelta(days=1095)
    upper=today-timedelta(days=180)
    store={x.get("index_key"):x for x in existing if x.get("index_key")}
    added=updated=0
    for paper in candidates:
        try: published=date.fromisoformat((paper.get("date") or "")[:10])
        except ValueError: continue
        if not lower<=published<=upper or not paper.get("abstract") or not _key(paper): continue
        evidence=validator(paper)
        if not evidence.get("methods"): continue
        item=dict(paper)
        item["validated_method_statements"]=evidence["methods"][:4]
        item["method_index_validated_at"]=datetime.utcnow().isoformat()+"Z"
        item["index_key"]=_key(paper)
        item["payload_sha256"]=_payload_hash(item)
        previous=store.get(item["index_key"])
        if previous and previous.get("payload_sha256")==item["payload_sha256"]: continue
        if previous: updated+=1
        else: added+=1
        store[item["index_key"]]=item
    rows=sorted(store.values(),key=lambda x:(x.get("date",""),x.get("cited_by_count",0)),reverse=True)
    return rows[:max_records],{"indexed_method_papers":min(len(rows),max_records),"added":added,"updated":updated}

def write_method_index(path,rows):
    """Write deterministic UTF-8 JSONL for persistence through repository commits."""
    target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in rows),encoding="utf-8")

def load_method_index_state(path):
    """Read the persisted historical-source page cursor, defaulting safely to page one."""
    target=Path(path)
    if not target.exists(): return {"page":1}
    try:
        value=json.loads(target.read_text(encoding="utf-8"))
        return {"page":max(1,min(int(value.get("page",1)),100))}
    except (ValueError,TypeError,AttributeError):
        return {"page":1}

def write_method_index_state(path,state):
    """Persist the next page cursor so each successful run explores new historical records."""
    target=Path(path); target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps({"page":max(1,min(int(state.get("page",1)),100))},indent=2),encoding="utf-8")
