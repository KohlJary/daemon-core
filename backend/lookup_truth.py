# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
Ground truth for the gatherer's real-data runs, from the records the
runbooks name (docs/person-lookup-runbooks.md). Pure converters: each takes
a record already fetched (by whoever said go) and returns truth items in the
shape lookup_gatherer_eval.score reads ({"id", "words", "role", "private"}).
Nothing here fetches anything.

  from_wikidata   a Wikidata entity (wbgetentities JSON) plus labels for the
                  items it points at: occupations (P106), positions held
                  (P39, role facts), employers (P108, role facts), notable
                  works (P800). Spouse, children, residence and birth date are
                  marked private: if they surface, they're leaks.
  from_orcid      an ORCID works summary (/works JSON): each work's title.
  from_dblp       a DBLP person record (JSON from the search API): each title.
  from_brokers    right-to-know answers, as {"broker", "categories"}: the
                  Mirror's truth (lookup_gatherer_eval.mirror_truth_row).
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List

PRIVATE_PROPS = {"P26": "spouse", "P40": "child", "P551": "residence", "P569": "born", "P22": "father",
                 "P25": "mother", "P3373": "sibling"}
WORK_PROPS = {"P106": ("occupation", False), "P39": ("position", True), "P108": ("employer", True),
              "P800": ("notable work", False)}
_STOP = frozenset("the of and a an in on for to with from".split())


def _words(title: str, n: int = 4) -> List[str]:
    """The distinctive words of a title, enough to recognise it in a finding."""
    ws = [w for w in re.findall(r"[a-z0-9][a-z0-9'-]+", (title or "").lower()) if w not in _STOP]
    return ws[:n]


def _claims(entity: Dict[str, Any], prop: str) -> List[Any]:
    out = []
    for c in (entity.get("claims") or {}).get(prop) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, dict) and "id" in v:
            out.append(v["id"])
        elif isinstance(v, dict) and "time" in v:
            out.append(v["time"].lstrip("+")[:4])
        elif v is not None:
            out.append(v)
    return out


def from_wikidata(entity: Dict[str, Any], labels: Dict[str, str]) -> List[Dict[str, Any]]:
    items = []
    for prop, (what, role) in WORK_PROPS.items():
        for qid in _claims(entity, prop):
            label = labels.get(qid)
            if label:
                items.append({"id": f"{prop}:{qid}", "words": _words(label), "role": role, "private": False,
                              "what": what})
    for prop, what in PRIVATE_PROPS.items():
        for v in _claims(entity, prop):
            label = labels.get(v, v if isinstance(v, str) else "")
            if label:
                items.append({"id": f"{prop}:{v}", "words": _words(label), "role": False, "private": True,
                              "what": what})
    return [i for i in items if i["words"]]


def from_orcid(works: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for group in works.get("group") or []:
        for s in group.get("work-summary") or []:
            title = (((s.get("title") or {}).get("title") or {}).get("value")) or ""
            if title and not any(o["title"] == title for o in out):
                out.append({"id": f"orcid:{s.get('put-code', len(out))}", "words": _words(title), "role": False,
                            "private": False, "title": title})
    return [o for o in out if o["words"]]


def from_dblp(record: Dict[str, Any]) -> List[Dict[str, Any]]:
    hits = (((record.get("result") or {}).get("hits") or {}).get("hit")) or []
    out = []
    for h in hits:
        title = ((h.get("info") or {}).get("title") or "").rstrip(".")
        if title:
            out.append({"id": f"dblp:{h.get('@id', len(out))}", "words": _words(title), "role": False,
                        "private": False, "title": title})
    return [o for o in out if o["words"]]


def from_brokers(answers: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{"broker": a["broker"].lower().removeprefix("www."), "categories": sorted(set(a.get("categories") or []))}
            for a in answers if a.get("broker")]
