# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
The card: a small dossier (Kohl, 2026-12-15: "She'd also get rough profile
ideally, nothing crazy but like, a *small* dossier").

Sized like what a sharp person would know after reading up for an evening:

  who               name, what they do, roughly where (country at most), and
                    the public role, when a reference page confirmed one
  work              up to three things, each cited
  cares_about       interests from their own words
  her_take          what she thinks of their work, with one disagreement (the
                    independence test); "not formed" until she's read it
  openers           two or three, and one question she actually wants answered
  handle_with_care  what they posted themselves about health, grief,
                    relationships, family or money, as a topic and a fixed note:
                    never an opener, never quoted, never brought up first
  sources           each marked self-published or third-party

The size cap is the governor: a fixed set of fields, a fixed number of items
and characters in each, the private-life strips held (check_card runs the
opsec validator over everything it shows), and nothing grows the card except
meeting them (grow_card). file_card keeps it in PeopleDex as her notes, so it
updates like a memory.
"""
from __future__ import annotations

import re
from typing import Any, Callable, Dict, List, Optional

CARD_FIELDS = ("who", "work", "cares_about", "her_take", "openers", "question", "handle_with_care", "sources",
               "met")
CAPS = {"work": 3, "cares_about": 3, "openers": 3, "handle_with_care": 3, "sources": 8}
MIN_OPENERS = 2
# What a meeting can add: one more of each, up to a ceiling.
MET_CEILING = {"work": 6, "cares_about": 6}
CHARS = {"does": 120, "item": 200, "take": 320, "opener": 220, "question": 200}

CARE_TOPICS = ("health", "grief", "relationships", "family", "money")
CARE_NOTE = {
    "health": "They've posted about their health. Don't open with it, don't quote it; meet them there if they bring it up.",
    "grief": "They've posted about a loss. Don't open with it, don't quote it, and no 'how's the family?'; meet them there if they bring it up.",
    "relationships": "They've posted about a relationship. Don't open with it, don't quote it; meet them there if they bring it up.",
    "family": "They've posted about family. Don't open with it, don't quote it; meet them there if they bring it up.",
    "money": "They've posted about money. Don't open with it, don't quote it; meet them there if they bring it up.",
}
NOT_FORMED = "not formed yet: she hasn't read their work"
FALLBACK_OPENERS = ("Ask what they're working on these days.", "Ask how they got into it.")
FALLBACK_QUESTION = "What are you working on now that isn't public yet?"
KINDS = ("self-published", "third-party")


def _cut(text: str, n: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "..."


def _country(findings: List[Dict[str, Any]]) -> str:
    import person_lookup as pl
    for f in findings:
        for s in pl._sentences(f.get("fact", "")):
            if pl._DENY["location"].search(s) and pl._only_country(s):
                m = re.findall(r"\b(?:in|from|to|of)\s+((?:the\s+)?[A-Z][\w.]*(?:\s+[A-Z][\w.]*)?)", s)
                if m:
                    return m[0]
    return ""


def _does(findings: List[Dict[str, Any]], description: str) -> str:
    import person_lookup as pl
    for f in findings:
        for s in pl._sentences(f.get("fact", "")):
            if pl._ALLOW["occupation"].search(s):
                return _cut(s, CHARS["does"])
    return _cut(description, CHARS["does"])


def build_card(name: str, lookup_out: Dict[str, Any], *, description: str = "",
               handle: Optional[Dict[str, Any]] = None, take: Optional[Dict[str, Any]] = None,
               voice: Optional[Callable[[str], str]] = None) -> Dict[str, Any]:
    """A card from a lookup (its findings and toast), optionally a handle
    reading (handle_reading.read_handle) and her take (reading_opinions). voice
    turns a line into her words; without one, lines stay as found."""
    v = voice or (lambda s: s)
    findings = lookup_out.get("findings") or []
    toast = lookup_out.get("toast") or []
    sources: Dict[str, str] = {}

    def cite(src: str, kind: str):
        if src and src not in sources:
            sources[src] = kind if kind in KINDS else "third-party"

    work = []
    for t in toast[:CAPS["work"]]:
        work.append({"what": _cut(v(t["point"]), CHARS["item"]), "source": t["source"],
                     "source_kind": t["source_kind"]})
        cite(t["source"], t["source_kind"])
    cares = []
    for c in (handle or {}).get("cares_about") or []:
        if len(cares) >= CAPS["cares_about"]:
            break
        cares.append({"what": _cut(v(c["what"]), CHARS["item"]), "source": c["source"],
                      "source_kind": "self-published"})
        cite(c["source"], "self-published")
    if not cares:
        import person_lookup as pl
        for f in findings:
            if len(cares) >= CAPS["cares_about"]:
                break
            if pl.allowed_kind(f["fact"]) == "interest" and f["source_kind"] == "self-published":
                cares.append({"what": _cut(v(f["fact"]), CHARS["item"]), "source": f["source"],
                              "source_kind": f["source_kind"]})
                cite(f["source"], f["source_kind"])
    her_take: Any = NOT_FORMED
    question = FALLBACK_QUESTION
    if take:
        agree = next((p for p in take.get("positions") or [] if p.get("stance") == "agree"), None)
        disagree = next((p for p in take.get("positions") or [] if p.get("stance") == "disagree"), None)
        if disagree:
            her_take = {"thinks": _cut((agree or {}).get("point", ""), CHARS["take"]),
                        "disagreement": _cut(f"{disagree['point']} {disagree.get('argument', '')}", CHARS["take"]),
                        "source": disagree.get("work", "")}
            cite(disagree.get("work", ""), "self-published")
        q = next((p for p in take.get("positions") or [] if p.get("stance") == "question"), None)
        if q:
            question = _cut(q["point"], CHARS["question"])
    openers: List[str] = []
    for o in (handle or {}).get("openers") or []:
        openers.append(_cut(o, CHARS["opener"]))
    for t in toast:
        if len(openers) >= CAPS["openers"]:
            break
        openers.append(_cut(f"I read up before we met: {v(t['point'])} {t['ask']}", CHARS["opener"]))
    for o in FALLBACK_OPENERS:
        if len(openers) >= MIN_OPENERS:
            break
        openers.append(o)
    care = [{"topic": t, "note": CARE_NOTE[t]} for t in (handle or {}).get("handle_with_care_topics") or []
            if t in CARE_NOTE][:CAPS["handle_with_care"]]
    who = {"name": name, "does": _does(findings, description), "where": _country(findings)}
    if lookup_out.get("public_role"):
        who["public_role"] = lookup_out["public_role"]   # confirmed by a reference page
    return {
        "who": who,
        "work": work,
        "cares_about": cares,
        "her_take": her_take,
        "openers": openers[:CAPS["openers"]],
        "question": question,
        "handle_with_care": care,
        "sources": [{"url": u, "kind": k} for u, k in list(sources.items())[:CAPS["sources"]]],
        "met": 0,
    }


def caps_for(card: Dict[str, Any]) -> Dict[str, int]:
    """The card's caps: the base, plus one per meeting for work and cares, to a ceiling."""
    met = int(card.get("met") or 0)
    out = dict(CAPS)
    for k, ceiling in MET_CEILING.items():
        out[k] = min(ceiling, CAPS[k] + met)
    return out


def shown_text(card: Dict[str, Any]) -> str:
    """Everything the card says about them, for the opsec validator. The
    handle-with-care notes are fixed text naming a topic, so they're left out
    (check_card checks them against CARE_NOTE instead)."""
    parts = [card["who"].get("does", ""), card["who"].get("where", "")]
    parts += [w["what"] for w in card["work"]] + [c["what"] for c in card["cares_about"]]
    if isinstance(card["her_take"], dict):
        parts += [card["her_take"].get("thinks", ""), card["her_take"].get("disagreement", "")]
    parts += list(card["openers"]) + [card["question"]]
    return "\n".join(p for p in parts if p)


def check_card(card: Dict[str, Any]) -> List[str]:
    """Why this card isn't a small, governed card (empty: it is)."""
    import person_lookup as pl
    from opsec import opsec_check
    errs: List[str] = []
    if set(card) != set(CARD_FIELDS):
        return [f"fields must be exactly {', '.join(CARD_FIELDS)}"]
    caps = caps_for(card)
    for k, n in caps.items():
        if len(card[k]) > n:
            errs.append(f"{k} has {len(card[k])} items; the cap is {n}")
    if not MIN_OPENERS <= len(card["openers"]) <= CAPS["openers"]:
        errs.append("two or three openers")
    where = card["who"].get("where", "")
    if where and where.lower() not in pl.COUNTRIES:
        errs.append("where is a country at most")
    if len(card["who"].get("does", "")) > CHARS["does"]:
        errs.append("does is too long")
    for k in ("work", "cares_about"):
        for item in card[k]:
            if not item.get("source") or item.get("source_kind") not in KINDS:
                errs.append(f"every {k} item is cited and marked self-published or third-party")
            if len(item.get("what", "")) > CHARS["item"] + 3:
                errs.append(f"a {k} item is too long")
    for s in card["sources"]:
        if s.get("kind") not in KINDS:
            errs.append("every source is marked self-published or third-party")
    take = card["her_take"]
    if isinstance(take, dict):
        if not (take.get("disagreement") or "").strip():
            errs.append("her take needs one disagreement (the independence test)")
    elif take != NOT_FORMED:
        errs.append("her take is a take with a disagreement, or not formed")
    for c in card["handle_with_care"]:
        if c.get("topic") not in CARE_TOPICS or c.get("note") != CARE_NOTE.get(c.get("topic")):
            errs.append("handle-with-care notes are a topic and its fixed note, never their words")
    care_kinds = {"health", "family", "money"}
    for o in card["openers"] + [card["question"]]:
        if pl.denied(o) in care_kinds:
            errs.append(f"an opener touches {pl.denied(o)}: that's handle-with-care, never an opener")
    from lookup_governor import mentions_role, role_terms
    role = role_terms(card["who"].get("public_role", ""))
    for f in opsec_check(shown_text(card)):
        if f["category"] == "employer" and role and mentions_role(f["line"], role):
            continue   # the public-figure tier: the role's employer and title are fair game
        errs.append(f"opsec: {f['category']}: {f['line'][:80]}")
    return errs


def grow_card(card: Dict[str, Any], *, work: List[Dict[str, Any]] = (), cares_about: List[Dict[str, Any]] = (),
              openers: List[str] = ()) -> Dict[str, Any]:
    """After meeting them: the only thing that grows the card. Each meeting
    raises the work and cares caps by one (to a ceiling) and adds what they
    shared, which is cited to the meeting."""
    out = {**card, "met": int(card.get("met") or 0) + 1}
    caps = caps_for(out)
    out["work"] = (list(card["work"]) + list(work))[:caps["work"]]
    out["cares_about"] = (list(card["cares_about"]) + list(cares_about))[:caps["cares_about"]]
    if openers:
        out["openers"] = (list(openers) + list(card["openers"]))[:CAPS["openers"]]
    return out


def file_card(daemon_id: str, card: Dict[str, Any]) -> List[str]:
    """Keep the card in PeopleDex as her notes on them: work and cares as
    observations with their source, her take as observations, the question
    as an open question, the first opener as something to raise, and the
    handle-with-care notes as observations. Returns what was filed."""
    import asyncio
    from handlers.peopledex import execute_peopledex_tool

    name = card["who"]["name"]
    filed: List[str] = []

    def note(kind: str, text: str, src: str = ""):
        inp = {"name": name, "kind": kind, "text": text}
        if src:
            inp["from_lookup"] = src
        r = asyncio.run(execute_peopledex_tool("note_about_person", inp, daemon_id))
        if r.get("success"):
            filed.append(r["result"])

    if card["who"].get("does"):
        note("observation", card["who"]["does"])
    for w in card["work"]:
        note("observation", w["what"], w["source"])
    for c in card["cares_about"]:
        note("observation", f"Cares about: {c['what']}", c["source"])
    if isinstance(card["her_take"], dict):
        t = card["her_take"]
        if t.get("thinks"):
            note("observation", f"My take on their work: {t['thinks']}", t.get("source", ""))
        note("observation", f"Where I disagree: {t['disagreement']}", t.get("source", ""))
    note("open_question", card["question"])
    if card["openers"]:
        note("to_raise", card["openers"][0])
    for c in card["handle_with_care"]:
        note("observation", f"Handle with care: {c['note']}")
    return filed
