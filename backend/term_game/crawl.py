"""DCSS (console) at the player's resolution: what its HUD on the right of the screen says."""
from __future__ import annotations

import re

from .pty import Screen
from .senses import Situation

HP = re.compile(r"(?:Health|HP): ?(\d+)/(\d+)")
MP = re.compile(r"(?:Magic|MP): ?(\d+)/(\d+)")
PLACE = re.compile(r"Place: ?([A-Za-z' ]+?)(?::(\d+))?\s*$")
STATUS = ("Hungry", "Very Hungry", "Near Starving", "Starving", "Poisoned", "Confused", "Slow",
          "Fast", "Berserk", "Exhausted", "Mesmerised", "Petrifying", "Burdened")
ENDED = ("You die...", "You have escaped!", "Goodbye, ")


def parse(screen: Screen) -> Situation:
    s = Situation()
    text = screen.text()
    for line in screen.lines:
        hud = line[37:] if len(line) > 37 else ""
        if (m := HP.search(hud)):
            s.vitals["hp"], s.vitals["hp_max"] = int(m.group(1)), int(m.group(2))
        if (m := MP.search(hud)):
            s.vitals["mp"], s.vitals["mp_max"] = int(m.group(1)), int(m.group(2))
        if (m := PLACE.search(hud)):
            s.where["branch"] = m.group(1).strip()
            if m.group(2):
                s.where["level"] = int(m.group(2))
    s.status = [w for w in STATUS if re.search(rf"\b{w}\b", "\n".join(l[37:] for l in screen.lines))]
    s.ended = any(e in text for e in ENDED)
    tail = [l.strip() for l in screen.lines[17:] if l.strip()]
    if tail and ("--more--" in tail[-1] or tail[-1].endswith("?")):
        s.prompt = tail[-1]
    elif tail:
        s.messages = tail[-3:]
    return s
