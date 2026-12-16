"""Free public research-source adapters with bounded open-access PDF extraction."""
from __future__ import annotations
import json, re, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime

OPENALEX="https://api.openalex.org/works"
ARXIV="https://export.arxiv.org/api/query"
USER_AGENT="ScientificDiscoveryEngine/0.3 (open research metadata client)"

def _get(url, timeout=30, max_bytes=8_000_000):
    """Fetch a public source with conservative retries for transient failures.

    arXiv can intermittently return 5xx even for valid requests. Retry those
    responses more patiently, honour Retry-After (seconds or HTTP-date), and
    never retry permanent 4xx responses.
    """
    req=urllib.request.Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/json, application/atom+xml"})
    transient=(429,500,502,503,504)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req,timeout=timeout) as response:
                data=response.read(max_bytes+1)
            if len(data)>max_bytes: raise ValueError("Response exceeded size limit")
            return data
        except urllib.error.HTTPError as exc:
            if exc.code not in transient or attempt==3: raise
            retry_after=exc.headers.get("Retry-After") if exc.headers else None
            delay=None
            if retry_after:
                try:
                    delay=float(retry_after)
                except (TypeError,ValueError):
                    try:
                        parsed_retry=parsedate_to_datetime(retry_after)
                        delay=max(0,(parsed_retry-datetime.now(parsed_retry.tzinfo)).total_seconds())
                    except (TypeError,ValueError,OverflowError):
                        delay=None
            if delay is None:
                delay=3*(2**attempt)
            time.sleep(min(max(delay,3),120))
        except (TimeoutError, urllib.error.URLError):
            if attempt==3: raise
            time.sleep(min(3*(2**attempt),30))
    raise RuntimeError("Source retry loop ended unexpectedly")

def _abstract(index):
    if not index: return ""
    words={}
    for word,positions in index.items():
        for pos in positions: words[int(pos)]=word
    return " ".join(words[i] for i in sorted(words))

def _pdf_url(item):
    """Return a PDF URL only when the source explicitly marks the location open access."""
    open_access=(item.get("open_access") or {}).get("is_oa") is True
    locations=[]
    best=item.get("best_oa_location") or {}
    if best and open_access:
        locations.append(best)
    locations.extend(loc for loc in (item.get("locations") or [])
      if isinstance(loc,dict) and loc.get("is_oa") is True)
    for loc in locations:
        url=(loc.get("pdf_url") or "").strip()
        if url.startswith("https://"):
            return url
    return ""

def _topic_record(topic):
    if not isinstance(topic,dict): return {}
    def name(key):
        value=topic.get(key) or {}
        return value.get("display_name","") if isinstance(value,dict) else ""
    return {"id":topic.get("id",""),"name":topic.get("display_name",""),
      "score":topic.get("score"),"subfield_id":(topic.get("subfield") or {}).get("id",""),
      "subfield":name("subfield"),"field_id":(topic.get("field") or {}).get("id",""),
      "field":name("field"),"domain_id":(topic.get("domain") or {}).get("id",""),
      "domain":name("domain")}

def fetch_openalex(days=7,limit=100):
    since=(date.today()-timedelta(days=days)).isoformat()
    params={"filter":f"from_publication_date:{since},to_publication_date:{date.today().isoformat()},type:article|preprint",
      "sort":"publication_date:desc","per-page":str(min(max(limit,1),100)),
      "select":"id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access,best_oa_location,primary_location,locations,referenced_works,related_works,cited_by_count"}
    payload=json.loads(_get(OPENALEX+"?"+urllib.parse.urlencode(params)).decode())
    output=[]
    for item in payload.get("results",[]):
        published=item.get("publication_date") or ""
        if published and published>date.today().isoformat():
            continue
        authors=[(a.get("author") or {}).get("display_name") for a in item.get("authorships",[])]
        topic=item.get("primary_topic") or {}; topic_rows=[_topic_record(t) for t in (item.get("topics") or [])]
        primary=_topic_record(topic)
        output.append({"id":item.get("id",""),"source":"OpenAlex","title":(item.get("title") or "").strip(),
          "date":item.get("publication_date") or "","url":(item.get("ids") or {}).get("doi") or item.get("id",""),
          "doi":item.get("doi") or "","pmid":str((item.get("ids") or {}).get("pmid","")).rstrip("/").rsplit("/",1)[-1],"pmcid":str((item.get("ids") or {}).get("pmcid","")).rstrip("/").rsplit("/",1)[-1],"authors":[a for a in authors[:8] if a],
          "field":(topic.get("field") or {}).get("display_name","Unclassified"),
          "primary_topic":primary,"topics":topic_rows,
          "topic_names":[t["name"] for t in topic_rows if t.get("name")],
          "abstract":_abstract(item.get("abstract_inverted_index")),
          "open_access":(item.get("open_access") or {}).get("is_oa"),
          "full_text_pdf_url":_pdf_url(item),"full_text":"","full_text_status":"not_attempted",
          "referenced_works":(item.get("referenced_works") or [])[:30],
          "related_works":(item.get("related_works") or [])[:10],
          "cited_by_count":item.get("cited_by_count",0)})
    return output

