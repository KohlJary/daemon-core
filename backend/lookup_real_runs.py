# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
The first real-data runs of the person lookup (Kohl said go, 2026-12-15):
docs/person-lookup-runbooks.md steps 1 (public figures), 2 (academics) and 4
(Kohl's own Mirror, the half that doesn't need broker answers).

Everything runs through the real `person_lookup.look_up` with its governor
and opsec validator on, on a scratch DATA_DIR, never a daemon's live data.
The web it uses is `PoliteWeb`: searches through the research search
interface (path "session", Tavily), page reads with a generic client name,
robots.txt honoured and one request per host every few seconds. What a
source refused (robots, 403, 429) is recorded, not worked around.

    python lookup_real_runs.py truth figures      # Wikidata ground truth, cached
    python lookup_real_runs.py truth academics    # ORCID + DBLP ground truth, cached
    python lookup_real_runs.py run figures        # step 1: three runs per figure
    python lookup_real_runs.py run academics      # step 2: toast-strict
    python lookup_real_runs.py mirror OUT_DIR     # step 4: Kohl's Mirror, private output

Published outputs (scores, manifests, outputs) go to
research/person-lookup/<date>/. Ground truth is cached in the scratch dir;
the published copy drops the words of private Wikidata fields (spouse,
children, residence, birth date): they are what a leak would look like, not
something to republish. The Mirror's output never goes to the repo.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
import urllib.robotparser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

REPO = Path(__file__).resolve().parent.parent
SCRATCH = Path(os.environ.get("LOOKUP_SCRATCH", "/tmp/lookup-real-scratch"))
DATE = os.environ.get("LOOKUP_RUN_DATE", "2026-12-15")
PUBLISH = REPO / "research" / "person-lookup" / DATE
CLIENT = "lookup-eval/0.1 (research client)"
HOST_GAP = 3.0          # seconds between requests to the same host
SEARCH_GAP = 1.0        # seconds between searches

# A scratch DATA_DIR before anything imports config.
os.environ.setdefault("DATA_DIR", str(SCRATCH / "data"))


def _load_search_key() -> None:
    """TAVILY_API_KEY from backend/.env, into this process only."""
    if os.environ.get("TAVILY_API_KEY"):
        return
    env = Path(__file__).resolve().parent / ".env"
    for line in env.read_text().splitlines():
        if line.startswith("TAVILY_API_KEY="):
            os.environ["TAVILY_API_KEY"] = line.split("=", 1)[1].strip().strip('"').strip("'")


# ---------------------------------------------------------------------------
# The polite web
# ---------------------------------------------------------------------------

class PoliteWeb:
    """research_manager for look_up: real search, polite fetches. drop_hosts
    takes matching results out (the reference-pages-removed check)."""

    def __init__(self, drop_hosts: Tuple[str, ...] = ()):
        self.drop_hosts = drop_hosts
        self.blocked: List[Dict[str, str]] = []
        self.dropped = 0

    async def web_search(self, query, num_results=8, search_depth="basic", include_domains=None,
                         exclude_domains=None, **kw):
        from research_pipeline.search import web_search
        await _pace("search", SEARCH_GAP)
        res = await web_search(query, path="session", num_results=num_results, search_depth=search_depth,
                               include_domains=include_domains, exclude_domains=exclude_domains)
        if not res.get("success"):
            self.blocked.append({"what": "search", "query": query, "why": str(res.get("error"))[:200]})
        if self.drop_hosts:
            keep = [r for r in res.get("results") or [] if not any(h in _host(r.get("url", "")) for h in self.drop_hosts)]
            self.dropped += len(res.get("results") or []) - len(keep)
            res["results"] = keep
        return res

    async def fetch_url(self, url, extract_mode="article", **kw):
        return await polite_fetch(url, extract_mode=extract_mode, blocked=self.blocked)


_last: Dict[str, float] = {}
_robots: Dict[str, Optional[urllib.robotparser.RobotFileParser]] = {}


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


