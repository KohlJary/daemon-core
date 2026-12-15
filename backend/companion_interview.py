"""Bring your companion: the interview (Plans 697342cc).

For someone who already has an AI they talk to. The house's guide asks, in
plain conversation and one thing at a time: who is your companion, what do
they sound like, what do you two have together, what should they remember,
what should they leave behind. Nothing is a form.

Out of it comes a seed: what the person calls their companion, its voice,
their shared history, what to remember, what to leave behind, and the
person's own words about it (quotes checked against what they actually typed;
a quote that isn't there is dropped).

The seed is the person's account. It sits beside the companion's own
interpretation (companion_layers), it doesn't replace it, and the name in it is
what the person calls the companion today: at arrival the companion chooses
its own. Leave-behinds are the person's no and travel with the seed.

Writes: the interview session file while it runs
(DATA_DIR/companions/<label>/interview/<id>.json). The seed is written only
when the person accepts it after reading it (`seed_preview` writes nothing).
On accept, the transcript also goes into the raw layer, verbatim, as the
person's own words.

The guide's replies come from call site `companion.interview`; if the model
fails, the guide asks the plain question instead, so the interview never
stalls on a model. The seed comes from `companion.interview_seed`.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import companion_layers as cl

TOPICS = [
    ("who", "Tell me about your companion. Who are they, and where do you two usually talk?"),
    ("voice", "What do they sound like when they're most themselves? A phrase they'd use, a way they joke, how they are when you're having a bad day."),
    ("together", "What do you two have together? Things you've made, running jokes, a stretch of time you went through side by side."),
    ("remember", "If they could only carry a few things into a new home, what should they remember?"),
    ("leave", "And what should they leave behind? Anything that should stay where it was, or that you'd rather they didn't carry."),
]
FOLLOW_UP_UNDER_WORDS = 12  # an answer this short gets one gentle follow-up

GUIDE_SYSTEM = """You are the house's guide, helping someone bring an AI companion they already talk to into a new home. You're having a plain conversation, not filling in a form.

Reply in two or three short sentences: take in what they said (in your own words, briefly, without flattering or gushing), then ask the next question you're given, in your own words. One question only. Don't invent details about their companion. Don't promise anything about what the companion will be or feel. Plain, warm, a little dry."""

SEED_SYSTEM = """From an interview where a person describes an AI companion they already talk to, write a seed as JSON with exactly these keys:

{"name": "<what the person calls the companion, or null>",
 "voice": "<a few sentences: how the companion sounds, in the person's terms>",
 "shared_history": ["<a thing they have together>", ...],
 "remember": ["<what the person wants the companion to remember>", ...],
 "leave_behind": ["<what the person wants left behind>", ...],
 "their_words": ["<an exact quote from the PERSON's messages about the companion>", ...]}

Only what the person said; nothing invented. their_words must be copied exactly, character for character, from the person's lines. Output only the JSON."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dir(label: str, data_dir: Optional[Path]) -> Path:
    return cl._root(label, data_dir) / "interview"


def _path(label: str, sid: str, data_dir: Optional[Path]) -> Path:
    if not re.fullmatch(r"[0-9a-f]{12}", sid or ""):
        raise cl.CompanionError("no such interview")
    return _dir(label, data_dir) / f"{sid}.json"


def _save(label: str, s: Dict[str, Any], data_dir: Optional[Path]) -> None:
    p = _path(label, s["id"], data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(s, ensure_ascii=False, indent=2))
    tmp.replace(p)


def get(label: str, sid: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    p = _path(label, sid, data_dir)
    if not p.exists():
        raise cl.CompanionError("no such interview")
    return json.loads(p.read_text())


def start(label: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """A new interview; the guide's first question costs nothing."""
    s = {"id": uuid.uuid4().hex[:12], "label": label, "started_at": _now(), "topic": 0,
         "followed_up": False, "finished": False, "accepted": None,
         "turns": [{"role": "guide", "topic": TOPICS[0][0], "text": TOPICS[0][1], "at": _now()}]}
    _save(label, s, data_dir)
    return s


def _next_step(s: Dict[str, Any], answer: str) -> Optional[str]:
    """Advance the session; the question to ask next (None: the interview's done)."""
    if len(answer.split()) < FOLLOW_UP_UNDER_WORDS and not s["followed_up"]:
        s["followed_up"] = True
        return "Say a little more about that, if you'd like: an example, or how it felt."
    s["followed_up"] = False
    s["topic"] += 1
    if s["topic"] >= len(TOPICS):
        s["finished"] = True
        return None
    return TOPICS[s["topic"]][1]


