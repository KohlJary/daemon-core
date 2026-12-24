"""
Promotion: give a voice to one of Dwarf Fortress's own people, built only from what DF
records about them, and write one emotion from the conversation back into DF.

    rec = promoter.record(unit_id)           # DF's record of them (lua/unit_record.lua, read-only)
    text = persona(rec)                      # the prompt: only the record, absences stated
    reply = speak(text, memory, line)        # their answer, on the house's local model
    verdict = judge(rec, turns)              # one emotion from EMOTIONS + a strength 1-100
    promoter.write_back(unit_id, emotion, strength)   # DFHack add-thought (lua/add_thought.lua)

`visit()` does all of that for one conversation and keeps the person's own memory of it in
DATA_DIR/dwarf_fortress/promoted/<unit_id>.json. That memory is the DF person's, not a daemon's.

This is a world edit, so it is not part of the connector (connector.py runs six player-equivalent
scripts and nothing else). It has its own lever, `df_promotion`, off in every profile, and its own
two scripts. The model calls go through llm_caller on local_only call sites: the house's Ollama
model when OLLAMA_ENABLED, otherwise skipped; never a paid model by default.

What's checked about the replies: `unsupported_claims()` flags first-person kin and role claims
the record doesn't have ("my wife" with no spouse on record). It doesn't catch everything a reply
can make up (named people, events, "she is not broken"); see docs/dwarf-fortress.md.
From df-lab's promote.py (2026-12-09).
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from .connector import ANSI, LUA_DIR, DFHackError, _label

LEVER = "df_promotion"
SCRIPTS = frozenset({"unit_record", "add_thought"})
EMOTIONS = ("HOPE", "GRATITUDE", "RELIEF", "ANGER", "SADNESS", "HOPELESSNESS", "SUSPICION", "NONE")
MIN_STRENGTH, MAX_STRENGTH = 1, 100
MAX_LINES = 12          # adventurer lines in one visit
MAX_LINE = 600          # characters in one adventurer line
MEMORIES = 6            # past memories carried into the next visit

SPEAK_SITE = "dwarf_fortress.promote.speak"
JUDGE_SITE = "dwarf_fortress.promote.judge"
MEMORY_SITE = "dwarf_fortress.promote.memory"


class PromotionOff(RuntimeError):
    """The df_promotion lever is off."""


def require_lever() -> None:
    from features import is_enabled
    if not is_enabled(LEVER):
        raise PromotionOff("df_promotion is off (CASS_FEATURE_DF_PROMOTION=1 turns it on)")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# -- the game: two scripts of its own, outside the connector -----------------------------

class Promoter:
    """Reads one person's record from DF and writes one emotion back. `command` is how to run
    dfhack-run, as for connector.DFHack (or [python, fake_dfhack.py] in tests)."""

    def __init__(self, command: Sequence[str], *, timeout: float = 120.0,
                 runner: Callable[..., Any] = subprocess.run, env: Optional[Dict[str, str]] = None):
        if not command:
            raise ValueError("command: how to run dfhack-run")
        self.command = list(command)
        self.timeout = timeout
        self.runner = runner
        self.env = env

    def _run(self, script: str, *args: str) -> Dict[str, Any]:
        if script not in SCRIPTS:
            raise ValueError(f"not a promotion script: {script}")
        cmd = self.command + ["lua", "-f", str(LUA_DIR / f"{script}.lua"), *[str(a) for a in args]]
        cwd = str(Path(self.command[-1]).parent) if Path(self.command[-1]).exists() else None
        try:
            proc = self.runner(cmd, capture_output=True, text=True, timeout=self.timeout, cwd=cwd, env=self.env)
        except FileNotFoundError as e:
            raise DFHackError(f"dfhack-run not found: {e}") from e
        except subprocess.TimeoutExpired as e:
            raise DFHackError(f"dfhack-run timed out after {self.timeout}s ({script})") from e
        out = ANSI.sub("", proc.stdout or "")
        if proc.returncode != 0:
            err = ANSI.sub("", proc.stderr or "").strip() or out.strip()
            raise DFHackError(f"dfhack-run failed ({script}, rc={proc.returncode}): {err[:300]}")
        start = out.find("{")
        if start < 0:
            raise DFHackError(f"{script}: no JSON in {out[:200]!r}")
        data = json.loads(out[start:out.rfind("}") + 1])
        if data.get("error"):
            raise DFHackError(f"{script}: {data['error']}")
        return data

    def record(self, unit: Any) -> Dict[str, Any]:
        """DF's record of one person: a unit id, or part of a name (the nearest match).
        Read-only. Everything in it comes from DF."""
        arg = str(int(unit)) if isinstance(unit, int) or str(unit).strip().isdigit() else _label(unit)
        return self._run("unit_record", arg)

    def write_back(self, unit_id: int, emotion: str, strength: int) -> Dict[str, Any]:
        """One emotion into DF's emotion system (DFHack add-thought, thought 'Talked', about the
        adventurer). A world edit, so behind the lever even when called on its own."""
        require_lever()
        emotion = str(emotion).upper()
        if emotion not in EMOTIONS or emotion == "NONE":
            raise ValueError(f"emotion is one of {', '.join(EMOTIONS[:-1])}")
        strength = int(strength)
        if not MIN_STRENGTH <= strength <= MAX_STRENGTH:
            raise ValueError(f"strength is {MIN_STRENGTH}-{MAX_STRENGTH}")
        return self._run("add_thought", str(int(unit_id)), emotion, str(strength))


# -- the persona: the record, in words, with its absences said -------------------------------

FACET_WORDS = {
    "ANXIETY_PROPENSITY": ("almost never anxious", "often anxious"),
    "ANGER_PROPENSITY": ("slow to anger", "quick to anger"),
    "CRUELTY": ("not cruel", "can be cruel"),
    "CURIOUS": ("incurious", "curious"),
    "DISCORD": ("prefers harmony", "doesn't mind conflict"),
    "LOVE_PROPENSITY": ("slow to love", "loves easily"),
    "PERSEVERANCE": ("gives up easily", "stubborn and persevering"),
    "CONFIDENCE": ("unsure of yourself", "self-assured"),
    "THOUGHTLESSNESS": ("careful and deliberate", "speaks without much forethought"),
    "GREGARIOUSNESS": ("prefers solitude", "enjoys company"),
    "TRUST": ("slow to trust", "trusting"),
    "ENVY_PROPENSITY": ("rarely envious", "often envious"),
    "GRATITUDE": ("slow to feel grateful", "quick to feel grateful"),
    "GREED": ("not greedy", "greedy"),
    "SWAYED_BY_EMOTIONS": ("not swayed by emotions", "easily swayed by emotions"),
    "VIOLENT": ("not given to violence", "given to violence"),
    "IMMODESTY": ("modest", "immodest"),
    "HUMOR": ("rarely joking", "fond of a joke"),
    "POLITENESS": ("blunt", "polite"),
    "FRIENDLINESS": ("unfriendly", "friendly"),
}

REL_WORDS = {"MOTHER": "your mother", "FATHER": "your father", "CHILD": "your child",
             "SPOUSE": "your spouse", "FORMER_SPOUSE": "your former spouse", "DECEASED_SPOUSE": "your late spouse",
             "LOVER": "your lover", "FORMER_LOVER": "your former lover",
             "SIBLING (same mother)": "your sibling (same mother)",
             "SIBLING (same father)": "your sibling (same father)"}

THOUGHT_WORDS = {"LoveSeparated": "being separated from {about}", "Talked": "talking with {about}",
                 "Death": "the death of {about}", "Kidnapped": "{about} being taken",
                 "LostPet": "losing {about}"}


def _short(name: str) -> str:
    """'Amala Osimeilefi "Eaglemark", building administrator' -> 'Amala Osimeilefi "Eaglemark"'"""
    return str(name or "").split(",")[0].strip()


def feeling_text(f: Dict[str, Any]) -> str:
    emotion = str(f.get("emotion") or "").lower().replace("_", " ")
    because, about = f.get("because") or "", f.get("about")
    if about and because in THOUGHT_WORDS:
        return f"{emotion}, about {THOUGHT_WORDS[because].format(about=_short(about))}"
    if about:
        return f"{emotion} ({because}), about {_short(about)}"
    return f"{emotion} ({because}; the record names no one it's about)"


def persona(record: Dict[str, Any], visitor: Optional[str] = None) -> str:
    """The prompt for a promoted person: what DF records, nothing else. Absences are stated
    ("You have no spouse on record"), and every feeling says who it's about."""
    r = record
    name = _short(r.get("name"))
    role = ", ".join(p for p in r.get("positions") or [] if p) or r.get("profession") or "no recorded position"
    where = f", in {r['site']}" if r.get("site") else ""
    lines = [f"You are {name}, a {r.get('age', '?')}-year-old {r.get('sex', '')} {r.get('race', '')}{where}. "
             f"It is year {r.get('year', '?')}. Your position: {role}.", "",
             "What the record of your life says (all of it true, and all you know about yourself):"]
    def facet(k: str, v: int) -> str:
        word = k.lower().replace("_", " ")
        return FACET_WORDS.get(k, (f"low in {word}", f"high in {word}"))[1 if v >= 50 else 0]
    facets = [facet(k, v) for k, v in (r.get("facets") or {}).items()]
    if facets:
        lines.append(f"- Temperament: {'; '.join(facets)}.")
    vals = [k.lower().replace("_", " ") for k, v in (r.get("values") or {}).items() if v >= 20]
    if vals:
        lines.append(f"- You value: {', '.join(vals)}.")
    scorn = [k.lower().replace("_", " ") for k, v in (r.get("values") or {}).items() if v <= -15]
    if scorn:
        lines.append(f"- You put little stock in: {', '.join(scorn)}.")
    if r.get("dreams"):
        lines.append(f"- Your dream: {', '.join(d.lower().replace('_', ' ') for d in r['dreams'])}.")
    lines.append(f"- You worship: {', '.join(r['gods'])}." if r.get("gods") else "- No god is on record for you.")
    feelings = r.get("feelings") or []
    if feelings:
        lines.append("- What you feel now, and who each feeling is about:")
        lines += [f"  - {feeling_text(f)}" for f in feelings]
    else:
        lines.append("- No feelings are on record for you right now.")
    lines += ["", "Your family, as the record has it:"]
    fam = r.get("family") or []
    for f in fam:
        fate = "; ".join(f.get("fate") or []) or ("died in year " + str(f["died"]) if f.get("died") is not None
                                                 else "alive; nothing more recorded")
        lines.append(f"- {_short(f.get('who'))} ({f.get('sex', '?')} {f.get('race', '?')}, born year "
                     f"{f.get('born', '?')}), {REL_WORDS.get(f.get('rel'), str(f.get('rel', '')).lower())}: {fate}")
    if not fam:
        lines.append("- No family is on record for you.")
    rels = {f.get("rel") for f in fam}
    if not rels & {"SPOUSE", "FORMER_SPOUSE", "DECEASED_SPOUSE"}:
        lines.append("- You have no spouse on record.")
    if "CHILD" not in rels:
        lines.append("- You have no children on record.")
    if not rels & {"MOTHER", "FATHER"}:
        lines.append("- Neither of your parents is on record.")
    if not any(str(x).startswith("SIBLING") for x in rels):
        lines.append("- You have no siblings on record.")
    visitor = visitor or r.get("visitor")
    met = r.get("knows_visitor")
    lines += ["", f"The visitor: {_short(visitor) if visitor else 'someone you do not know'}. " +
              (f"You have met them {met.get('times_met')} time(s) before." if met else
               "The record has no earlier meeting with them.")]
    lines += ["", "How to speak:",
              "- You are this person, in this world. Speak aloud, briefly: two to four sentences.",
              "- Draw only on the record above, with your own feelings about it.",
              "- Never invent a person, a family member, a place or an event that isn't above. If you don't "
              "know something, say so as this person would. If the record says you have no one, you have no one."]
    return "\n".join(lines)