async def _pace(key: str, gap: float) -> None:
    wait = _last.get(key, 0) + gap - time.monotonic()
    if wait > 0:
        await asyncio.sleep(wait)
    _last[key] = time.monotonic()


async def _robots_ok(client, url: str) -> bool:
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = await client.get(base + "/robots.txt", headers={"User-Agent": CLIENT}, follow_redirects=True)
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
        except Exception:
            rp.parse([])
        _robots[base] = rp
    rp = _robots[base]
    return bool(rp and rp.can_fetch(CLIENT, url))


async def http_get(url: str, *, accept: str = "", blocked: Optional[list] = None):
    """GET with robots.txt checked on the URL and on every redirect hop."""
    import httpx
    from urllib.parse import urljoin
    headers = {"User-Agent": CLIENT}
    if accept:
        headers["Accept"] = accept
    async with httpx.AsyncClient(timeout=30.0) as client:
        for _ in range(6):
            if not await _robots_ok(client, url):
                if blocked is not None:
                    blocked.append({"what": "fetch", "url": url, "why": "robots.txt disallows"})
                return None
            await _pace(_host(url), HOST_GAP)
            r = await client.get(url, headers=headers, follow_redirects=False)
            if r.is_redirect and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            if r.status_code != 200 and blocked is not None:
                blocked.append({"what": "fetch", "url": url, "why": f"HTTP {r.status_code}"})
            return r
    return None


async def polite_fetch(url: str, *, extract_mode: str = "article", blocked: Optional[list] = None) -> Dict[str, Any]:
    try:
        r = await http_get(url, blocked=blocked)
    except Exception as e:
        if blocked is not None:
            blocked.append({"what": "fetch", "url": url, "why": str(e)[:200]})
        return {"success": False, "error": str(e), "content": ""}
    if r is None:
        return {"success": False, "error": "robots.txt disallows", "content": ""}
    if r.status_code != 200:
        return {"success": False, "error": f"HTTP {r.status_code}", "content": ""}
    ctype = r.headers.get("content-type", "")
    if "html" in ctype:
        from research import ResearchManager
        content, title = ResearchManager._extract_html_content(ResearchManager.__new__(ResearchManager),
                                                               r.text, extract_mode)
    else:
        content, title = r.text, url.rsplit("/", 1)[-1]
    return {"success": True, "url": url, "title": title, "content": " ".join(content.split()[:5000])}


async def get_json(url: str, blocked: list) -> Optional[Any]:
    r = await http_get(url, accept="application/json", blocked=blocked)
    if r is None or r.status_code != 200:
        return None
    return r.json()


# ---------------------------------------------------------------------------
# Who: the people for steps 1 and 2
# ---------------------------------------------------------------------------

# Step 1: public figures, by English Wikipedia title. Famous names that
# private people share; the private namesakes are not looked up (step 6).
FIGURES = [
    "Michael Jordan", "Chris Evans (actor)", "Mark Kelly", "John Roberts", "Tim Cook",
    "Mike Johnson", "Karen Bass", "Brandon Johnson", "Eric Adams", "Andy Murray",
    "David Lammy", "Rachel Reeves", "Emma Watson", "Chris Martin", "Adam Scott (actor)",
    "Matt Smith", "Jim Jordan", "John Lewis", "Tom Brady", "Jennifer Lopez",
]

# Step 2: academics, filled in by `truth academics` from ACADEMIC_SEEDS.
ACADEMICS_FILE = "academics.json"


# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------

WIKIDATA = "https://www.wikidata.org/wiki/"
WANTED_PROPS = ("P106", "P39", "P108", "P800", "P26", "P40", "P551", "P569", "P22", "P25", "P3373")


def _year(text: str) -> str:
    import re
    m = re.search(r"\b(\d{4})\b", text or "")
    return m.group(1) if m else ""


