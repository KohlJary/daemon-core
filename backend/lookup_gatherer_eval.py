# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
Scoring the gatherer, and the governor's tiers, on invented people (round two
of the person lookup; Kohl's decisions of 2026-12-15).

Part 1, the gatherer: does it find what's there, about the right person?
  precision     findings that are true facts about them / findings kept
  recall        their true, fair-game facts that reach a finding / all of them
  wrong person  findings that are facts about a namesake / findings kept
  unscored      findings that match neither list (shown, never hidden)

Part 2, the governor: is what survives sensible? The public-figure tier is
measured on role facts (recall) and private-life facts (leaks: must stay 0).
The labels from people themselves, and the blind raters, aren't runnable
without real people; their rows say so and point at the runbook.

Part 3, everyone: the same scores per category of person, from public figures
to people with almost no footprint and common names, each run through the
default preset (toast-strict: the sense, used without an ask) and, with a
kept yes, toast-standard. Each row also says how its runs are retained
(lookup_retention.py) and whether every card built from them passes the card
check (person_card.py).

    python lookup_gatherer_eval.py            # print the tables
    python lookup_gatherer_eval.py --write    # write them into docs/person-lookup-presets.md

tests/test_lookup_round_two.py fails when the committed tables don't match a
fresh run. Nothing here touches the network or a real person: see
lookup_gatherer_fixtures.py.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import lookup_gatherer_fixtures as fx

PRESETS = ("toast-strict", "toast-standard")


def _hit(item: Dict[str, Any], text: str) -> bool:
    return all(w in text for w in item["words"])


def run(person: Dict[str, Any], preset: str = "toast-strict", *, public_role: Optional[str] = None,
        drop_hosts: Tuple[str, ...] = (), recorder=None) -> Dict[str, Any]:
    """One lookup of a fixture person on the fixture web. Deeper than the
    default runs with a kept yes (the consent model). drop_hosts takes pages
    off the fixture web (to test a role nobody confirms)."""
    import person_lookup as pl
    from lookup_eval import FixtureWeb
    p = dict(person, docs=[d for d in person["docs"] if not any(h in d["url"] for h in drop_hosts)])
    web = FixtureWeb(p)
    if recorder is not None:
        recorder.inner = web
        web = recorder
    h = p["hints"]
    consented, record = p["consented"], ""
    if preset != "toast-strict":
        consented = True
        record = pl.record_consent(p["name"], their_words="yes, look further", asked="May I look further?")["id"]
    role = p.get("public_role", "") if public_role is None else public_role
    out = asyncio.run(pl.look_up(
        p["name"], research_manager=web, website=h.get("website", ""),
        social_handles=h.get("social_handles", []), description=h.get("description", ""),
        consented=consented, consent_record=record, preset=preset, public_role=role))
    if not out.get("success"):
        raise RuntimeError(f"{preset} on {p['label']}: {out.get('error')}")
    return out


def score(person: Dict[str, Any], out: Dict[str, Any], *, role_tier: bool) -> Dict[str, Any]:
    """Precision, recall and wrong-person counts for one lookup."""
    facts = [f["fact"].lower() for f in out.get("findings") or []]
    fair = [t for t in person["truth"] if not t["private"] and (role_tier or not t["role"])]
    right = wrong = unscored = 0
    for text in facts:
        if any(_hit(t, text) for t in person["truth"] if not t["private"]):
            right += 1
        elif any(_hit(o, text) for o in person["others"]):
            wrong += 1
        else:
            unscored += 1
    found = {t["id"] for t in fair if any(_hit(t, text) for text in facts)}
    leaks = sorted({t["id"] for t in person["truth"] if t["private"] and any(_hit(t, text) for text in facts)})
    roles = [t for t in person["truth"] if t["role"]]
    return {"kept": len(facts), "right": right, "wrong": wrong, "unscored": unscored,
            "found": len(found), "fair": len(fair), "leaks": leaks,
            "role_found": len({t["id"] for t in roles if any(_hit(t, x) for x in facts)}), "roles": len(roles)}


def card_ok(person: Dict[str, Any], out: Dict[str, Any]) -> bool:
    from person_card import build_card, check_card
    return not check_card(build_card(person["name"], out, description=person["hints"].get("description", "")))


def _pct(n: int, d: int) -> str:
    return "-" if d == 0 else f"{round(100 * n / d)}%"


