"""Public research-source adapters; standard library only."""
from __future__ import annotations
import json, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date, timedelta
from typing import Any

OPENALEX = "https://api.openalex.org/works"
ARXIV = "https://export.arxiv.org/api/query"
USER_AGENT = "ScientificDiscoveryEngine/0.1 (research metadata client)"

def _get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json, application/atom+xml"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()

def _abstract(index):
    if not index: return ""
    words = {}
    for word, positions in index.items():
        for pos in positions: words[int(pos)] = word
    return " ".join(words[i] for i in sorted(words))

def fetch_openalex(days=7, limit=100):
    since = (date.today() - timedelta(days=days)).isoformat()
    params = {"filter": f"from_publication_date:{since},type:article|preprint", "sort": "publication_date:desc",
              "per-page": str(min(max(limit, 1), 100)),
              "select": "id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access"}
    payload = json.loads(_get(OPENALEX + "?" + urllib.parse.urlencode(params)).decode())
    output = []
    for item in payload.get("results", []):
        authors = [((a.get("author") or {}).get("display_name")) for a in item.get("authorships", [])]
        topic = item.get("primary_topic") or {}
        output.append({"id": item.get("id", ""), "source": "OpenAlex", "title": (item.get("title") or "").strip(),
          "date": item.get("publication_date") or "", "url": (item.get("ids") or {}).get("doi") or item.get("id", ""),
          "doi": item.get("doi") or "", "authors": [a for a in authors[:8] if a],
          "field": (topic.get("field") or {}).get("display_name", "Unclassified"),
          "topics": [t.get("display_name") for t in (item.get("topics") or [])[:8] if t.get("display_name")],
          "abstract": _abstract(item.get("abstract_inverted_index")),
          "open_access": (item.get("open_access") or {}).get("is_oa")})
    return output

def fetch_arxiv(days=7, limit=100):
    params = {"search_query": "all:*", "start": "0", "max_results": str(min(max(limit, 1), 100)), "sortBy": "submittedDate", "sortOrder": "descending"}
    root = ET.fromstring(_get(ARXIV + "?" + urllib.parse.urlencode(params)).decode())
    ns = {"a": "http://www.w3.org/2005/Atom"}
    cutoff = date.today() - timedelta(days=days)
    output = []
    for entry in root.findall("a:entry", ns):
        published = (entry.findtext("a:published", default="", namespaces=ns) or "")[:10]
        try:
            if date.fromisoformat(published) < cutoff: continue
        except ValueError: continue
        authors = [a.findtext("a:name", default="", namespaces=ns) for a in entry.findall("a:author", ns)]
        cats = [c.attrib.get("term", "") for c in entry.findall("a:category", ns)]
        output.append({"id": entry.findtext("a:id", default="", namespaces=ns), "source": "arXiv",
          "title": " ".join((entry.findtext("a:title", default="", namespaces=ns) or "").split()),
          "date": published, "url": entry.findtext("a:id", default="", namespaces=ns), "doi": "",
          "authors": [a for a in authors[:8] if a], "field": cats[0] if cats else "Unclassified",
          "topics": cats[:8], "abstract": " ".join((entry.findtext("a:summary", default="", namespaces=ns) or "").split()),
          "open_access": True})
    return output

def fetch_all(days=7, limit=100):
    papers, errors = [], []
    for name, fn in (("OpenAlex", fetch_openalex), ("arXiv", fetch_arxiv)):
        try: papers.extend(fn(days=days, limit=limit))
        except Exception as exc: errors.append({"source": name, "error": f"{type(exc).__name__}: {exc}"})
        time.sleep(1)
    unique = {}
    for p in papers:
        key = p.get("doi") or p.get("id") or p.get("url")
        if key and key not in unique and p.get("title"): unique[key] = p
    return list(unique.values()), errors