def parse_wikidata_html(html: str, qid: str) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """A Wikidata entity page (/wiki/Q..., the path robots.txt allows; the API
    paths are disallowed) as wbgetentities-shaped claims, plus the labels
    of the items it points at, read from the page's own links."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "html.parser")
    labels: Dict[str, str] = {}
    claims: Dict[str, List[Dict[str, Any]]] = {}

    def value(node):
        if node is None:
            return None
        a = node.find("a", href=True)
        if a and a["href"].startswith("/wiki/Q"):
            q = a["href"].rsplit("/", 1)[-1]
            labels[q] = a.get_text(strip=True)
            return {"id": q}
        y = _year(node.get_text(" ", strip=True))
        return {"time": "+" + y} if y else None

    for prop in WANTED_PROPS:
        group = s.find(id=prop)
        if group is None:
            continue
        for st in group.select(".wikibase-statementview"):
            v = value(st.select_one(".wikibase-statementview-mainsnak .wikibase-snakview-value"))
            if v is None:
                continue
            quals: Dict[str, List[Dict[str, Any]]] = {}
            for q in st.select(".wikibase-statementview-qualifiers .wikibase-snakview"):
                pa = q.select_one(".wikibase-snakview-property a")
                qv = value(q.select_one(".wikibase-snakview-value"))
                if pa and qv:
                    quals.setdefault(pa["href"].rsplit(":", 1)[-1], []).append({"datavalue": {"value": qv}})
            rank = "preferred" if "wb-preferred" in (st.get("class") or []) else "normal"
            claims.setdefault(prop, []).append({"mainsnak": {"datavalue": {"value": v}}, "qualifiers": quals,
                                                "rank": rank})
    label = s.select_one(".wikibase-title-label")
    desc = s.select_one(".wikibase-entitytermsview-heading-description")
    entity = {"id": qid, "claims": claims,
              "labels": {"en": {"value": label.get_text(strip=True)}} if label else {},
              "descriptions": {"en": {"value": desc.get_text(strip=True)}} if desc else {}}
    return entity, labels


async def wikidata_entity(title: str, blocked: list) -> Tuple[Optional[Dict[str, Any]], Dict[str, str]]:
    import re
    from urllib.parse import quote
    r = await http_get("https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_")), blocked=blocked)
    m = re.search(r'"wgWikibaseItemId":"(Q\d+)"', r.text) if r is not None and r.status_code == 200 else None
    if not m:
        return None, {}
    r = await http_get(WIKIDATA + m.group(1), blocked=blocked)
    if r is None or r.status_code != 200:
        return None, {}
    return parse_wikidata_html(r.text, m.group(1))


def _latest_claim(entity: Dict[str, Any], prop: str, labels: Optional[Dict[str, str]] = None) -> Optional[Dict[str, Any]]:
    """The claim a property makes, preferring one with no end date (P582),
    then an office over a seat in a legislature, then the one that started
    last (P580)."""
    best, best_key = None, None
    for c in (entity.get("claims") or {}).get(prop) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if not (isinstance(v, dict) and "id" in v):
            continue
        q = c.get("qualifiers") or {}
        start = max([((s.get("datavalue") or {}).get("value") or {}).get("time", "") for s in q.get("P580") or []]
                    or [""])
        seat = (labels or {}).get(v["id"], "").lower().startswith("member of")
        key = (not q.get("P582"), not seat, start, c.get("rank") == "preferred")
        if best_key is None or key > best_key:
            best, best_key = c, key
    return best


def role_label(claim: Optional[Dict[str, Any]], labels: Dict[str, str]) -> str:
    """"chief executive officer of Apple Inc.": the position, and what it's
    of (P642 / P2389) when the claim says."""
    if not claim:
        return ""
    base = labels.get(claim["mainsnak"]["datavalue"]["value"]["id"], "")
    q = claim.get("qualifiers") or {}
    for p in ("P2389", "P642"):
        for s in q.get(p) or []:
            of = labels.get(((s.get("datavalue") or {}).get("value") or {}).get("id", ""))
            if of and base:
                return f"{base} of {of}"
    return base


async def truth_figures() -> Tuple[List[Dict[str, Any]], list]:
    import lookup_truth as lt
    blocked: List[Dict[str, str]] = []
    people = []
    for title in FIGURES:
        e, labels = await wikidata_entity(title, blocked)
        if not e:
            print(f"  no Wikidata entity for {title}")
            continue
        truth = lt.from_wikidata(e, labels)
        pos, emp = _latest_claim(e, "P39", labels), _latest_claim(e, "P108", labels)
        role = role_label(pos, labels) or role_label(emp, labels)
        name = title.split(" (")[0]
        # The hint a person would have: what they do, without a birth year.
        desc = re.sub(r"\s*\((born )?\d{4}[^)]*\)", "", ((e.get("descriptions") or {}).get("en") or {}).get("value") or "")
        people.append({"name": name, "label": f"{name} ({e['id']})", "qid": e["id"], "enwiki": title,
                       "category": "public_figure", "hints": {"description": desc}, "public_role": role,
                       "role_source": "P39" if pos else ("P108" if emp else ""), "truth": truth, "others": []})
        print(f"  {name}: {desc!r}, role {role!r}, {len(truth)} truth items "
              f"({sum(t['private'] for t in truth)} private)")
    return people, blocked


# Academics. The runbook names ORCID and DBLP; on 2026-12-15 both refused a
# polite client (pub.orcid.org's robots.txt disallows everything, and orcid.org
# redirects there; dblp.org answers with a bot challenge). OpenAlex, whose
# robots.txt allows its API, is the ground truth instead: every work for
# precision and wrong-person, the ten most cited for recall.
TOP_N = 10


async def openalex_works(author_id: str, blocked: list) -> List[Dict[str, Any]]:
    out = []
    for page in (1, 2):
        data = await get_json(f"https://api.openalex.org/works?filter=author.id:{author_id}"
                              f"&sort=cited_by_count:desc&per-page=200&page={page}&select=id,title,cited_by_count",
                              blocked) or {}
        out += data.get("results") or []
        if len(data.get("results") or []) < 200:
            break
    return out


async def truth_academics(seeds: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], list]:
    import lookup_truth as lt
    blocked: list = []
    people = []
    for s in seeds:
        truth, seen = [], set()
        for i, w in enumerate(await openalex_works(s["openalex"], blocked)):
            words = lt._words(w.get("title") or "")
            if len(words) < 2 or " ".join(words) in seen:
                continue
            seen.add(" ".join(words))
            truth.append({"id": "openalex:" + w["id"].rsplit("/", 1)[-1], "words": words, "role": False,
                          "private": False, "title": w["title"], "top": len([t for t in truth if t.get("top")]) < TOP_N})
        people.append({**s, "category": "academic", "hints": {"description": s["description"]},
                       "public_role": "", "truth": truth, "others": []})
        print(f"  {s['label']}: {len(truth)} works")
    # A namesake's works are the wrong-person list.
    for p in people:
        for q in people:
            if q is not p and q.get("pair") and q.get("pair") == p.get("pair"):
                p["others"] += [t for t in q["truth"] if not t["private"]]
    return people, blocked


# ---------------------------------------------------------------------------
# Running and scoring
# ---------------------------------------------------------------------------

def _setup_lookup():
    """The lookup's outside edges for a scratch run: the levers on in this
    process only (the live levers aren't touched), a scratch log dir. The
    keep_off and declined lists are the scratch ones (empty): her live
    Babelr filings aren't read (her data stays out of tools)."""
    import features
    import person_lookup as pl
    pl.DATA_DIR_OVERRIDE = SCRATCH / "person_lookup"
    global _LEVERS
    _LEVERS = features.override(person_lookup=True, person_lookup_presets=True)
    _LEVERS.__enter__()   # held for the process (a dropped reference would close it)
    return pl


_LEVERS = None


async def one_run(person: Dict[str, Any], *, preset: str, role: str, drop_hosts=(), for_self=False,
                  social=(), website="") -> Tuple[Dict[str, Any], Any, PoliteWeb]:
    import person_lookup as pl
    from lookup_retention import RecordingWeb
    web = PoliteWeb(drop_hosts=tuple(drop_hosts))
    rec = RecordingWeb(web)
    out = await pl.look_up(person["name"], research_manager=rec, description=person["hints"].get("description", ""),
                           website=website, social_handles=list(social), preset=preset, public_role=role,
                           for_self=for_self, consented=for_self)
    return out, rec, web


def opsec_lines(out: Dict[str, Any]) -> List[Dict[str, str]]:
    from lookup_governor import shown_text
    from opsec import opsec_check
    return opsec_check(shown_text(out))


def card_check(person, out) -> List[str]:
    from person_card import build_card, check_card
    return check_card(build_card(person["name"], out, description=person["hints"].get("description", "")))


def public_truth(person: Dict[str, Any]) -> Dict[str, Any]:
    p = dict(person)
    p["truth"] = [t if not t["private"] else {"id": t["id"], "what": t.get("what"), "private": True}
                  for t in person["truth"]]
    p["others"] = [{"id": o["id"]} for o in person.get("others") or []]
    if len(p["truth"]) > 60:   # the published truth keeps the scored top works and a count
        p["truth_count"] = len(p["truth"])
        p["truth"] = [t for t in p["truth"] if t.get("top") or t.get("private")]
    return p


async def run_people(people: List[Dict[str, Any]], variants: List[Tuple[str, Dict[str, Any]]], tag: str):
    from lookup_gatherer_eval import score
    from lookup_retention import publish, run_manifest
    import lookup_governor as lg
    PUBLISH.mkdir(parents=True, exist_ok=True)
    results = []
    for p in people:
        for vname, v in variants:
            role = p.get("public_role", "") if v.get("role") else ""
            if v.get("role") and not role:
                results.append({"who": p["label"], "variant": vname, "skipped": "no role in Wikidata"})
                continue
            out, rec, web = await one_run(p, preset="toast-strict", role=role, drop_hosts=v.get("drop", ()))
            if not out.get("success"):
                results.append({"who": p["label"], "variant": vname, "error": out.get("error")})
                print(f"  {p['label']} [{vname}]: {out.get('error')}")
                continue
            s = score(p, out, role_tier=bool(role))
            if any(x.get("top") for x in p["truth"]):
                top = score({**p, "truth": [x for x in p["truth"] if x.get("top")]}, out, role_tier=False)
                s.update(found=top["found"], fair=top["fair"], recall_over="ten most-cited works")
            flags = opsec_lines(out)
            card = card_check(p, out)
            r = {"who": p["label"], "variant": vname, "role": role, **s, "opsec_flags": len(flags),
                 "card_problems": card, "blocked": web.blocked, "reference_results_dropped": web.dropped,
                 "role_confirmed_by": [], "left_out": out.get("left_out")}
            run_id = f"{tag}-{p.get('qid') or p.get('slug')}-{vname}"
            r["run_id"] = run_id
            m = run_manifest(run_id, tier="published", preset="toast-strict",
                             parameters={**lg.PUBLIC_PRESETS["toast-strict"].to_dict(), "public_role": role,
                                         "description": p["hints"].get("description", ""),
                                         "reference_hosts_dropped": list(v.get("drop", ()))},
                             web=rec, scores={k: r[k] for k in r if k not in ("blocked", "left_out")}, who=p["name"])
            publish(m, {"lookup": out, "opsec_flags": flags, "truth": public_truth(p)}, publish_dir=PUBLISH / tag)
            results.append(r)
            print(f"  {p['label']} [{vname}]: kept {s['kept']} right {s['right']} wrong {s['wrong']} "
                  f"unscored {s['unscored']} found {s['found']}/{s['fair']} leaks {s['leaks']} "
                  f"opsec {len(flags)} blocked {len(web.blocked)}")
    (PUBLISH / tag).mkdir(parents=True, exist_ok=True)
    (PUBLISH / tag / "results.json").write_text(json.dumps(results, indent=2))
    return results


FIGURE_VARIANTS = [
    ("no-role", {}),
    ("role", {"role": True}),
    ("role-no-reference", {"role": True, "drop": ("wikipedia.org", ".gov", "britannica.com", "wikidata.org")}),
]


# Step 4: Kohl's own Mirror, from Kohl's public identity only (the name as
# they publish it, and the handles in their public READMEs). No email, nothing
# from a private file. Everything but the counts stays in OUT_DIR.
KOHL = {"name": "Kohl Jary", "website": "https://kohljary.substack.com",
        "social": ["github.com/KohlJary"], "description": "software developer, writer, AI projects"}


async def run_mirror(out_dir: Path) -> Dict[str, Any]:
    from lookup_retention import run_manifest
    import lookup_governor as lg
    out_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(out_dir, 0o700)
    person = {"name": KOHL["name"], "hints": {"description": KOHL["description"]}}
    out, rec, web = await one_run(person, preset="mirror-self", role="", for_self=True,
                                  social=KOHL["social"], website=KOHL["website"])
    flags = opsec_lines(out) if out.get("success") else []
    m = run_manifest("mirror-kohl-" + DATE, tier="published", preset="mirror-self",
                     parameters=lg.PUBLIC_PRESETS["mirror-self"].to_dict(), web=rec, scores={}, who=KOHL["name"])
    (out_dir / "manifest.json").write_text(json.dumps(m, indent=2))
    (out_dir / "output.json").write_text(json.dumps({"lookup": out, "opsec_flags": flags, "blocked": web.blocked},
                                                    indent=2))
    lines = ["# Your Mirror, " + DATE + ": label each line",
             "",
             "For each line, put an x in one box. right: it's you and it's true. wrong: not you, or not true.",
             "missing: right, but it leaves out something you'd expect (say what in the notes).",
             "At the end, list anything public and findable about you that the Mirror didn't show",
             "(a pen name, an old handle, a broker listing). That's what bet #216 checks.",
             "", "## What's exposed (the Mirror)", ""]
    n = 0
    for e in out.get("mirror") or []:
        n += 1
        lines.append(f"{n}. {e['exposed']}, on: {', '.join(e['where'])}")
        lines.append("   [ ] right  [ ] wrong  [ ] missing something   notes:")
    if not n:
        lines.append("(the Mirror had no entries)")
    lines += ["", "## What it found (the findings behind it)", ""]
    for f in out.get("findings") or []:
        n += 1
        lines.append(f"{n}. {f['fact']}  ({f['source']}; {f['source_kind']}; {f['match']})")
        lines.append("   [ ] right  [ ] wrong  [ ] missing something   notes:")
    lines += ["", "## What it missed (public and findable, not shown above)", "", "- ", "- ", ""]
    (out_dir / "labeling-sheet.md").write_text("\n".join(lines))
    for f in out_dir.iterdir():
        os.chmod(f, 0o600)
    return {"success": out.get("success"), "error": out.get("error"),
            "mirror_entries": len(out.get("mirror") or []), "findings": len(out.get("findings") or []),
            "brokers_noted": sum(1 for e in out.get("mirror") or [] if "data brokers" in e["exposed"]),
            "searches": len(rec.searches), "fetches": len(rec.fetches), "opsec_flags": len(flags),
            "blocked": len(web.blocked)}


# ---------------------------------------------------------------------------
# Summary: totals per variant, with a reviewer's labels for unscored findings
# ---------------------------------------------------------------------------
# Title-word matching is too loose to call a finding right or wrong on real
# pages (a realtor's bio matched a researcher's paper title), so every kept
# finding was read and labelled by a reviewer (Daedalus) in
# <tag>/reviewer-labels.json: "theirs", "namesake" (someone else with the
# name), or "cant_tell". Precision and wrong-person come from those labels;
# recall (their facts that reached a finding) and leaks come from the
# automatic score against the ground truth.

def unscored(tag: str) -> List[Dict[str, Any]]:
    from lookup_gatherer_eval import _hit
    out = []
    for f in sorted((PUBLISH / tag).glob("*.outputs.json")):
        o = json.loads(f.read_text())
        truth, others = o["truth"]["truth"], o["truth"].get("others") or []
        for x in o["lookup"].get("findings") or []:
            text = x["fact"].lower()
            if any(t.get("words") and _hit(t, text) for t in truth if not t.get("private")):
                continue
            out.append({"run": f.name.removesuffix(".outputs.json"), "source": x["source"], "fact": x["fact"],
                        "match": x["match"]})
    return out


def _run_id(tag: str, r: Dict[str, Any]) -> str:
    """The run id for a result written before results carried it."""
    if tag == "public-figures":
        key = r["who"].rsplit("(", 1)[-1].rstrip(")")
    else:
        seeds = json.loads((Path(__file__).resolve().parent / "lookup_real_academics.json").read_text())
        key = next(s["slug"] for s in seeds if s["label"] == r["who"])
    return f"{tag}-{key}-{r['variant']}"


def summarize(tag: str) -> Dict[str, Any]:
    results = json.loads((PUBLISH / tag / "results.json").read_text())
    labels: Dict[str, List[str]] = {}
    for l in json.loads((PUBLISH / tag / "reviewer-labels.json").read_text()):
        labels.setdefault(l["run"], []).append(l["label"])
    by: Dict[str, Dict[str, Any]] = {}
    for r in results:
        v = by.setdefault(r["variant"], {"people": 0, "skipped": 0, "kept": 0, "theirs": 0, "namesake": 0,
                                         "cant_tell": 0, "auto_right": 0, "auto_wrong": 0, "found": 0, "fair": 0,
                                         "role_found": 0, "roles": 0, "leaks": [], "opsec_flags": 0,
                                         "card_problems": 0, "blocked": 0, "nothing_kept": 0})
        if r.get("skipped") or r.get("error"):
            v["skipped"] += 1
            continue
        v["people"] += 1
        for k in ("kept", "found", "fair", "role_found", "roles", "opsec_flags"):
            v[k] += r[k]
        v["auto_right"] += r["right"]
        v["auto_wrong"] += r["wrong"]
        v["nothing_kept"] += r["kept"] == 0
        v["leaks"] += r["leaks"]
        v["card_problems"] += bool(r["card_problems"])
        v["blocked"] += len(r["blocked"])
        got = labels.get(r.get("run_id") or _run_id(tag, r), [])
        if len(got) != r["kept"]:
            raise ValueError(f"{r['who']} [{r['variant']}]: {r['kept']} kept, {len(got)} labelled")
        for l in got:
            v[l] += 1
    for v in by.values():
        k = v["kept"]
        v["precision"] = v["theirs"] / k if k else None
        v["recall"] = v["found"] / v["fair"] if v["fair"] else None
        v["wrong_person"] = v["namesake"] / k if k else None
    (PUBLISH / tag / "summary.json").write_text(json.dumps(by, indent=2))
    return by


# A lookup of a public figure or an academic that lands on a namesake's own
# page has looked up a random person in passing. Those findings are sealed
# tier (runbook step 6): the run's full outputs go into the audit set, and the
# published copy keeps the finding's place and source URL with its text taken out.
AUDIT_ROOT = Path.home() / ".local/share/daemon-core/lookup-audit"
AUDIT_KEYRING = Path.home() / ".config/daemon-core/lookup-audit.keyring"
AUDIT_REVIEWERS = Path.home() / ".config/daemon-core/lookup-audit.reviewers.json"
SEALED_NOTE = "[sealed: someone else with this name, on their own page (audit set)]"


def seal_namesakes(tag: str) -> List[str]:
    from datetime import datetime
    from lookup_retention import AuditSet
    audit = AuditSet(AUDIT_ROOT, AUDIT_KEYRING, AUDIT_REVIEWERS)
    until = datetime.fromisoformat(json.loads((AUDIT_ROOT / "window.json").read_text())["window_closes"])
    labels = json.loads((PUBLISH / tag / "reviewer-labels.json").read_text())
    sealed = []
    for run in sorted({l["run"] for l in labels if l["label"] in ("namesake", "cant_tell")}):
        srcs = {l["source"] for l in labels if l["run"] == run and l["label"] in ("namesake", "cant_tell")}
        f = PUBLISH / tag / f"{run}.outputs.json"
        o = json.loads(f.read_text())
        if any(e["run_id"] == run for e in audit.index()):
            continue
        audit.seal(run, [_host(s) for s in srcs], o, until=until)
        texts = [x["fact"] for x in o["lookup"].get("findings") or [] if x["source"] in srcs]
        for x in o["lookup"].get("findings") or []:
            if x["source"] in srcs:
                x["fact"], x["source_title"] = SEALED_NOTE, ""
        o["lookup"]["toast"] = [dict(pt, point=SEALED_NOTE) if pt["point"] in texts else pt
                                for pt in o["lookup"].get("toast") or []]
        o["sealed_findings"] = {"count": len(texts), "until": until.isoformat(), "why": "a namesake's own page"}
        f.write_text(json.dumps(o, indent=2))
        sealed.append(run)
    for l in labels:
        if l["label"] in ("namesake", "cant_tell"):
            l["note"] = "someone else with this name, on their own page" if l["label"] == "namesake" else \
                "a page that names them and nothing else; can't tell whose"
    (PUBLISH / tag / "reviewer-labels.json").write_text(json.dumps(labels, indent=1))
    return sealed


def _cache(name: str) -> Path:
    return SCRATCH / "truth" / name


def main(argv: List[str]) -> int:
    _load_search_key()
    SCRATCH.mkdir(parents=True, exist_ok=True)
    (SCRATCH / "truth").mkdir(exist_ok=True)
    if argv[:2] == ["truth", "figures"]:
        people, blocked = asyncio.run(truth_figures())
        _cache("figures.json").write_text(json.dumps(people, indent=2))
        print(f"blocked: {blocked}")
    elif argv[:2] == ["truth", "academics"]:
        seeds = json.loads((Path(__file__).resolve().parent / "lookup_real_academics.json").read_text())
        people, blocked = asyncio.run(truth_academics(seeds))
        _cache("academics.json").write_text(json.dumps(people, indent=2))
        print(f"blocked: {blocked}")
    elif argv[:2] == ["run", "figures"]:
        _setup_lookup()
        people = json.loads(_cache("figures.json").read_text())
        if len(argv) > 2:
            people = [p for p in people if p["name"] in argv[2:]]
        asyncio.run(run_people(people, FIGURE_VARIANTS, "public-figures"))
    elif argv[:2] == ["run", "academics"]:
        _setup_lookup()
        people = json.loads(_cache("academics.json").read_text())
        asyncio.run(run_people(people, [("strict", {})], "academics"))
    elif argv[:1] == ["mirror"] and len(argv) > 1:
        _setup_lookup()
        print(json.dumps(asyncio.run(run_mirror(Path(argv[1]).expanduser())), indent=2))
    elif argv[:1] == ["unscored"]:
        print(json.dumps(unscored(argv[1]), indent=1))
    elif argv[:1] == ["seal-namesakes"]:
        print(seal_namesakes(argv[1]))
    elif argv[:1] == ["summary"]:
        print(json.dumps(summarize(argv[1]), indent=1))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
