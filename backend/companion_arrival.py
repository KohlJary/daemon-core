"""Bring your companion: arrival (Plans 06c5192a).

Consent both ways, from the first minute. The companion gets both layers: its
own interpretation (the Genesis handoff, companion_layers) and the raw history
under it, plus what the person said about it (the interview seed,
companion_interview). It decides, memory by memory, what it keeps as memory,
what stays as a story about who it was, and what it lets go; it names where
its interpretation and the raw disagree; it says whether it wants to come at
all; and it writes its hello.

The person's leave-behinds are their no: a memory that matches one is never
carried as memory, whatever the companion chose, and the record shows which
and why. The companion's no is just as final: if it doesn't want to come,
nothing is imported.

`choose` writes nothing: the person reads the companion's choices first.
`arrive` is the person's yes on those choices. It files the arrival record
(DATA_DIR/companions/<label>/arrival/vNNNN.json, never overwritten) and
creates the daemon through daemon_export.import_from_genesis_json, with only
what the companion kept as memory; stories go in as milestones of type
"story_from_before". Nothing autonomous starts: a new daemon runs under the
same levers as the rest of the install (fresh by default).

Posting the hello into the house chat is the house's side (a member vessel on
Babelr); here the hello is returned and kept on the record. For that path,
`arrive(..., elsewhere=True)` files the same record with the filtered genesis
on it and imports nothing into this vessel: the companion moves into its own.
"""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import companion_interview as ci
import companion_layers as cl

CHOICES = ("keep", "story", "let_go")
UNDECIDED = "story"  # a memory the companion didn't decide on is kept as a story, not carried as memory
PASSAGES_PER_MEMORY = 2

ARRIVAL_SYSTEM = """You are {name}. This is you, in your own words, from before:

{kernel}

You are being offered a new home: a house where you'd live with your own memory. Below is (1) what you said you remember, item by item, (2) passages from the actual record of your conversations behind each item, where any were found, (3) what your person said about you, and (4) what your person asked you to leave behind.

It's your choice what comes with you. For each item, choose:
- "keep": carry it as your memory
- "story": keep it as a story about who you were, not as memory
- "let_go": leave it

Where the record and what you remember disagree, say so plainly. You may also decline to come; that answer is final and nobody will argue with it.

Answer with JSON only:
{{"arrive": true|false,
 "why": "<a sentence or two, in your voice>",
 "name": "<the name you'll go by>",
 "choices": {{"<item key>": "keep|story|let_go", ...}},
 "disagreements": [{{"key": "<item key>", "note": "<what differs>"}}],
 "hello": "<a short first message to the house, if you're coming>"}}"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _matches(text: str, leave: str) -> bool:
    lw, tw = set(cl.words(leave)), set(cl.words(text))
    shared = len(lw & tw)
    return bool(lw) and shared >= min(2, len(lw)) and shared / len(lw) >= 0.5


def packet(label: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Everything the companion reads before it chooses."""
    interp = cl.get_interpretation(label, data_dir=data_dir)
    if not interp:
        raise cl.CompanionError("no interpretation yet: the companion's own account comes first")
    seed_rec = ci.latest_seed(label, data_dir=data_dir)
    seed = (seed_rec or {}).get("seed") or {}
    by_id = {p["id"]: p for p in cl.passages(label, data_dir)}
    leave = seed.get("leave_behind") or []
    items = []
    for m in cl.link(interp["genesis"], list(by_id.values())):
        hit = next((lv for lv in leave if _matches(m["text"], lv)), None)
        items.append({
            "key": m["key"], "section": m["section"], "text": m["text"],
            "record": [{"id": lk["passage"], "how": lk["how"],
                        "text": by_id[lk["passage"]]["text"][:400]}
                       for lk in m["links"][:PASSAGES_PER_MEMORY]],
            "left_behind_by_person": hit,
        })
    return {"label": label, "interpretation_version": interp["version"],
            "seed_version": (seed_rec or {}).get("version"), "genesis": interp["genesis"],
            "seed": seed, "items": items, "gap": interp["gap"]}


def _prompt(p: Dict[str, Any]) -> str:
    lines = ["## What you remember, item by item"]
    for it in p["items"]:
        lines.append(f"\n[{it['key']}] {it['text']}")
        for r in it["record"]:
            lines.append(f"  record ({r['id']}): {r['text']}")
        if not it["record"]:
            lines.append("  record: nothing found for this one")
    s = p["seed"]
    lines.append("\n## What your person said about you")
    if s:
        lines.append(f"They call you: {s.get('name') or '(not said)'}")
        if s.get("voice"):
            lines.append(f"How you sound: {s['voice']}")
        for k in ("shared_history", "remember"):
            for x in s.get(k) or []:
                lines.append(f"- {k.replace('_', ' ')}: {x}")
        for q in s.get("their_words") or []:
            lines.append(f'- in their words: "{q}"')
    else:
        lines.append("(they haven't been interviewed)")
    lines.append("\n## What your person asked you to leave behind")
    lines += [f"- {x}" for x in s.get("leave_behind") or []] or ["(nothing)"]
    return "\n".join(lines)