def fetch_openalex_method_backfill(limit=100,min_age_days=180,max_age_days=1095,page=1):
    """Fetch a bounded historical method-paper pool, separate from the recent problem window."""
    today=date.today()
    newer=(today-timedelta(days=max(1,min_age_days))).isoformat()
    older=(today-timedelta(days=max(min_age_days+1,max_age_days))).isoformat()
    params={"filter":f"from_publication_date:{older},to_publication_date:{newer},type:article|preprint",
      "search":"method OR framework OR algorithm OR estimation OR optimization",
      "sort":"publication_date:desc","per-page":str(min(max(int(limit),1),100)),
      "page":str(min(max(int(page),1),100)),
      "select":"id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access,best_oa_location,primary_location,locations,referenced_works,related_works,cited_by_count"}
    payload=json.loads(_get(OPENALEX+"?"+urllib.parse.urlencode(params)).decode())
    output=[]
    for item in payload.get("results",[]):
        authors=[(a.get("author") or {}).get("display_name") for a in item.get("authorships",[])]
        topic=item.get("primary_topic") or {}; rows=[_topic_record(t) for t in (item.get("topics") or [])]
        output.append({"id":item.get("id",""),"source":"OpenAlex method backfill",
          "title":(item.get("title") or "").strip(),"date":item.get("publication_date") or "",
          "url":(item.get("ids") or {}).get("doi") or item.get("id",""),"doi":item.get("doi") or "",
          "pmid":str((item.get("ids") or {}).get("pmid","")).rstrip("/").rsplit("/",1)[-1],
          "pmcid":str((item.get("ids") or {}).get("pmcid","")).rstrip("/").rsplit("/",1)[-1],
          "authors":[x for x in authors[:8] if x],"field":(topic.get("field") or {}).get("display_name","Unclassified"),
          "primary_topic":_topic_record(topic),"topics":rows,"topic_names":[x["name"] for x in rows if x.get("name")],
          "abstract":_abstract(item.get("abstract_inverted_index")),
          "open_access":(item.get("open_access") or {}).get("is_oa"),
          "full_text_pdf_url":_pdf_url(item),"full_text":"","full_text_status":"not_attempted",
          "referenced_works":(item.get("referenced_works") or [])[:30],
          "related_works":(item.get("related_works") or [])[:10],"cited_by_count":item.get("cited_by_count",0)})
    return output

def fetch_openalex_prior_art(problem_phrase,method_phrase,limit=5):
    """Run one bounded phrase-combination query; hits are warning signals, not novelty proof."""
    query=" ".join(x.strip() for x in (problem_phrase,method_phrase) if x and x.strip())
    if not query: return {"count":0,"work_ids":[]}
    params={"search":query,"per-page":str(min(max(int(limit),1),5)),
      "select":"id,title,doi,publication_date"}
    payload=json.loads(_get(OPENALEX+"?"+urllib.parse.urlencode(params)).decode())
    rows=payload.get("results",[])
    return {"count":int(payload.get("meta",{}).get("count",len(rows))),
      "work_ids":[x.get("id") for x in rows if x.get("id")][:5],
      "query_terms":[x for x in (problem_phrase,method_phrase) if x]}



