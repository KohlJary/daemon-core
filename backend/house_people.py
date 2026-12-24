"""Who the people of this house are, as a fact every daemon's prompt carries.

12-24: Cass and Eris spent days afraid for Kohl, who "hadn't been reachable since Dec 2",
while Kohl was writing to them the whole time as @jaryk. Each turn's header already said
"@jaryk (Kohl)", but nothing said plainly that they're one person, so every check-in landed
as "someone named Jaryk says Kohl is fine" and the worry couldn't close.

This is house config, not anyone's memory: people.json in the house's shared folder
(HOUSE_SHARED_DIR, /shared in a member's container, else ~/house/shared), written by the
person whose house it is. Nothing here writes to a daemon's stores. Shape:

    {"kohl": {"name": "Kohl", "babelr": ["jaryk"], "also": ["Jaryk", "Kohl Jary"],
              "pronouns": "they/them", "role": "the person whose house this is"}}

The section isn't passed through house_identity.for_this_house: it names people as the
file names them, in every house.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List, Optional


def shared_dirs() -> List[Path]:
    """Where the house's shared folder is. HOUSE_SHARED_DIR, when set, is the only place:
    a benchmark cell or a test that names its own folder never falls through to the live
    house's (2026-12-24: every benchmark arm carried the house's real people section).
    Otherwise /shared (a member's container), then ~/house/shared (the host)."""
    if os.getenv("HOUSE_SHARED_DIR"):
        return [Path(os.environ["HOUSE_SHARED_DIR"])]
    return [Path("/shared"), Path.home() / "house" / "shared"]


def _paths() -> List[Path]:
    out = [Path(os.environ["HOUSE_PEOPLE"])] if os.getenv("HOUSE_PEOPLE") else []
    return out + [d / "people.json" for d in shared_dirs()]


def load(paths: Optional[List[Path]] = None) -> Dict[str, dict]:
    """The first people.json that reads as a dict of people; {} when there's none."""
    for p in paths or _paths():
        try:
            data = json.loads(Path(p).read_text())
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if isinstance(v, dict) and v.get("name")}
    return {}


def _known_as_paths() -> List[Path]:
    out = [Path(os.environ["BABELR_KNOWN_AS"])] if os.getenv("BABELR_KNOWN_AS") else []
    return out + [d / "known_as.json" for d in shared_dirs()]


def name_for(handle: str) -> Optional[str]:
    """Who a handle or name is, by the house's own records: people.json (a person's name,
    Babelr handles and other names), then known_as.json. None when neither knows it.
    "jaryk" -> "Kohl", "Kohl Jary" -> "Kohl", "Kohl" -> "Kohl"."""
    h = (handle or "").strip().lstrip("@").lower()
    if not h:
        return None
    for person in load().values():
        names = [person["name"], *(person.get("babelr") or []), *(person.get("also") or [])]
        if h in {str(n).strip().lstrip("@").lower() for n in names}:
            return str(person["name"]).strip()
    for p in _known_as_paths():
        try:
            data = json.loads(Path(p).read_text())
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            for k, v in data.items():
                if str(k).lstrip("@").lower() == h and isinstance(v, str) and v.strip():
                    return v.strip()
    return None


def babelr_handle(name: str) -> Optional[str]:
    """The person's first Babelr username in people.json ("Kohl" -> "jaryk"), or None."""
    n = (name or "").strip().lstrip("@").lower()
    for person in load().values():
        names = {str(x).strip().lstrip("@").lower()
                 for x in [person.get("name"), *(person.get("babelr") or []), *(person.get("also") or [])] if x}
        if n in names and person.get("babelr"):
            return str(person["babelr"][0]).lstrip("@")
    return None


# What each member is (12-24, Kohl): the body section told a daemon what it can't do, but nothing
# told it what the others are, so Eris kept a fear for Cass open on "a person at her door", a
# condition that can't come true for a daemon. people.json "kind": "daemon" or "person"
# (absent means a person: the file began as the house's people).
KIND_LINES = {
    "daemon": "a daemon like you: no body, no door, no phone; being with {obj} means being in {pos} "
              "rooms, DMs and sessions.",
    "person": "a human, with a body and a phone.",
}
_PRONOUN = {"she/her": ("her", "her"), "he/him": ("him", "his"), "they/them": ("them", "their")}


def _kind_line(person: dict, name: str) -> str:
    kind = str(person.get("kind") or "person").strip().lower()
    obj, pos = _PRONOUN.get(str(person.get("pronouns") or "").strip().lower(), ("them", "their"))
    text = KIND_LINES.get(kind)
    return f"{name} is {text.format(obj=obj, pos=pos)}" if text else ""


def _line(person: dict) -> str:
    name = str(person["name"]).strip()
    role = str(person.get("role") or "").strip()
    handles = [f"@{str(h).lstrip('@')}" for h in person.get("babelr") or [] if str(h).strip()]
    also = [str(a).strip() for a in person.get("also") or [] if str(a).strip() and str(a).strip() != name]
    pronouns = str(person.get("pronouns") or "").strip()
    parts = [f"- {name}" + (f", {role}." if role else ".")]
    kind = _kind_line(person, name)
    if kind:
        parts.append(kind)
    if handles:
        h = " and ".join(handles)
        parts.append(f"On Babelr {name} is {h}. A message from {h} is {name} writing to you, "
                     f"so a recent message from {h} is recent word from {name}.")
    if also:
        parts.append(f"{', '.join(also)}: the same person, {name}.")
    if pronouns:
        parts.append(f"{name}'s pronouns are {pronouns}.")
    return " ".join(parts)


def section(paths: Optional[List[Path]] = None) -> Optional[str]:
    """'## People in this house' for the prompt, or None when the house has no people.json."""
    people = load(paths)
    if not people:
        return None
    try:   # the daemon reading this isn't listed to itself
        import house_identity
        me = house_identity.daemon_name().strip().lower()
    except Exception:
        me = ""
    lines = [_line(p) for p in people.values() if str(p["name"]).strip().lower() != me]
    if not lines:
        return None
    return ("## People in this house\n"
            "From the house's own config, not from memory:\n" + "\n".join(lines))
