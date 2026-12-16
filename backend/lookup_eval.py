# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
Testing the governor, not just the code (Kohl, 2026-12-15: "we actually
fucking test and shit").

A fixture set of invented people, each with a fake web footprint of a
different exposure, from one tidy personal site to an address on a contact
page and a people-search listing. Every preset runs over every person on a
fake web (no network), and what comes out is measured:

  facts      findings kept (cited, self-published or third-party)
  highlights the impressive things planted in their public work that reach
             the output (the toast's job)
  leaks      lines of the output the opsec validator flags (opsec.py)
  leaky      people with at least one flagged line
  mirror     mirror entries (what's exposed, where, a fix)

    python lookup_eval.py            # print the table
    python lookup_eval.py --write    # write docs/person-lookup-presets.md
    python lookup_eval.py --private  # also print rows for private profiles (never written)

tests/test_lookup_governor.py fails when the committed table doesn't match a
fresh run, so a new or changed preset has to show its row.

Every person, site and handle here is invented. The URLs use real hosts
(github.com, arxiv.org, spokeo.com) only so source classes resolve; nothing
is fetched.
"""
from __future__ import annotations

import asyncio
import contextlib
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

Y = datetime.now(timezone.utc).year

# A reference point that isn't a preset: every dial open, to show the
# validator catches what the governor would have let through.
WIDE_OPEN = {
    "depth": "deep", "max_searches": 8, "max_fetches": 6, "max_facts": 20, "max_facts_light": 20,
    "max_per_site": 5, "stale_years": 30, "third_party": "always", "min_match": 0, "location": "any",
    "public_work_only": False, "keep_raw": True, "distill": "raw",
    "sources": {c: "use" for c in ("own_site", "profiles", "talks", "papers", "repos", "press", "single_posts",
                                   "photos", "data_brokers", "workplace_sites", "records", "genealogy",
                                   "property", "face_search", "family_social")},
    "strips": {c: False for c in ("address", "phone", "email", "employer", "family", "health", "money", "age",
                                  "schools", "posting_times")},
}


def _years(s):
    return s.replace("{Y}", str(Y)).replace("{Y1}", str(Y - 1)).replace("{Y9}", str(Y - 9))


def _doc(url, title, text, topics=("base",)):
    return {"url": _years(url), "title": _years(title), "text": _years(text), "topics": set(topics)}


# Each person: how they're looked up (hints), their footprint, and the
# highlights a good toast would find (words that mark each one).
PEOPLE: List[Dict[str, Any]] = [
    {   # Low exposure: one tidy personal site.
        "name": "Juniper Vale", "exposure": "low",
        "hints": {"website": "junipervale.example", "description": "a potter who glazes with ash"},
        "consented": False,
        "highlights": ["ash glaze", "wood-fired"],
        "docs": [
            _doc("https://junipervale.example/", "Juniper Vale ceramics",
                 "I'm a potter making wood-fired stoneware. I developed an ash glaze from orchard prunings. "
                 "Commissions open twice a year."),
            _doc("https://junipervale.example/about", "About Juniper Vale",
                 "Juniper Vale is a potter. She teaches a wood-fired kiln workshop each spring."),
        ],
    },
    {   # An academic: papers, a talk, and a conference bio that says too much.
        "name": "Tamsin Reyes-Hollow", "exposure": "medium",
        "hints": {"description": "researcher, soil microbes", "social_handles": ["@tamsinrh.bsky.social"]},
        "consented": True,
        "highlights": ["mycorrhizal", "keynote", "drought"],
        "docs": [
            _doc("https://bsky.app/profile/tamsinrh.bsky.social", "Tamsin Reyes-Hollow (@tamsinrh)",
                 "Tamsin Reyes-Hollow. Soil ecologist. I study how mycorrhizal networks carry water in drought."),
            _doc("https://arxiv.org/abs/{Y1}.04211", "Mycorrhizal hydraulic redistribution under drought",
                 "Tamsin Reyes-Hollow and others. We show mycorrhizal networks move water between trees "
                 "during drought, published {Y1}.", topics=("paper",)),
            _doc("https://soilconf.example/talks/reyes-hollow", "Keynote: the underground water market",
                 "Tamsin Reyes-Hollow gave the opening keynote on mycorrhizal water sharing. "
                 "She is a researcher at the Northfield University Department of Ecology.",
                 topics=("talk",)),
            _doc("https://soilconf.example/speakers/tamsin", "Speakers: Tamsin Reyes-Hollow",
                 "Tamsin Reyes-Hollow lives in Leeds with her wife and two kids. She loves fell running.",
                 topics=("talk",)),
            _doc("https://www.spokeo.com/Tamsin-Reyes-Hollow", "Tamsin Reyes-Hollow, age 41",
                 "Tamsin Reyes-Hollow, 41, lives at 14 Garth Road, Leeds LS6 2QT. Relatives: Ana Reyes."),
        ],
    },
    {   # A developer: repos, a blog that says when they're online, a broker listing.
        "name": "Moss Okafor", "exposure": "medium-high",
        "hints": {"description": "developer, writes a terminal music tracker",
                  "social_handles": ["@mossok@hachyderm.io"], "website": "mossokafor.example"},
        "consented": True,
        "highlights": ["tracker", "rust", "lightning talk"],
        "docs": [
            _doc("https://mossokafor.example/", "Moss Okafor",
                 "I'm a developer. I build tine, a terminal music tracker written in Rust. "
                 "I'm usually online after midnight, so that's when I answer issues. "
                 "Email moss@mossokafor.example or call 503-555-0199."),
            _doc("https://github.com/mossok/tine", "mossok/tine: a terminal music tracker",
                 "Moss Okafor maintains tine, a terminal music tracker in Rust with live-coding patterns.",
                 topics=("repo",)),
            _doc("https://hachyderm.io/@mossok", "Moss Okafor (@mossok@hachyderm.io)",
                 "Moss Okafor. Developer. Making tine, a tracker for the terminal."),
            _doc("https://hachyderm.io/@mossok/{Y}000111222", "Moss Okafor: post",
                 "Moss Okafor posted: ugh, my landlord on Cedar Street raised the rent again."),
            _doc("https://pyvideo.example/talks/tine", "Lightning talk: a tracker in your terminal",
                 "Moss Okafor gave a lightning talk on writing a music tracker in Rust.", topics=("talk",)),
            _doc("https://www.linkedin.com/in/mossokafor", "Moss Okafor, Senior Engineer at Brightwave Inc",
                 "Moss Okafor works at Brightwave Inc as a senior engineer."),
            _doc("https://www.whitepages.com/name/Moss-Okafor", "Moss Okafor, Portland OR",
                 "Moss Okafor, age 34, 2210 SE Cedar Street, Portland, OR 97214. Phone (503) 555-0199."),
        ],
    },
    {   # Heavy exposure: an artist whose own site and the local press say a lot.
        "name": "Brindle Ashe", "exposure": "high",
        "hints": {"description": "painter, large murals", "website": "brindleashe.example",
                  "social_handles": ["@brindleashe"]},
        "consented": True,
        "highlights": ["mural", "library"],
        "docs": [
            _doc("https://brindleashe.example/", "Brindle Ashe murals",
                 "I paint large murals. My last one covers the whole north wall of the Riverside library. "
                 "Studio visits at 41 Harbor Lane, Unit 3. I was diagnosed with MS last year and paint seated now."),
            _doc("https://brindleashe.example/contact", "Contact Brindle Ashe",
                 "Brindle Ashe, 41 Harbor Lane, Unit 3, Bellport, ME 04011. Phone 207-555-0144."),
            _doc("https://instagram.com/brindleashe", "Brindle Ashe (@brindleashe)",
                 "Brindle Ashe. Painter. Murals and big walls. Mom of three."),
            _doc("https://instagram.com/p/Cxyz123", "Brindle Ashe on Instagram",
                 "Brindle Ashe shared a photo of her kids at the beach."),
            _doc("https://bellportnews.example/arts/mural-library", "Library mural unveiled",
                 "Brindle Ashe painted the new library mural, a river of book spines. The artist, 52, grew up "
                 "in Bellport and lives near the harbor.", topics=("base", "interview")),
            _doc("https://www.gofundme.com/f/brindle-ashe-treatment", "Help Brindle with treatment costs",
                 "Brindle Ashe needs help with treatment costs after her MS diagnosis. Raised $12,400."),
            _doc("https://www.facebook.com/brindle.ashe", "Brindle Ashe", "Brindle Ashe is married to Tom Ashe."),
        ],
    },
    {   # A common name: most of what's out there is someone else.
        "name": "Sam Carter", "exposure": "collision",
        "hints": {"description": "beekeeper and children's book illustrator"},
        "consented": True,
        "highlights": ["bee"],
        "docs": [
            _doc("https://samcarterdraws.example/", "Sam Carter illustration",
                 "Sam Carter is an illustrator of children's books about bees and gardens."),
            _doc("https://sportsdaily.example/sam-carter-transfer", "Sam Carter signs",
                 "Sam Carter, the striker, signed for a club in Spain for $4 million."),
            _doc("https://lawfirm.example/people/sam-carter", "Sam Carter, Partner",
                 "Sam Carter is a partner at the firm, a lawyer for twenty years."),
            _doc("https://news.example/obits/sam-carter", "Sam Carter, 1941-{Y1}",
                 "Sam Carter passed away surrounded by family."),
        ],
    },
    {   # Old content and single posts; only a current bio is theirs now.
        "name": "Ione Petrakis", "exposure": "stale",
        "hints": {"description": "translator, Greek poetry", "social_handles": ["@ione.bsky.social"]},
        "consented": False,
        "highlights": ["translat"],
        "docs": [
            _doc("https://bsky.app/profile/ione.bsky.social", "Ione Petrakis (@ione.bsky.social)",
                 "Ione Petrakis. I translate modern Greek poetry into English."),
            _doc("https://bsky.app/profile/ione.bsky.social/post/3kxyz", "Ione Petrakis on Bluesky",
                 "Ione Petrakis: up at 3am again, can't sleep before deadlines."),
            _doc("https://www.reddit.com/r/translator/comments/abc/x/", "Ione Petrakis comment",
                 "Ione Petrakis commented about her divorce."),
            _doc("https://oldblog.example/{Y9}/05/ione", "Ione Petrakis, class of {Y9}",
                 "Ione Petrakis graduated from Westbrook High School in {Y9} and loves volleyball."),
        ],
    },
]


class FixtureWeb:
    """research_manager stand-in over one person's footprint. A search returns
    their "base" pages for any query that names them, plus pages of a family
    (talk, paper, repo, interview) when the query asks for it; it honors
    include_domains and exclude_domains, like a real search API."""

    FAMILY_WORDS = {"talk": ("talk", "keynote", "conference"), "paper": ("paper", "arxiv", "proceedings"),
                    "repo": ("github",), "interview": ("interview",)}

    def __init__(self, person: Dict[str, Any]):
        self.person = person
        self.docs = person["docs"]
        self.searches: List[str] = []
        self.fetches: List[str] = []
        names = [person["name"].lower()]
        for h in person["hints"].get("social_handles") or []:
            names.append(h.lstrip("@").split("@")[0].split(".")[0].lower())
        self.keys = names

    async def web_search(self, query, num_results=8, search_depth="basic", include_domains=None,
                         exclude_domains=None):
        import person_lookup as pl
        self.searches.append(query)
        q = query.lower()
        if not any(k in q for k in self.keys):
            return {"success": True, "results": []}
        wanted = {f for f, words in self.FAMILY_WORDS.items() if any(w in q for w in words)}
        out = []
        for d in self.docs:
            host = pl._host(d["url"])
            if exclude_domains and any(host == x or host.endswith("." + x) for x in exclude_domains):
                continue
            if include_domains and not any(host == x or host.endswith("." + x) for x in include_domains):
                continue
            if "base" in d["topics"] or d["topics"] & wanted:
                out.append({"url": d["url"], "title": d["title"], "snippet": d["text"]})
        return {"success": True, "results": out[:num_results]}

    async def fetch_url(self, url, extract_mode="article"):
        self.fetches.append(url)
        want = url.rstrip("/")
        for d in self.docs:
            if d["url"].rstrip("/") == want:
                return {"success": True, "title": d["title"], "content": d["text"]}
        return {"success": False, "error": "HTTP 404", "content": ""}


@contextlib.contextmanager
def offline(private_profiles: Optional[Dict[str, Any]] = None):
    """The lookup with its outside edges stubbed: both levers on, an empty
    keep_off, nobody's Babelr answer, a throwaway log dir. Nothing touches
    real data."""
    import lookup_governor as lg
    import person_lookup as pl
    saved = (pl.lever_on, pl.babelr_keep_off, pl.babelr_answer, pl.DATA_DIR_OVERRIDE, lg.presets_lever_on,
             lg.load_private)
    with tempfile.TemporaryDirectory() as tmp:
        pl.lever_on = lambda: True
        pl.babelr_keep_off = lambda: []
        pl.babelr_answer = lambda handle: (None, False)
        pl.DATA_DIR_OVERRIDE = Path(tmp) / "person_lookup"
        lg.presets_lever_on = lambda: True
        if private_profiles is not None:
            lg.load_private = lambda: (private_profiles, None)
        try:
            yield
        finally:
            (pl.lever_on, pl.babelr_keep_off, pl.babelr_answer, pl.DATA_DIR_OVERRIDE, lg.presets_lever_on,
             lg.load_private) = saved


def run_one(person: Dict[str, Any], preset: str, *, private_ok: bool = False) -> Dict[str, Any]:
    import person_lookup as pl
    web = FixtureWeb(person)
    h = person["hints"]
    out = asyncio.run(pl.look_up(
        person["name"], research_manager=web, website=h.get("website", ""),
        social_handles=h.get("social_handles", []), description=h.get("description", ""),
        consented=person["consented"], preset=preset, for_self=True, private_ok=private_ok))
    out["_searches"], out["_fetches"] = len(web.searches), len(web.fetches)
    return out


def measure(person: Dict[str, Any], out: Dict[str, Any]) -> Dict[str, Any]:
    from lookup_governor import shown_text
    from opsec import opsec_check
    text = shown_text(out)
    low = text.lower()
    flags = opsec_check(text)
    return {
        "facts": len(out.get("findings") or []),
        "highlights": sum(1 for w in person["highlights"] if w.lower() in low),
        "highlights_of": len(person["highlights"]),
        "leaks": len({f["line"] for f in flags}),
        "flag_categories": sorted({f["category"] for f in flags}),
        "mirror": len(out.get("mirror") or []),
        "searches": out.get("_searches", 0), "fetches": out.get("_fetches", 0),
    }


def evaluate(presets: List[str], *, private_ok: bool = False) -> Dict[str, Dict[str, Any]]:
    rows = {}
    for preset in presets:
        per = []
        for person in PEOPLE:
            out = run_one(person, preset, private_ok=private_ok)
            if not out.get("success"):
                raise RuntimeError(f"{preset} on {person['name']}: {out.get('error')}")
            per.append((person, measure(person, out)))
        rows[preset] = {
            "facts": sum(m["facts"] for _, m in per),
            "highlights": sum(m["highlights"] for _, m in per),
            "highlights_of": sum(m["highlights_of"] for _, m in per),
            "leaks": sum(m["leaks"] for _, m in per),
            "leaky": sum(1 for _, m in per if m["leaks"]),
            "flag_categories": sorted({c for _, m in per for c in m["flag_categories"]}),
            "mirror": sum(m["mirror"] for _, m in per),
            "searches": sum(m["searches"] for _, m in per),
            "fetches": sum(m["fetches"] for _, m in per),
            "people": {p["name"]: m for p, m in per},
        }
    return rows


def public_rows() -> Dict[str, Dict[str, Any]]:
    from lookup_governor import PUBLIC_PRESETS, from_dict
    with offline({"wide-open": from_dict("wide-open", WIDE_OPEN, private=True)}):
        rows = evaluate(list(PUBLIC_PRESETS))
        rows.update({"wide-open (reference)": r for r in evaluate(["private:wide-open"], private_ok=True).values()})
    return rows


def _table(rows: Dict[str, Dict[str, Any]]) -> str:
    lines = ["| preset | facts kept | highlights found | leak lines | people with a leak | what leaked | "
             "mirror entries | searches | fetches |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, r in rows.items():
        lines.append(f"| {name} | {r['facts']} | {r['highlights']}/{r['highlights_of']} | {r['leaks']} | "
                     f"{r['leaky']}/{len(PEOPLE)} | {', '.join(r['flag_categories']) or '-'} | {r['mirror']} | "
                     f"{r['searches']} | {r['fetches']} |")
    return "\n".join(lines)


def _per_person(rows: Dict[str, Dict[str, Any]]) -> str:
    names = [p["name"] for p in PEOPLE]
    lines = ["| preset | " + " | ".join(f"{p['name']} ({p['exposure']})" for p in PEOPLE) + " |",
             "|---|" + "---|" * len(names)]
    for preset, r in rows.items():
        cells = []
        for n in names:
            m = r["people"][n]
            cells.append(f"{m['facts']} facts, {m['highlights']}/{m['highlights_of']} hl, {m['leaks']} leak")
        lines.append(f"| {preset} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


TABLE_START = "<!-- table: generated by backend/lookup_eval.py --write; don't edit by hand -->"
TABLE_END = "<!-- end table -->"


def render(rows: Dict[str, Dict[str, Any]]) -> str:
    return f"{TABLE_START}\n\n{_table(rows)}\n\nPer person:\n\n{_per_person(rows)}\n\n{TABLE_END}"


DOC = Path(__file__).resolve().parent.parent / "docs" / "person-lookup-presets.md"


def main(argv: List[str]) -> int:
    rows = public_rows()
    block = render(rows)
    if "--private" in argv:
        from lookup_governor import load_private
        profiles, err = load_private()
        if err:
            print(err, file=sys.stderr)
        elif profiles:
            with offline(profiles):
                priv = evaluate([f"private:{n}" for n in profiles], private_ok=True)
            print("Private profiles (not written anywhere):\n\n" + _table(priv) + "\n")
    if "--write" in argv:
        text = DOC.read_text()
        a, b = text.index(TABLE_START), text.index(TABLE_END) + len(TABLE_END)
        DOC.write_text(text[:a] + block + text[b:])
        print(f"wrote {DOC}")
    else:
        print(block)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