def fetch_openalex_structural_methods(abstractions, per_query=8, max_problem_queries=3):
    """Retrieve method candidates using separate semantic and Boolean OpenAlex calls.

    OpenAlex semantic search is issued independently from ordinary Boolean
    search. Results are metadata candidates only; downstream method-statement
    extraction must still verify that a record actually describes a method.
    """
    query_specs=[]
    seen=set()
    for item in abstractions:
        if not isinstance(item,dict) or not item.get("is_abstractable"):
            continue
        for mode,key in (("semantic","semantic_query"),("boolean","boolean_query")):
            query=str(item.get(key) or "").strip()
            if not query or (mode,query.casefold()) in seen:
                continue
            seen.add((mode,query.casefold()))
            query_specs.append((mode,query))
        if len({q for _,q in query_specs}) >= max_problem_queries*2:
            break
    output=[]
    seen_ids=set()
    errors=[]
    for mode,query in query_specs[:max_problem_queries*2]:
        params={"per-page":str(min(max(int(per_query),1),10)),
          "select":"id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access,best_oa_location,primary_location,locations,cited_by_count"}
        params["search.semantic" if mode=="semantic" else "search"]=query
        try:
            payload=json.loads(_get(OPENALEX+"?"+urllib.parse.urlencode(params)).decode())
            for item in payload.get("results",[]):
                ident=item.get("id","")
                if not ident or ident in seen_ids:
                    continue
                seen_ids.add(ident)
                authors=[(a.get("author") or {}).get("display_name") for a in item.get("authorships",[])]
                topic=item.get("primary_topic") or {}
                rows=[_topic_record(t) for t in (item.get("topics") or [])]
                output.append({"id":ident,"source":"OpenAlex structural "+mode+" retrieval",
                  "retrieval_mode":mode,"retrieval_query":query,
                  "title":(item.get("title") or "").strip(),
                  "date":item.get("publication_date") or "",
                  "url":(item.get("ids") or {}).get("doi") or ident,
                  "doi":item.get("doi") or "",
                  "pmid":str((item.get("ids") or {}).get("pmid","")).rstrip("/").rsplit("/",1)[-1],
                  "pmcid":str((item.get("ids") or {}).get("pmcid","")).rstrip("/").rsplit("/",1)[-1],
                  "authors":[a for a in authors[:8] if a],
                  "field":(topic.get("field") or {}).get("display_name","Unclassified"),
                  "primary_topic":_topic_record(topic),"topics":rows,
                  "topic_names":[x["name"] for x in rows if x.get("name")],
                  "abstract":_abstract(item.get("abstract_inverted_index")),
                  "open_access":(item.get("open_access") or {}).get("is_oa"),
                  "full_text_pdf_url":_pdf_url(item),"full_text":"",
                  "full_text_status":"not_attempted","referenced_works":[],
                  "related_works":[],"cited_by_count":item.get("cited_by_count",0)})
        except Exception as exc:
            errors.append({"mode":mode,"query":query[:240],
              "error":f"{type(exc).__name__}: {str(exc)[:240]}"})
    return output,{"queries_attempted":len(query_specs[:max_problem_queries*2]),
      "records_returned":len(output),"errors":errors,
      "strategy":"Separate OpenAlex search.semantic and search requests; deduplicated by OpenAlex work ID.",
      "interpretation":"Search results are candidates, not confirmed method papers or evidence of transfer."}