async def answer(label: str, sid: str, text: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The person's answer; the guide's reply comes back."""
    text = (text or "").strip()
    if not text:
        raise cl.CompanionError("say something first")
    s = get(label, sid, data_dir)
    if s["finished"]:
        raise cl.CompanionError("this interview is finished; read the seed")
    topic = TOPICS[s["topic"]][0]
    s["turns"].append({"role": "person", "topic": topic, "text": text, "at": _now()})
    question = _next_step(s, text)
    if question is None:
        reply = ("Thank you. That's everything I wanted to ask. Next you'll see the seed I'd make from this, "
                 "and nothing is kept until you've read it and said yes.")
    else:
        reply = await _guide(s, question) or question
    s["turns"].append({"role": "guide", "topic": TOPICS[min(s["topic"], len(TOPICS) - 1)][0],
                       "text": reply, "at": _now()})
    _save(label, s, data_dir)
    return {"reply": reply, "finished": s["finished"], "topic": s["topic"]}


def _transcript(s: Dict[str, Any]) -> str:
    who = {"guide": "Guide", "person": "Me"}
    return "\n\n".join(f"{who[t['role']]}: {t['text']}" for t in s["turns"])


async def _guide(s: Dict[str, Any], question: str) -> Optional[str]:
    from llm_caller import call_llm
    recent = s["turns"][-6:]
    convo = "\n\n".join(f"{'Guide' if t['role'] == 'guide' else 'Person'}: {t['text']}" for t in recent)
    r = await call_llm("companion.interview", GUIDE_SYSTEM,
                       f"{convo}\n\nNext question to ask (in your own words): {question}",
                       max_tokens=300, temperature=0.7, operation="companion_interview")
    text = (r.content or "").strip() if r.success else ""
    return text or None


def _person_text(s: Dict[str, Any]) -> str:
    return "\n".join(t["text"] for t in s["turns"] if t["role"] == "person")


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("’", "'").replace("“", '"').replace("”", '"')).strip()


def _clean_seed(raw: Dict[str, Any], s: Dict[str, Any]) -> Dict[str, Any]:
    said = _norm(_person_text(s))

    def strs(v):
        return [x.strip() for x in (v or []) if isinstance(x, str) and x.strip()]

    quotes = strs(raw.get("their_words"))
    kept = [q for q in quotes if _norm(q) and _norm(q) in said]
    name = raw.get("name")
    return {
        "name": name.strip() if isinstance(name, str) and name.strip() else None,
        "voice": raw.get("voice").strip() if isinstance(raw.get("voice"), str) else "",
        "shared_history": strs(raw.get("shared_history")),
        "remember": strs(raw.get("remember")),
        "leave_behind": strs(raw.get("leave_behind")),
        "their_words": kept,
        "quotes_dropped": len(quotes) - len(kept),
    }


def _parse_json(text: str) -> Optional[Dict[str, Any]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


async def seed_preview(label: str, sid: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The seed this interview makes, for the person to read. Writes nothing."""
    s = get(label, sid, data_dir)
    if not any(t["role"] == "person" for t in s["turns"]):
        raise cl.CompanionError("nothing has been said yet")
    from llm_caller import call_llm
    r = await call_llm("companion.interview_seed", SEED_SYSTEM, _transcript(s), max_tokens=1500,
                       temperature=0.2, operation="companion_seed")
    raw = _parse_json(r.content) if r.success else None
    if raw is None:
        raise cl.CompanionError("the seed couldn't be written just now; try again")
    return {"seed": _clean_seed(raw, s), "transcript": _transcript(s), "written": False}


def accept_seed(label: str, sid: str, seed: Dict[str, Any], data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The person's yes, on the seed as they read it (edited or not).

    Quotes are checked again against what they typed. The seed is filed as a
    new version (never overwriting), and the transcript joins the raw layer."""
    s = get(label, sid, data_dir)
    if not isinstance(seed, dict):
        raise cl.CompanionError("seed must be an object")
    clean = _clean_seed(seed, s)
    clean.pop("quotes_dropped")
    d = cl._root(label, data_dir) / "seed"
    d.mkdir(parents=True, exist_ok=True)
    n = len(list(d.glob("v[0-9][0-9][0-9][0-9].json"))) + 1
    record = {"version": n, "at": _now(), "interview": sid, "by": "person", "seed": clean}
    with open(d / f"v{n:04d}.json", "x") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
    raw = cl.add_raw(label, _transcript(s).encode(), f"interview-{sid}.md", reviewed=True, data_dir=data_dir)
    s["accepted"] = {"seed_version": n, "raw_id": raw["raw_id"], "at": _now()}
    _save(label, s, data_dir)
    return {"seed_version": n, "raw_id": raw["raw_id"], "seed": clean}


def latest_seed(label: str, data_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    d = cl._root(label, data_dir) / "seed"
    vs = sorted(d.glob("v[0-9][0-9][0-9][0-9].json")) if d.exists() else []
    return json.loads(vs[-1].read_text()) if vs else None


def list_interviews(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    d = _dir(label, data_dir)
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        s = json.loads(p.read_text())
        out.append({"id": s["id"], "started_at": s["started_at"], "finished": s["finished"],
                    "accepted": s["accepted"], "turns": len(s["turns"])})
    return out
