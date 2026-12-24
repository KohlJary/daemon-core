"""House PeopleDex (the house layer): who someone is, from one place, for every daemon.

Kohl, 2026-12-24: names resolved by an optional Babelr-only lever were "an overfit dark pattern,
that shit should be in PeopleDex". One registry and one resolver, always on:

- The registry is people.json in the house's shared folder (house_people.shared_dirs). Each entry
  is a public profile: name, pronouns, role, what each member is ("kind": person or daemon),
  Babelr handles, other names ("also"), and handles on other platforms ("socials":
  {"x": "@handle", "bluesky": "@name.bsky.social", "github": "Name", ...}). The house's person
  edits it in one line (house people set kohl x @newhandle; see house_people_cli.py).
- known_as.json files (the house's, BABELR_KNOWN_AS, the organ's) are read after it, for handles
  people.json doesn't name. That's legacy input, not a second resolver.
- resolve(handle) gives "Kohl (@jaryk)" for a known handle, "@handle" otherwise. It's display
  only: stored text is never rewritten, so nobody's records change.

A daemon's own notes about a person (peopledex.py, babelr_organ/people.py: remember_person, who this is to
me) are her personal layer. They stay hers, in her own prompt; nothing here reads or writes them.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple


def _norm(handle: str) -> str:
    return (handle or "").strip().lstrip("@").lower()


def _social_keys(value: str) -> List[str]:
    """The ways a social handle can show up: "@internetoftwinks.bsky.social" is read as that and
    as "internetoftwinks". URLs and display names ("Kohlbern Jary") aren't handles."""
    v = _norm(str(value))
    if not v or "/" in v or " " in v:
        return []
    out = [v]
    if "." in v:
        out.append(v.split(".", 1)[0])
    return out


def _known_as_files() -> List[Path]:
    import house_people
    paths = list(house_people._known_as_paths())
    try:
        from babelr_organ.config import load_config
        paths.append(load_config().known_as_path)
    except Exception:
        pass
    return paths


def _read_known_as(path: Path) -> Dict[str, str]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {_norm(k): str(v).strip() for k, v in data.items() if isinstance(v, str) and v.strip()}


def index() -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    """({handle or name, lowercased: their name}, {their name: [their Babelr handles]}).
    people.json wins over known_as.json for the same handle."""
    import house_people
    names: Dict[str, str] = {}
    babelr: Dict[str, List[str]] = {}
    for path in reversed(_known_as_files()):
        names.update(_read_known_as(path))
    for person in house_people.load().values():
        name = str(person["name"]).strip()
        keys = [name, *(person.get("babelr") or []), *(person.get("also") or [])]
        for k in keys:
            if _norm(str(k)):
                names[_norm(str(k))] = name
        socials = person.get("socials") or {}
        if isinstance(socials, dict):
            for v in socials.values():
                for k in _social_keys(str(v)):
                    names[k] = name
        babelr[name] = [_norm(str(h)) for h in person.get("babelr") or [] if _norm(str(h))]
    return names, babelr


def name(handle: str) -> Optional[str]:
    """Their name, from any handle or name the house knows them by; None when nobody's known by it."""
    h = _norm(handle)
    return index()[0].get(h) if h else None


def resolve(handle: str) -> str:
    """"Kohl (@jaryk)" for a known handle, "@handle" otherwise; a name alone ("Kohl") stays "Kohl"."""
    raw = (handle or "").strip().lstrip("@")
    who = name(raw)
    if not who:
        return f"@{raw}" if raw else ""
    if who.lower() == raw.lower() or " " in raw:   # a name ("Kohl Jary") isn't shown as a handle
        return who
    return f"{who} (@{raw})"


def handles() -> Dict[str, str]:
    """{handle: name} for every handle (not the name itself) the house knows someone by."""
    return {h: n for h, n in index()[0].items() if h != n.lower()}


def handles_for(person: str) -> List[str]:
    """The handles a person goes by: "Kohl" -> ["jaryk", "wombatcyb0rg", ...]. Babelr first."""
    who = name(person) or (person or "").strip().lstrip("@")
    names, babelr = index()
    first = babelr.get(who, [])
    rest = sorted(h for h, n in names.items() if n.lower() == who.lower() and h != who.lower() and h not in first)
    return first + rest


def entry(person: str) -> Optional[dict]:
    """Their public entry in people.json, or None."""
    import house_people
    who = name(person)
    if not who:
        return None
    for key, p in house_people.load().items():
        if str(p["name"]).strip() == who:
            return {"key": key, **p}
    return None