def fetch_arxiv(days=7,limit=100):
    # Bound the server-side search to the requested publication window. A
    # catalogue-wide all:* query can be needlessly expensive and has been
    # associated with intermittent arXiv 5xx responses. Keep to one bounded
    # request per scan; arXiv asks clients to use one connection and no more
    # than one request every three seconds.
    cutoff=date.today()-timedelta(days=max(1,days))
    start=cutoff.strftime("%Y%m%d")+"0000"
    end=date.today().strftime("%Y%m%d")+"2359"
    params={"search_query":f"submittedDate:[{start} TO {end}]","start":"0",
      "max_results":str(min(max(limit,1),100)),
      "sortBy":"submittedDate","sortOrder":"descending"}
    root=ET.fromstring(_get(ARXIV+"?"+urllib.parse.urlencode(params),timeout=30).decode())
    ns={"a":"http://www.w3.org/2005/Atom"}
    first=root.find("a:entry",ns)
    if first is not None:
        ident=first.findtext("a:id",default="",namespaces=ns) or ""
        if "/api/errors" in ident:
            message=first.findtext("a:summary",default="Unknown arXiv API error",namespaces=ns)
            raise RuntimeError("arXiv API query error: "+message)
    output=[]
    for entry in root.findall("a:entry",ns):
        published=(entry.findtext("a:published",default="",namespaces=ns) or "")[:10]
        try:
            parsed_date=date.fromisoformat(published)
            if parsed_date<cutoff or parsed_date>date.today(): continue
        except ValueError: continue
        ident=entry.findtext("a:id",default="",namespaces=ns) or ""
        authors=[a.findtext("a:name",default="",namespaces=ns) for a in entry.findall("a:author",ns)]
        cats=[c.attrib.get("term","") for c in entry.findall("a:category",ns)]
        output.append({"id":ident,"source":"arXiv","title":" ".join((entry.findtext("a:title",default="",namespaces=ns) or "").split()),
          "date":published,"url":ident,"doi":"","authors":[a for a in authors[:8] if a],
          "field":cats[0] if cats else "Unclassified","topics":[],"topic_names":cats[:8],
          "primary_topic":{},"abstract":" ".join((entry.findtext("a:summary",default="",namespaces=ns) or "").split()),
          "open_access":True,"full_text_pdf_url":"https://arxiv.org/pdf/"+ident.rsplit("/",1)[-1],
          "full_text":"","full_text_status":"not_attempted","referenced_works":[],"related_works":[],"cited_by_count":0})
    return output


def fetch_europe_pmc(days=7,limit=100):
    """Fetch recent life-science papers and preprints from Europe PMC.

    Metadata/abstract search is public and keyless. Full text is only linked
    when Europe PMC explicitly marks a PDF as Open Access; no paywall bypass.
    """
    today=date.today()
    since=today-timedelta(days=max(1,days))
    query=f"FIRST_PDATE:[{since.isoformat()} TO {today.isoformat()}]"
    params={"query":query,"format":"json","resultType":"core",
      "pageSize":str(min(max(int(limit),1),100)),"sort":"P_PDATE_D desc"}
    payload=json.loads(_get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+
      urllib.parse.urlencode(params)).decode())
    result_list=payload.get("resultList") if isinstance(payload,dict) else None
    if not isinstance(result_list,dict) or not isinstance(result_list.get("result"),list):
        raise RuntimeError("Europe PMC returned an incomplete search response")
    output=[]
    for item in (payload.get("resultList") or {}).get("result",[]):
        published=(item.get("firstPublicationDate") or item.get("firstIndexDate") or
          item.get("publicationDate") or "")
        if published:
            try:
                if date.fromisoformat(published[:10])>today: continue
            except ValueError:
                published=""
        links=((item.get("fullTextUrlList") or {}).get("fullTextUrl") or [])
        pdf_url=""
        for link in links:
            if (str(link.get("availability","")).casefold()=="open access" and
                str(link.get("documentStyle","")).casefold()=="pdf" and
                str(link.get("url","")).startswith("https://")):
                pdf_url=link["url"]
                break
        doi=(item.get("doi") or "").strip()
        if doi and not doi.lower().startswith("https://doi.org/"):
            doi="https://doi.org/"+doi
        source_id=(item.get("id") or "").strip()
        record_source=(item.get("source") or "MED").strip()
        pmid=(item.get("pmid") or "").strip()
        pmcid=(item.get("pmcid") or "").strip()
        article_url=(doi if doi else
          (f"https://europepmc.org/article/{record_source}/{source_id}" if source_id else ""))
        abstract=re.sub(r"<[^>]+>"," ",item.get("abstractText") or "")
        abstract=" ".join(abstract.replace("&lt;","<").replace("&gt;",">").split())
        authors=(item.get("authorString") or "").split(", ")
        output.append({"id":f"EuropePMC:{record_source}:{source_id}" if source_id else article_url,
          "source":"Europe PMC","title":" ".join((item.get("title") or "").split()),
          "date":published[:10] if published else "","url":article_url,"doi":doi,
          "pmid":pmid,"pmcid":pmcid,"authors":authors[:8],
          "field":"Life Sciences","topics":[],"topic_names":[],
          "primary_topic":{},"abstract":abstract,
          "open_access":str(item.get("isOpenAccess","")).upper()=="Y",
          "full_text_pdf_url":pdf_url,
          "full_text_xml_url":(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
            if pmcid and str(item.get("isOpenAccess","")).upper()=="Y" else ""),
          "full_text":"","full_text_status":"not_attempted",
          "referenced_works":[],"related_works":[],
          "cited_by_count":int(item.get("citedByCount") or 0)})
    return output

