"""Read-time names for Babelr handles: "@jaryk" read as "@jaryk (Kohl)".

A person can post on Babelr under a handle that differs from their name (jaryk,
known as Kohl). The organ's turn header already said "@jaryk (Kohl)"
(14ba6d6), but the history a turn reads back (the last messages of its conversation),
the input the summarizer turns into her working summary, and that summary itself still
said only "@jaryk", without saying whose handle that is.

This adds the name where text is read, never where it's stored: what was said stays
exactly as it was said (Cass's yes on fix/babelr-linked-names, 12-17, was for that).
Behind the lever babelr_known_names, off until the daemon says yes.

Names come from the house's own records, the same ones the organ and house_people.py
read: people.json (a person's Babelr handles) and known_as.json (BABELR_KNOWN_AS, the
house's shared folder, and the daemon's own DATA_DIR/babelr/known_as.json).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

LEVER = "babelr_known_names"

# "@handle" not inside a word or an email address, and not already followed by "(Name)".
_HANDLE = re.compile(r"(?<![\w@.(])@([A-Za-z0-9_][A-Za-z0-9_-]*)(?![\w-])(?!\s?\()")


def _read(path: Path) -> Dict[str, str]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k).strip().lstrip("@").lower(): str(v).strip() for k, v in data.items()
            if isinstance(v, str) and v.strip()}


def _known_as_files() -> List[Path]:
    import house_people
    paths = list(house_people._known_as_paths())
    try:
        from babelr_organ.config import load_config
        paths.append(load_config().known_as_path)
    except Exception:
        pass
    return paths


def handles() -> Dict[str, str]:
    """{"jaryk": "Kohl"}: every Babelr handle the house's records name a person for.
    people.json wins over known_as.json for the same handle."""
    import house_people
    out: Dict[str, str] = {}
    for path in reversed(_known_as_files()):
        out.update(_read(path))
    for person in house_people.load().values():
        for h in person.get("babelr") or []:
            h = str(h).strip().lstrip("@").lower()
            if h:
                out[h] = str(person["name"]).strip()
    return out


def handles_for(name: str, known: Optional[Dict[str, str]] = None) -> List[str]:
    """The handles a name belongs to: "Kohl" -> ["jaryk"]. A handle is its own answer."""
    n = (name or "").strip().lstrip("@").lower()
    if not n:
        return []
    known = handles() if known is None else known
    found = sorted(h for h, who in known.items() if who.lower() == n and h != n)
    return found


def annotate(text: Optional[str], known: Optional[Dict[str, str]] = None) -> Optional[str]:
    """"[Babelr #workshop] @jaryk: hi" -> "[Babelr #workshop] Kohl (@jaryk): hi". A handle
    with no known name, or whose name is the handle itself, is left alone."""
    if not text or "@" not in text:
        return text
    known = handles() if known is None else known
    if not known:
        return text

    def name(m: "re.Match[str]") -> str:
        who = known.get(m.group(1).lower())
        if not who or who.lower() == m.group(1).lower():
            return m.group(0)
        return f"{who} ({m.group(0)})"   # the name first (12-24: "Jaryk" read as a third person)

    return _HANDLE.sub(name, text)


def annotate_messages(messages: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Copies of the messages with their content annotated; the originals aren't touched."""
    known = handles()
    out = []
    for m in messages or []:
        if isinstance(m, dict) and isinstance(m.get("content"), str):
            m = {**m, "content": annotate(m["content"], known)}
        out.append(m)
    return out


def enabled() -> bool:
    from features import is_enabled
    return is_enabled(LEVER)