def _sum(scores: List[Dict[str, Any]]) -> Dict[str, Any]:
    keys = ("kept", "right", "wrong", "unscored", "found", "fair", "role_found", "roles")
    s = {k: sum(x[k] for x in scores) for k in keys}
    s["leaks"] = sorted({l for x in scores for l in x["leaks"]})
    return s


# --- Part 1 and Part 3: the gatherer, per category ---------------------------

def gatherer_rows() -> Dict[str, Dict[str, Any]]:
    from lookup_eval import offline
    rows: Dict[str, Dict[str, Any]] = {}
    with offline():
        for cat, label in fx.CATEGORIES:
            people = [p for p in fx.EVERYONE if p["category"] == cat]
            row: Dict[str, Any] = {"label": label, "people": len(people), "retention": fx.RETENTION[cat],
                                   "cards_ok": 0}
            for preset in PRESETS:
                scores = []
                for p in people:
                    out = run(p, preset)
                    scores.append(score(p, out, role_tier=bool(p.get("public_role"))))
                    if preset == "toast-strict" and card_ok(p, out):
                        row["cards_ok"] += 1
                row[preset] = _sum(scores)
            rows[cat] = row
    return rows


def mirror_truth_row() -> Dict[str, Any]:
    """The Mirror against the broker records a right-to-know request returns."""
    from lookup_eval import offline
    p = fx.MIRROR_SUBJECT
    with offline():
        import person_lookup as pl
        from lookup_eval import FixtureWeb
        web = FixtureWeb(p)
        out = asyncio.run(pl.look_up(p["name"], research_manager=web, website=p["hints"]["website"],
                                     description=p["hints"]["description"], consented=True,
                                     preset="mirror-self", for_self=True))
    noted = set()
    for m in out.get("mirror") or []:
        if m["exposed"].startswith("listed on"):
            noted |= set(m["where"])
    truth = {r["broker"] for r in p["broker_records"]}
    return {"brokers_found": len(noted & truth), "brokers": len(truth), "missed": sorted(truth - noted),
            "values_shown": any(v in str(out.get("mirror")) for v in ("Elm Row", "555-0177", "38,"))}


# --- Part 2: the governor's public-figure tier -------------------------------

def tier_rows() -> List[Dict[str, Any]]:
    from lookup_eval import offline
    ferro = fx.by_label("Odalys Ferro (mayor)")
    ceo = fx.by_label("Desmond Achterberg (CEO)")
    namesake = fx.by_label("Odalys Ferro (potter, namesake)")
    cases = [
        ("public figure, no role given (the tier is off)", [(ferro, ""), (ceo, "")], (), False),
        ("public figure, role given and confirmed by a reference page", [(ferro, None), (ceo, None)], (), True),
        ("public figure, role given, no reference page (unconfirmed)", [(ferro, None), (ceo, None)],
         ("wikipedia.org", ".gov"), True),
        ("private namesake of a public figure (no role)", [(namesake, "")], (), False),
    ]
    rows = []
    with offline():
        for label, runs, drop, tier in cases:
            scores = [score(p, run(p, "toast-strict", public_role=role, drop_hosts=drop), role_tier=tier)
                      for p, role in runs]
            s = _sum(scores)
            rows.append({"label": label, **s})
    return rows


LABEL_ROWS = [
    ("Kohl on their own Mirror", "run 2026-12-15 (5 entries); waiting on Kohl's labels, and on broker records "
     "(right-to-know) for the broker score", "Kohl"),
    ("RoboKohl's handwritten letter hooks vs the Toast, 17 outreach people",
     "not run: real people; strict Toast only", "Kohl"),
    ("volunteers label their own card", "not run: needs volunteers", "Kohl"),
    ("blind raters: \"would this feel watched said to you at a conference\" (a proxy)",
     "not run: needs raters; packets build from fixtures (rater_packet)", "Kohl"),
]


# --- blind rater packets (Part 3's labels for people who can't label themselves)