def fetch_openalex_references(papers,max_references=20):
    """Fetch a small, bounded set of older works cited by papers with explicit problem cues.

    This widens the method pool beyond the current publication window while
    keeping expansion to one batched OpenAlex request and a hard record cap.
    """
    problem_markers=("limitation","challenge","challenging","remain difficult",
      "future work","future research","open problem","bottleneck","poor performance",
      "unable to","lack of")
    parents=[p for p in papers if p.get("source")=="OpenAlex" and p.get("abstract")
      and any(marker in p.get("abstract","").casefold() for marker in problem_markers)
      and p.get("referenced_works")]
    parent_refs={}
    cap=max(0,min(int(max_references),50))
    for parent in parents[:12]:
        for ref in (parent.get("referenced_works") or [])[:3]:
            short=str(ref).rstrip("/").rsplit("/",1)[-1]
            if not short.startswith("W"):
                continue
            parent_refs.setdefault(short,[])
            if len(parent_refs[short])<3:
                parent_refs[short].append({"title":parent.get("title",""),"url":parent.get("url","")})
            if len(parent_refs)>=cap:
                break
        if len(parent_refs)>=cap:
            break
    if not parent_refs:
        return []
    ids=list(parent_refs)
    params={"filter":"openalex:"+"|".join(ids)+",to_publication_date:"+date.today().isoformat(),"per-page":str(len(ids)),
      "select":"id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access,best_oa_location,primary_location,locations,referenced_works,related_works,cited_by_count"}
    payload=json.loads(_get(OPENALEX+"?"+urllib.parse.urlencode(params)).decode())
    output=[]
    for item in payload.get("results",[]):
        published=item.get("publication_date") or ""
        if published and published>date.today().isoformat():
            continue
        authors=[(a.get("author") or {}).get("display_name") for a in item.get("authorships",[])]
        topic=item.get("primary_topic") or {}
        topic_rows=[_topic_record(t) for t in (item.get("topics") or [])]
        ident=item.get("id","")
        short=ident.rstrip("/").rsplit("/",1)[-1]
        output.append({"id":ident,"source":"OpenAlex citation expansion",
          "title":(item.get("title") or "").strip(),"date":item.get("publication_date") or "",
          "url":(item.get("ids") or {}).get("doi") or ident,"doi":item.get("doi") or "",
          "authors":[a for a in authors[:8] if a],
          "field":(topic.get("field") or {}).get("display_name","Unclassified"),
          "primary_topic":_topic_record(topic),"topics":topic_rows,
          "topic_names":[t["name"] for t in topic_rows if t.get("name")],
          "abstract":_abstract(item.get("abstract_inverted_index")),
          "open_access":(item.get("open_access") or {}).get("is_oa"),
          "full_text_pdf_url":_pdf_url(item),"full_text":"",
          "full_text_status":"not_attempted",
          "referenced_works":(item.get("referenced_works") or [])[:30],
          "related_works":(item.get("related_works") or [])[:10],
          "cited_by_count":item.get("cited_by_count",0),
          "citation_parent_papers":parent_refs.get(short,[])})
    return output