NUM_CTX = 8192          # a persona is a few thousand tokens; keep the local model's footprint small


def _llm(site: str, **kw):
    import llm_caller
    kw.setdefault("ollama_options", {"num_ctx": NUM_CTX, "temperature": kw.get("temperature"),
                                     "num_predict": kw.get("max_tokens")})
    if site == SPEAK_SITE:
        return llm_caller.call_llm_sync("dwarf_fortress.promote.speak", **kw)
    if site == JUDGE_SITE:
        return llm_caller.call_llm_sync("dwarf_fortress.promote.judge", **kw)
    return llm_caller.call_llm_sync("dwarf_fortress.promote.memory", **kw)


def speak(persona_text: str, memory: Sequence[str], line: str,
          history: Optional[Sequence[Dict[str, str]]] = None) -> Optional[str]:
    """Their answer to `line`, given the persona, their memories of earlier visits and this
    conversation so far (history: [{"visitor": ..., "reply": ...}]). None if no model answered."""
    mem = "\n".join(f"- {m}" for m in list(memory)[-MEMORIES:]) or "- none"
    system = f"{persona_text}\n\nWhat you remember of earlier conversations with the visitor, in your own words:\n{mem}"
    msgs: List[Dict[str, str]] = []
    for t in history or []:
        msgs += [{"role": "user", "content": t["visitor"]}, {"role": "assistant", "content": t["reply"]}]
    msgs.append({"role": "user", "content": str(line)[:MAX_LINE]})
    resp = _llm(SPEAK_SITE, system_prompt=system, messages=msgs, max_tokens=300, temperature=0.8,
                category="dwarf_fortress", operation="promote.speak")
    text = (getattr(resp, "content", "") or "").strip()
    return text if getattr(resp, "success", False) and text else None


