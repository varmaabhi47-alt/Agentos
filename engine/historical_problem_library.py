"""Persistent historical library of evidence-backed research problems.

This module deliberately does not alter method/solution discovery. It makes a
small, rotating OpenAlex metadata search, then applies the existing local
problem extractor and structural abstractor before a record can enter the
persistent library. Scores are triage ranks, never probabilities.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from engine.sources import OPENALEX, _abstract, _topic_record, _get
from engine.problem_solution import extract_statements
from engine.structural_abstractor import abstract_problem

MAX_LIBRARY_RECORDS = 500
MIN_PROBLEM_EVIDENCE_SCORE = 3
SEARCH_TERMS = ("limitations", '"future work"')


def load_state(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        start = int(value.get("next_start_year", date.today().year))
        end = int(value.get("next_end_year", date.today().year))
        slot = int(value.get("search_slot", 0))
        return {"next_start_year": max(1600, min(start, date.today().year)),
                "next_end_year": max(1600, min(end, date.today().year)),
                "search_slot": max(0, min(slot, len(SEARCH_TERMS)-1)),
                "exhausted": bool(value.get("exhausted", False))}
    except (OSError, ValueError, TypeError, AttributeError):
        year = date.today().year
        return {"next_start_year": year, "next_end_year": year, "search_slot": 0}


def write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def load_library(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            if isinstance(row, dict) and row.get("problem_library_key"):
                rows.append(row)
        except (ValueError, TypeError):
            continue
    return rows


def write_library(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                            for row in rows), encoding="utf-8")


def fetch_historical_problem_slice(start_year: int, end_year: int,
                                   search_term: str, limit: int = 100) -> list[dict]:
    """Fetch one bounded historical year-slice from OpenAlex (no AI/API key)."""
    params = {
        "search": search_term,
        "filter": (f"from_publication_date:{start_year}-01-01,"
                   f"to_publication_date:{end_year}-12-31,type:article|preprint"),
        "sort": "cited_by_count:desc",
        "per-page": str(min(max(int(limit), 1), 100)),
        "select": ("id,doi,title,publication_date,authorships,primary_topic,topics,"
                   "abstract_inverted_index,ids,open_access,cited_by_count"),
    }
    payload = json.loads(_get(OPENALEX + "?" + urlencode(params)).decode("utf-8"))
    records = []
    for item in payload.get("results", []):
        abstract = _abstract(item.get("abstract_inverted_index"))
        if not abstract.strip():
            continue
        topic = item.get("primary_topic") or {}
        topic_row = _topic_record(topic)
        authors = [(a.get("author") or {}).get("display_name")
                   for a in item.get("authorships", [])]
        ids = item.get("ids") or {}
        records.append({
            "id": item.get("id", ""),
            "source": "OpenAlex historical problem library",
            "title": (item.get("title") or "").strip(),
            "date": item.get("publication_date") or "",
            "url": ids.get("doi") or item.get("id", ""),
            "doi": item.get("doi") or "",
            "authors": [name for name in authors[:8] if name],
            "field": (topic.get("field") or {}).get("display_name", "Unclassified"),
            "primary_topic": topic_row,
            "abstract": abstract,
            "open_access": (item.get("open_access") or {}).get("is_oa"),
            "cited_by_count": item.get("cited_by_count", 0),
            "full_text": "",
            "full_text_status": "not_attempted",
        })
    return records


def _key(paper: dict) -> str:
    return ((paper.get("doi") or "").casefold()
            or paper.get("id") or paper.get("url") or "")


def curate_problem_paper(paper: dict) -> dict | None:
    """Accept only papers with extractable, specific problem evidence and a bottleneck."""
    if not _key(paper) or not (paper.get("abstract") or "").strip():
        return None
    evidence = extract_statements(paper)
    accepted = []
    for statement in evidence.get("problems", []):
        score = int(evidence.get("problem_evidence_scores", {}).get(statement, 0))
        abstraction = abstract_problem(paper.get("title", ""),
                                       paper.get("field", ""), statement)
        bottlenecks = abstraction.get("structural_bottlenecks") or []
        # A real limitation needs both local textual evidence and a recognized
        # structural constraint. This rejects generic "more research is needed".
        if score >= MIN_PROBLEM_EVIDENCE_SCORE and abstraction.get("is_abstractable") and bottlenecks:
            accepted.append({
                "statement": statement,
                "evidence_source": evidence.get("problem_evidence_sources", {}).get(statement, "unknown"),
                "evidence_score": score,
                "structural_bottlenecks": bottlenecks,
            })
    if not accepted:
        return None
    accepted.sort(key=lambda row: (-row["evidence_score"], row["statement"].casefold()))
    item = dict(paper)
    item["curated_problem_statements"] = accepted[:4]
    item["problem_library_score"] = max(row["evidence_score"] for row in accepted)
    item["problem_library_key"] = _key(paper)
    item["problem_library_validated_at"] = datetime.now(timezone.utc).isoformat()
    item["problem_library_policy"] = "local_evidence_plus_structural_bottleneck_v1"
    return item


def refresh_problem_library(existing: list[dict], candidates: list[dict],
                            max_records: int = MAX_LIBRARY_RECORDS):
    """Deduplicate and upsert only locally validated historical problem papers."""
    store = {row.get("problem_library_key"): row for row in existing
             if row.get("problem_library_key")}
    added = updated = rejected = 0
    for paper in candidates:
        curated = curate_problem_paper(paper)
        if not curated:
            rejected += 1
            continue
        key = curated["problem_library_key"]
        previous = store.get(key)
        if previous and (previous.get("abstract") == curated.get("abstract")
                         and previous.get("problem_library_score") == curated.get("problem_library_score")
                         and previous.get("curated_problem_statements") == curated.get("curated_problem_statements")):
            continue
        if previous:
            updated += 1
        else:
            added += 1
        store[key] = curated
    rows = sorted(store.values(),
                  key=lambda row: (row.get("problem_library_score", 0),
                                   row.get("cited_by_count", 0),
                                   row.get("date", "")), reverse=True)
    rows = rows[:max_records]
    return rows, {"problem_library_records": len(rows), "added": added,
                  "updated": updated, "rejected_without_strong_evidence": rejected}


def next_historical_slice(state: dict) -> tuple[int, int, str, dict]:
    """Walk backwards in ten-year slices; alternate limitation/future-work queries."""
    if state.get("exhausted"):
        return 1600, 1600, "", dict(state)
    start = state["next_start_year"]
    end = state["next_end_year"]
    term = SEARCH_TERMS[state["search_slot"]]
    next_state = dict(state)
    if state["search_slot"] + 1 < len(SEARCH_TERMS):
        next_state["search_slot"] += 1
    else:
        next_state["search_slot"] = 0
        if start <= 1600:
            next_state["exhausted"] = True
        else:
            next_state["next_end_year"] = start - 1
            next_state["next_start_year"] = max(1600, start - 10)
    return start, end, term, next_state


def select_problem_papers_for_matching(rows: list[dict], max_papers: int = 30) -> list[dict]:
    """Choose a bounded, bottleneck-diverse subset for the expensive pair matcher.

    The full library remains intact; only this small subset joins each run's
    pair-generation pool. This prevents historical archive growth from causing
    quadratic matching work on every daily scan.
    """
    ordered = sorted(
        rows,
        key=lambda row: (
            -int(row.get("problem_library_score", 0)),
            -int(row.get("cited_by_count", 0) or 0),
            str(row.get("date", "")),
            str(row.get("problem_library_key", "")),
        ),
    )
    selected = []
    covered = set()
    deferred = []
    for row in ordered:
        bottlenecks = {
            item.get("bottleneck")
            for statement in row.get("curated_problem_statements", [])
            for item in statement.get("structural_bottlenecks", [])
            if item.get("bottleneck")
        }
        if not bottlenecks or bottlenecks - covered:
            selected.append(row)
            covered.update(bottlenecks)
        else:
            deferred.append(row)
        if len(selected) >= max(1, int(max_papers)):
            return selected
    for row in deferred:
        if row not in selected:
            selected.append(row)
        if len(selected) >= max(1, int(max_papers)):
            break
    return selected