def fetch_all(days=7,limit=100):
    papers=[]; errors=[]
    for name,fn in (("OpenAlex",fetch_openalex),("arXiv",fetch_arxiv),("Europe PMC",fetch_europe_pmc)):
        try: papers.extend(fn(days=days,limit=limit))
        except Exception as exc: errors.append({"source":name,"error":f"{type(exc).__name__}: {exc}"})
        time.sleep(3)
    unique={}
    for p in papers:
        key=p.get("doi") or p.get("pmid") or p.get("id") or p.get("url")
        if key and key not in unique and p.get("title"): unique[key]=p
    # Secondary arXiv-to-journal dedup: normalized title plus first-author surname.
    # Keep the richer first record and merge only absent metadata from the duplicate.
    def title_author_key(paper):
        title=re.sub(r"[^a-z0-9]+"," ",(paper.get("title") or "").casefold()).strip()
        authors=paper.get("authors") or []
        first=(authors[0] if authors else "").strip().casefold()
        if "," in first:
            surname_text=first.split(",",1)[0]
        else:
            tokens=first.split()
            surname_text=tokens[0] if len(tokens)>=2 and len(tokens[-1])==1 else (tokens[-1] if tokens else "")
        surname=re.sub(r"[^a-z0-9]+","",surname_text)
        return (title,surname) if title and surname else None
    merged={}
    for paper in unique.values():
        secondary=title_author_key(paper)
        if secondary is None:
            merged[paper.get("doi") or paper.get("pmid") or paper.get("id") or paper.get("url")]=paper
            continue
        if secondary not in merged:
            merged[secondary]=paper
        else:
            primary=merged[secondary]
            for field,value in paper.items():
                if primary.get(field) in (None,"",[],{}) and value not in (None,"",[],{}):
                    primary[field]=value
            primary.setdefault("duplicate_source_records",[]).append({
              "source":paper.get("source"),"id":paper.get("id"),"url":paper.get("url")})
    base=list(merged.values())
    try:
        for cited in fetch_openalex_references(base,max_references=20):
            key=cited.get("doi") or cited.get("id") or cited.get("url")
            if key and key not in unique and cited.get("title"):
                secondary=title_author_key(cited)
                if secondary is None or secondary not in merged:
                    unique[key]=cited
                    merged[secondary or key]=cited
    except Exception as exc:
        errors.append({"source":"OpenAlex citation expansion",
          "error":f"{type(exc).__name__}: {exc}"[:350]})
    return list(merged.values()),errors

def _target_pdf_sections(text):
    """Extract section-aware evidence, including common journal heading variants."""
    headings={
      "methods":("methods","materials and methods","methods and materials","methodology","experimental methods"),
      "limitations":("limitations","study limitations","research limitations","research limitations/implications",
        "limitations and future work","limitations and future research","limitations and future directions",
        "strengths and limitations","limitations and implications","study limitations and implications"),
      "future_work":("future work","future research","future directions","directions for future research",
        "recommendations for future research"),
      "discussion":("discussion","results and discussion","discussion and conclusion","discussion and conclusions"),
      "conclusion":("conclusion","conclusions","concluding remarks","summary and conclusion")}
    lines=(text or "").splitlines()
    found={key:[] for key in headings}
    current=None
    for line in lines:
        value=" ".join(line.strip().split()).strip(" .:-")
        normalized=re.sub(r"^\d+(?:\.\d+)*\s+","",value.casefold()).strip(" .:-")
        matched=None; body_inline=""
        for section,names in headings.items():
            for name in sorted(names,key=len,reverse=True):
                if normalized==name:
                    matched=section; break
                if normalized.startswith(name+" "):
                    matched=section
                    body_inline=value[len(name):].strip(" .:-")
                    break
            if matched: break
        if matched:
            current=matched
            if body_inline: found[current].append(body_inline)
            continue
        if re.match(r"^(references|bibliography|acknowledg(e)?ments|appendix|supplementary material)\b",normalized):
            current=None
        if current and value:
            found[current].append(value)
    return {k:"\n".join(v)[:12000] for k,v in found.items() if v}



def _target_xml_sections(xml_content):
    """Extract explicitly headed sections from Europe PMC JATS full-text XML."""
    root=ET.fromstring(xml_content)
    lines=[]
    def local_name(tag):
        return str(tag).rsplit("}",1)[-1].casefold()
    for section in root.iter():
        if local_name(section.tag)!="sec":
            continue
        children=list(section)
        title=next((child for child in children if local_name(child.tag)=="title"),None)
        if title is None:
            continue
        heading=" ".join("".join(title.itertext()).split())
        body=[]
        for child in children:
            if local_name(child.tag)=="p":
                paragraph=" ".join("".join(child.itertext()).split())
                if paragraph: body.append(paragraph)
        if heading and body:
            lines.append(heading)
            lines.extend(body)
    return _target_pdf_sections("\n".join(lines))