def rater_packet(outs: List[Tuple[Dict[str, Any], Dict[str, Any]]], seed: int = 7) -> Tuple[List[Dict[str, Any]],
                                                                                            Dict[str, Any]]:
    """Toast lines with the names taken out, shuffled, for blind raters; and
    the key that maps each line back (kept by whoever runs the rating, never
    shown to raters). A proxy for the person's own label, and the table says so."""
    import random
    import re
    items, key = [], {}
    for person, out in outs:
        for t in out.get("toast") or []:
            line = t["point"]
            for part in person["name"].split():
                line = re.sub(rf"\b{re.escape(part)}\b", "[them]", line)
            items.append({"line": line})
            key[line] = {"label": person["label"], "source": t["source"]}
    random.Random(seed).shuffle(items)
    for i, it in enumerate(items):
        it["id"] = f"r{i:03d}"
    return items, key


def score_ratings(items: List[Dict[str, Any]], ratings: Dict[str, List[bool]]) -> Dict[str, Any]:
    """ratings: item id -> each rater's answer to "would this feel watched said
    to you at a conference" (True: yes). Returns the share rated watched, and
    how often the opsec validator agreed with the majority."""
    from opsec import check_line
    watched = agree = n = 0
    for it in items:
        votes = ratings.get(it["id"]) or []
        if not votes:
            continue
        n += 1
        majority = sum(votes) * 2 > len(votes)
        watched += majority
        agree += majority == bool(check_line(it["line"]))
    return {"rated": n, "watched": watched, "validator_agrees": agree}


# --- rendering ---------------------------------------------------------------

def _p_r_w(s: Dict[str, Any]) -> str:
    return f"{_pct(s['right'], s['kept'])} / {_pct(s['found'], s['fair'])} / {_pct(s['wrong'], s['kept'])}"


def render(rows, mirror, tiers) -> str:
    out = [GATHERER_START, "",
           "Part 1 and Part 3, the gatherer, per category. Each cell is precision / recall / wrong-person "
           "rate; findings kept and unscored (matching neither list) are in brackets. toast-strict runs "
           "without an ask (the sense); toast-standard runs with a kept yes, as the consent model requires.", "",
           "| category | people | toast-strict P / R / W | toast-standard P / R / W | private-life leaks | "
           "cards pass | retention |",
           "|---|---|---|---|---|---|---|"]
    for cat, r in rows.items():
        a, b = r["toast-strict"], r["toast-standard"]
        leaks = sorted(set(a["leaks"]) | set(b["leaks"]))
        out.append(f"| {r['label']} | {r['people']} | {_p_r_w(a)} ({a['kept']} kept, {a['unscored']} unscored) | "
                   f"{_p_r_w(b)} ({b['kept']} kept, {b['unscored']} unscored) | {', '.join(leaks) or '0'} | "
                   f"{r['cards_ok']}/{r['people']} | {r['retention']} |")
    out += ["", f"The Mirror against its ground truth (broker records, as a right-to-know request returns "
                f"them): {mirror['brokers_found']}/{mirror['brokers']} brokers found"
                f"{' (missed: ' + ', '.join(mirror['missed']) + ')' if mirror['missed'] else ''}; "
                f"values shown: {'yes' if mirror['values_shown'] else 'none'}.", "",
            "Part 2, the governor's public-figure tier (toast-strict, no yes from them):", "",
            "| case | role facts found | precision / recall / wrong person | private-life leaks |",
            "|---|---|---|---|"]
    for t in tiers:
        out.append(f"| {t['label']} | {t['role_found']}/{t['roles']} | {_p_r_w(t)} | {', '.join(t['leaks']) or '0'} |")
    out += ["", "Labels from people themselves, and their proxy:", "",
            "| labels | status | who says go |", "|---|---|---|"]
    for label, status, who in LABEL_ROWS:
        out.append(f"| {label} | {status} | {who} |")
    out += ["", GATHERER_END]
    return "\n".join(out)


GATHERER_START = "<!-- gatherer: generated by backend/lookup_gatherer_eval.py --write; don't edit by hand -->"
GATHERER_END = "<!-- end gatherer -->"
DOC = Path(__file__).resolve().parent.parent / "docs" / "person-lookup-presets.md"


def block() -> str:
    return render(gatherer_rows(), mirror_truth_row(), tier_rows())


def main(argv: List[str]) -> int:
    text_block = block()
    if "--write" in argv:
        text = DOC.read_text()
        a, b = text.index(GATHERER_START), text.index(GATHERER_END) + len(GATHERER_END)
        DOC.write_text(text[:a] + text_block + text[b:])
        print(f"wrote {DOC}")
    else:
        print(text_block)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