JUDGE_PROMPT = """Below is a conversation between {name} and a visitor. Pick the ONE emotion the conversation most plausibly left in {name}, from exactly this list: {emotions}, and a strength from {lo} to {hi}. Answer only with JSON: {{"emotion": "...", "strength": ..., "why": "..."}}

{transcript}"""


def transcript(name: str, turns: Sequence[Dict[str, str]]) -> str:
    return "\n".join(f"Visitor: {t['visitor']}\n{name}: {t['reply']}" for t in turns)


def parse_verdict(text: str) -> Dict[str, Any]:
    """The judge's answer, bounded: an emotion from EMOTIONS (else NONE) and a strength 1-100."""
    try:
        raw = json.loads(text[text.find("{"): text.rfind("}") + 1])
    except (ValueError, TypeError):
        return {"emotion": "NONE", "strength": 0, "why": "the judge's answer wasn't JSON", "raw": text[:500]}
    emotion = str(raw.get("emotion") or "").strip().upper()
    if emotion not in EMOTIONS:
        return {"emotion": "NONE", "strength": 0, "why": f"not on the list: {emotion[:40]}", "raw": text[:500]}
    try:
        strength = int(float(raw.get("strength")))
    except (TypeError, ValueError):
        strength = 50
    strength = max(MIN_STRENGTH, min(MAX_STRENGTH, strength)) if emotion != "NONE" else 0
    return {"emotion": emotion, "strength": strength, "why": str(raw.get("why") or "")[:500]}