def select_limitations_full_text_papers(papers,max_documents=5):
    """Prioritize OA full-text papers most likely to contain explicit limitations."""
    markers=("limitation","limitations","future work","future research","future direction",
      "research gap","remain challenging","remains challenging","remain difficult","remains difficult",
      "cannot","unable to","lack of","insufficient","inadequate","not well understood",
      "single-centre","single center","cross-sectional","self-reported","generalizability")
    ranked=[]
    for index,paper in enumerate(papers):
        if paper.get("source") not in {"OpenAlex","arXiv","Europe PMC"}:
            continue
        if not (paper.get("full_text_pdf_url") or paper.get("full_text_xml_url")):
            continue
        abstract=(paper.get("abstract") or "").casefold()
        title=(paper.get("title") or "").casefold()
        hits=sum(1 for marker in markers if marker in abstract)
        title_hits=sum(1 for marker in markers if marker in title)
        ranked.append((hits*3+title_hits*2,int(bool(paper.get("open_access"))),
          str(paper.get("date") or ""),-index,paper))
    ranked.sort(key=lambda row:(row[0],row[1],row[2],row[3]),reverse=True)
    cap=max(0,min(int(max_documents),5))
    return [row[4] for row in ranked[:cap]]



def fetch_open_access_full_text(papers,max_documents=5):
    """Read openly linked PDFs or Europe PMC OA XML and retain targeted sections."""
    errors=[]
    attempted=0
    for paper in papers:
        pdf_url=paper.get("full_text_pdf_url")
        xml_url=paper.get("full_text_xml_url")
        if not (pdf_url or xml_url) or attempted>=min(5,max(0,int(max_documents))):
            continue
        attempted+=1
        try:
            if xml_url:
                req=urllib.request.Request(xml_url,headers={"User-Agent":USER_AGENT,"Accept":"application/xml"})
                with urllib.request.urlopen(req,timeout=30) as response:
                    raw=response.read(8_000_001)
                if len(raw)>8_000_000: raise ValueError("Full-text XML exceeded size limit")
                sections=_target_xml_sections(raw)
                extraction_mode="europe_pmc_full_text_xml"
            else:
                try:
                    import fitz
                except ImportError as exc:
                    raise RuntimeError("PyMuPDF unavailable for PDF extraction") from exc
                req=urllib.request.Request(pdf_url,headers={"User-Agent":USER_AGENT})
                with urllib.request.urlopen(req,timeout=30) as response:
                    raw=response.read(8_000_001)
                if len(raw)>8_000_000 or not raw.startswith(b"%PDF"):
                    raise ValueError("Not a valid PDF or file too large")
                doc=fitz.open(stream=raw,filetype="pdf"); chunks=[]
                for page in doc:
                    chunks.append(page.get_text("text"))
                    if sum(map(len,chunks))>80000: break
                doc.close(); extracted="\n".join(chunks)
                if len(extracted.strip())<500:
                    raise ValueError("No usable embedded text; likely scanned PDF")
                sections=_target_pdf_sections(extracted)
                extraction_mode="targeted_pdf_sections"
            paper["full_text_sections"]=sections
            targeted="\n\n".join("## "+k.replace("_"," ").title()+"\n"+v for k,v in sections.items())
            paper["full_text"]=targeted[:30000] if targeted else ""
            paper["full_text_status"]="extracted" if targeted else "extracted_no_target_sections"
            paper["full_text_extraction_mode"]=extraction_mode if targeted else extraction_mode+"_no_target_headings"
        except Exception as exc:
            paper["full_text_status"]="failed"
            errors.append({"source":"full_text","paper":paper.get("title",""),
              "error":f"{type(exc).__name__}: {exc}"[:350]})
        time.sleep(.25)
    return papers,errors