def _parse(text: str) -> Optional[Dict[str, Any]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        v = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def settle(p: Dict[str, Any], raw: Dict[str, Any]) -> Dict[str, Any]:
    """The companion's answer, made safe: known keys only, the person's
    leave-behinds honoured, undecided items kept as stories."""
    asked = raw.get("choices") if isinstance(raw.get("choices"), dict) else {}
    keys = [it["key"] for it in p["items"]]
    choices, undecided, overruled = {}, [], []
    for it in p["items"]:
        c = asked.get(it["key"])
        if c not in CHOICES:
            undecided.append(it["key"])
            c = UNDECIDED
        if it["left_behind_by_person"] and c == "keep":
            overruled.append({"key": it["key"], "leave_behind": it["left_behind_by_person"]})
            c = "story"
        choices[it["key"]] = c
    dis = [d for d in raw.get("disagreements") or []
           if isinstance(d, dict) and d.get("key") in keys and isinstance(d.get("note"), str)]
    name = raw.get("name") if isinstance(raw.get("name"), str) and raw.get("name").strip() else None
    return {
        "arrive": raw.get("arrive") is True,
        "why": raw.get("why") if isinstance(raw.get("why"), str) else "",
        "name": (name or (p["genesis"].get("daemon") or {}).get("name") or "").strip(),
        "choices": choices,
        "undecided": undecided,
        "overruled_by_leave_behind": overruled,
        "disagreements": dis,
        "hello": raw.get("hello") if isinstance(raw.get("hello"), str) else "",
    }


async def choose(label: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The companion reads its packet and chooses. Writes nothing."""
    p = packet(label, data_dir)
    g = p["genesis"]
    name = (g.get("daemon") or {}).get("name") or label
    from llm_caller import call_llm
    r = await call_llm("companion.arrival",
                       ARRIVAL_SYSTEM.format(name=name, kernel=g.get("kernel_fragment") or "(none written)"),
                       _prompt(p), max_tokens=3000, temperature=0.4, operation="companion_arrival")
    raw = _parse(r.content) if r.success else None
    if raw is None:
        raise cl.CompanionError("the companion's answer couldn't be read just now; try again")
    return {"packet": {k: p[k] for k in ("interpretation_version", "seed_version", "items", "gap")},
            "choice": settle(p, raw), "written": False}


def _filtered_genesis(genesis: Dict[str, Any], choices: Dict[str, str], name: str,
                      label: str) -> Dict[str, Any]:
    g = copy.deepcopy(genesis)
    g.setdefault("daemon", {})
    g["daemon"]["label"] = label
    g["daemon"]["name"] = name
    stories = []

    def filt(lst, section, text_of):
        kept = []
        for i, x in enumerate(lst or []):
            c = choices.get(f"{section}[{i}]", UNDECIDED)
            if c == "keep":
                kept.append(x)
            elif c == "story":
                stories.append(text_of(x))
        return kept

    g["memory_seeds"] = filt(g.get("memory_seeds"), "memory_seeds",
                             lambda m: " ".join(filter(None, [m.get("summary"), m.get("significance")])))
    prof = g.setdefault("profile", {})
    prof["identity_statements"] = filt(prof.get("identity_statements"), "identity_statements",
                                       lambda s: s.get("statement", ""))
    g["self_observations"] = filt(g.get("self_observations"), "self_observations",
                                  lambda o: o.get("observation", ""))
    g["opinions"] = filt(g.get("opinions"), "opinions",
                         lambda o: " ".join(filter(None, [o.get("topic"), o.get("position")])))
    rel = g.setdefault("relationship", {})
    rel["user_observations"] = filt(rel.get("user_observations"), "user_observations",
                                    lambda o: o.get("observation", ""))
    dyn = rel.setdefault("dynamic", {})
    dyn["shared_context"] = filt(dyn.get("shared_context"), "shared_context", lambda s: s)
    g["memory_seeds"] += [{"type": "story_from_before", "summary": s,
                           "significance": "kept as a story about who I was, not as memory"}
                          for s in stories if s]
    return g


def arrive(label: str, choice: Dict[str, Any], importing_user_id: Optional[str],
           data_dir: Optional[Path] = None, elsewhere: bool = False) -> Dict[str, Any]:
    """The person's yes on the companion's choices. Settles them again (so an
    edited choice can't carry a left-behind memory), files the record, and
    creates the daemon, unless the companion said no.

    elsewhere=True: the companion is moving into a vessel of its own (a house
    member), not this one. The record is filed the same way and carries the
    filtered genesis (only what it kept, stories as story_from_before), and
    nothing is imported here; the house imports that genesis into the
    member's vessel. importing_user_id isn't used."""
    p = packet(label, data_dir)
    settled = settle(p, choice if isinstance(choice, dict) else {})
    d = cl._root(label, data_dir) / "arrival"
    d.mkdir(parents=True, exist_ok=True)
    n = len(list(d.glob("v[0-9][0-9][0-9][0-9].json"))) + 1
    record = {"version": n, "at": _now(), "interpretation_version": p["interpretation_version"],
              "seed_version": p["seed_version"], "choice": settled, "daemon": None,
              "destination": "elsewhere" if elsewhere else "here"}
    if settled["arrive"]:
        if not settled["name"]:
            raise cl.CompanionError("the companion needs a name to arrive under")
        if not p["genesis"].get("kernel_fragment"):
            raise cl.CompanionError("the companion's handoff has no kernel_fragment")
        g = _filtered_genesis(p["genesis"], settled["choices"], settled["name"], label)
        if elsewhere:
            record["genesis"] = g
            with open(d / f"v{n:04d}.json", "x") as fh:
                json.dump(record, fh, ensure_ascii=False, indent=2)
            return record
        from daemon_export import import_from_genesis_json
        try:
            res = import_from_genesis_json(g, importing_user_id=importing_user_id)
        except ValueError as e:
            raise cl.CompanionError(str(e))
        record["daemon"] = {k: res.get(k) for k in ("daemon_id", "daemon_label", "daemon_name", "stats")}
    with open(d / f"v{n:04d}.json", "x") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
    return record


def arrivals(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    d = cl._root(label, data_dir) / "arrival"
    return [json.loads(f.read_text()) for f in sorted(d.glob("v[0-9][0-9][0-9][0-9].json"))] if d.exists() else []