def judge(record: Dict[str, Any], turns: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    name = _short(record.get("name"))
    resp = _llm(JUDGE_SITE, user_prompt=JUDGE_PROMPT.format(
        name=name, emotions=", ".join(EMOTIONS), lo=MIN_STRENGTH, hi=MAX_STRENGTH,
        transcript=transcript(name, turns)), max_tokens=200, temperature=0.0, json_mode=True,
        category="dwarf_fortress", operation="promote.judge")
    if not getattr(resp, "success", False):
        return {"emotion": "NONE", "strength": 0, "why": f"no judge: {getattr(resp, 'error', '')}"}
    return parse_verdict(resp.content or "")


MEMORY_PROMPT = """You are {name}. Here is a conversation you just had with a visitor. In one or two sentences, first person, in your own voice, write what you'll remember of it: what was said or promised that matters to you. No new names or events.

{transcript}"""


def recollect(record: Dict[str, Any], turns: Sequence[Dict[str, str]]) -> Optional[str]:
    """The person's own memory of the conversation, in their words (kept for the next visit)."""
    name = _short(record.get("name"))
    resp = _llm(MEMORY_SITE, user_prompt=MEMORY_PROMPT.format(name=name, transcript=transcript(name, turns)),
                max_tokens=200, temperature=0.0, category="dwarf_fortress", operation="promote.memory")
    text = " ".join((getattr(resp, "content", "") or "").split())
    return text if getattr(resp, "success", False) and text else None


# -- over-reach: kin and role claims the record doesn't have --------------------------------

KIN = {  # word -> (record rels that support it, the sex it needs or None)
    "wife": (("SPOUSE", "FORMER_SPOUSE", "DECEASED_SPOUSE"), "female"),
    "husband": (("SPOUSE", "FORMER_SPOUSE", "DECEASED_SPOUSE"), "male"),
    "spouse": (("SPOUSE", "FORMER_SPOUSE", "DECEASED_SPOUSE"), None),
    "mother": (("MOTHER",), None), "mom": (("MOTHER",), None), "father": (("FATHER",), None),
    "son": (("CHILD",), "male"), "daughter": (("CHILD",), "female"),
    "child": (("CHILD",), None), "children": (("CHILD",), None),
    "brother": (("SIBLING",), "male"), "sister": (("SIBLING",), "female"),
    "half-brother": (("SIBLING",), "male"), "half-sister": (("SIBLING",), "female"),
    "sibling": (("SIBLING",), None), "siblings": (("SIBLING",), None), "half-sibling": (("SIBLING",), None),
    "kin": (("MOTHER", "FATHER", "CHILD", "SIBLING", "SPOUSE"), None),
    "lover": (("LOVER", "FORMER_LOVER"), None),
}
KIN_RE = re.compile(r"\bmy\s+(?:late\s+|dear\s+|eldest\s+|youngest\s+|own\s+|former\s+|beloved\s+)?(" +
                    "|".join(sorted(map(re.escape, KIN), key=len, reverse=True)) + r")\b", re.I)
ROLES = ("baron", "baroness", "count", "countess", "duke", "duchess", "king", "queen", "lord", "lady",
         "mayor", "sheriff", "captain", "general", "priest", "priestess", "hearthperson", "administrator",
         "monarch", "law-giver", "lieutenant", "champion")
ROLE_RE = re.compile(r"\b(?:i am|i'm|i was|as)\s+(?:the|a|an|your)\s+(?:\w+\s+)?(" + "|".join(ROLES) + r")\b", re.I)


def unsupported_claims(reply: str, record: Dict[str, Any]) -> List[Dict[str, str]]:
    """First-person kin and role claims in `reply` that the record doesn't support:
    "my wife" with no spouse on record, "I am the baron" when the record says otherwise.
    Returns [{"claim": "my wife", "why": "..."}]; empty when nothing over-reaches."""
    fam = record.get("family") or []
    out: List[Dict[str, str]] = []
    for m in KIN_RE.finditer(reply or ""):
        word = m.group(1).lower()
        rels, sex = KIN[word]
        have = [f for f in fam if any(str(f.get("rel", "")).startswith(r) for r in rels)]
        if sex:
            have = [f for f in have if f.get("sex") in (sex, "unknown", None)]
        if not have:
            out.append({"claim": m.group(0), "why": f"no {word} on record"})
    held = " ".join([str(record.get("profession") or ""), str(record.get("name") or "")] +
                    [str(p) for p in record.get("positions") or []]).lower()
    for m in ROLE_RE.finditer(reply or ""):
        role = m.group(1).lower()
        if role not in held:
            out.append({"claim": m.group(0), "why": f"no {role} position on record"})
    return out


# -- their memory: DATA_DIR/dwarf_fortress/promoted/<unit>.json -------------------------------

def promoted_dir(base: Optional[Path] = None) -> Path:
    from .memory import data_dir
    return data_dir(base) / "promoted"


def load_memory(unit_id: int, base: Optional[Path] = None) -> Dict[str, Any]:
    p = promoted_dir(base) / f"{int(unit_id)}.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"unit_id": int(unit_id), "name": None, "memories": [], "visits": []}


def save_memory(mem: Dict[str, Any], base: Optional[Path] = None) -> Path:
    d = promoted_dir(base)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{int(mem['unit_id'])}.json"
    p.write_text(json.dumps(mem, indent=2, ensure_ascii=False))
    return p


# -- one visit ---------------------------------------------------------------------------------

def visit(promoter: Promoter, unit: Any, lines: Sequence[str], *, base: Optional[Path] = None,
          write: bool = True, on_turn: Optional[Callable[[Dict[str, str]], None]] = None) -> Dict[str, Any]:
    """One conversation with a promoted person: read their record fresh from DF, answer each of
    the visitor's `lines` in character, judge the emotion it left, write it back (unless
    write=False or the judge says NONE), and keep their memory of it. Needs the lever."""
    require_lever()
    lines = [" ".join(str(l).split())[:MAX_LINE] for l in lines if str(l).strip()][:MAX_LINES]
    if not lines:
        raise ValueError("no lines to say")
    rec = promoter.record(unit)
    mem = load_memory(rec["unit_id"], base)
    text = persona(rec)
    turns: List[Dict[str, str]] = []
    for line in lines:
        reply = speak(text, mem["memories"], line, turns)
        if reply is None:
            break
        turn = {"visitor": line, "reply": reply, "unsupported": unsupported_claims(reply, rec)}
        turns.append(turn)
        if on_turn:
            on_turn(turn)
    out: Dict[str, Any] = {"unit_id": rec["unit_id"], "name": rec.get("name"), "at": _now(),
                           "record": rec, "persona": text, "turns": turns, "verdict": None,
                           "written": None, "memory": None}
    if not turns:
        out["error"] = "no model answered"
        return out
    out["verdict"] = verdict = judge(rec, turns)
    if write and verdict["emotion"] != "NONE":
        out["written"] = promoter.write_back(rec["unit_id"], verdict["emotion"], verdict["strength"])
    out["memory"] = recollect(rec, turns)
    mem["name"] = rec.get("name")
    if out["memory"]:
        mem["memories"].append(out["memory"])
    mem["visits"].append({k: out[k] for k in ("at", "turns", "verdict", "written", "memory")})
    out["kept"] = str(save_memory(mem, base))
    return out