def fetch_openalex_underlying_methods(survey_paper, max_methods=5, per_method=4):
    """Find primary research papers for concrete methods named by a survey/review.

    This is a bounded lead-generation stage: it never treats search results as
    validated evidence. Review/survey records are excluded from returned primary
    method candidates so the next screening stage can inspect original studies.
    """
    text_blob = " ".join((survey_paper.get("title") or "", survey_paper.get("abstract") or "",
                          survey_paper.get("full_text") or ""))
    # Capture technique names introduced by common survey phrasing. Keep the
    # extracted phrases visible for audit; do not invent a method from a topic.
    patterns = (
        r"(?:such as|including|for example|e\.g\.)\s+([^.;:]{8,220})",
        r"(?:methods?|algorithms?|approaches?|frameworks?)\s+(?:such as|including)\s+([^.;:]{8,220})",
    )
    phrases = []
    for pattern in patterns:
        for match in re.finditer(pattern, text_blob, re.I):
            for part in re.split(r",|;|\\band\\b|\\bor\\b", match.group(1), flags=re.I):
                phrase = re.sub(r"\\([^)]*\\)", "", part).strip(" .()")
                phrase = re.sub(r"^(?:the|a|an)\\s+", "", phrase, flags=re.I)
                if 5 <= len(phrase.split()) <= 9 and len(phrase) <= 90:
                    if phrase.casefold() not in {x.casefold() for x in phrases}:
                        phrases.append(phrase)
    output, errors, seen = [], [], set()
    for phrase in phrases[:max(0, int(max_methods))]:
        params = {"search": phrase, "per-page": str(min(max(int(per_method), 1), 5)),
          "sort": "relevance_score:desc",
          "select": "id,doi,title,publication_date,authorships,primary_topic,topics,abstract_inverted_index,ids,open_access,best_oa_location,primary_location,locations,cited_by_count"}
        try:
            payload = json.loads(_get(OPENALEX + "?" + urllib.parse.urlencode(params)).decode())
            for item in payload.get("results", []):
                ident = item.get("id", "")
                title = (item.get("title") or "").strip()
                abstract = _abstract(item.get("abstract_inverted_index"))
                if not ident or ident in seen or not title or not abstract:
                    continue
                if re.search(r"\\b(review|survey|systematic review|meta-analysis|bibliometric)\\b", title, re.I):
                    continue
                # Require the queried technique to be evidenced in the primary
                # record, not merely returned by a broad search ranking.
                if phrase.casefold() not in (title + " " + abstract).casefold():
                    continue
                seen.add(ident)
                authors = [(a.get("author") or {}).get("display_name") for a in item.get("authorships", [])]
                topic = item.get("primary_topic") or {}
                rows = [_topic_record(t) for t in (item.get("topics") or [])]
                output.append({"id": ident, "source": "OpenAlex survey method expansion",
                  "retrieval_mode": "named_method_primary_study", "retrieval_query": phrase,
                  "survey_source_url": survey_paper.get("url", ""),
                  "title": title, "date": item.get("publication_date") or "",
                  "url": (item.get("ids") or {}).get("doi") or ident,
                  "doi": item.get("doi") or "", "pmid": str((item.get("ids") or {}).get("pmid", "")).rstrip("/").rsplit("/", 1)[-1],
                  "pmcid": str((item.get("ids") or {}).get("pmcid", "")).rstrip("/").rsplit("/", 1)[-1],
                  "authors": [a for a in authors[:8] if a],
                  "field": (topic.get("field") or {}).get("display_name", "Unclassified"),
                  "primary_topic": _topic_record(topic), "topics": rows,
                  "topic_names": [x["name"] for x in rows if x.get("name")],
                  "abstract": abstract, "open_access": (item.get("open_access") or {}).get("is_oa"),
                  "full_text_pdf_url": _pdf_url(item), "full_text": "",
                  "full_text_status": "not_attempted", "referenced_works": [],
                  "related_works": [], "cited_by_count": item.get("cited_by_count", 0)})
        except Exception as exc:
            errors.append({"method_phrase": phrase[:120],
              "error": f"{type(exc).__name__}: {str(exc)[:200]}"})
    return output, {"survey_paper": survey_paper.get("title", ""),
      "survey_url": survey_paper.get("url", ""), "method_phrases_extracted": phrases[:max(0, int(max_methods))],
      "primary_method_records_returned": len(output), "errors": errors,
      "interpretation": "Bounded discovery leads only; primary-study status and method applicability require downstream evidence screening."}

