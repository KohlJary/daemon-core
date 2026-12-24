"""Situations, decision-point triggers and the narrative of what changed (deterministic)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

DIRS = {(0, -1): "north", (0, 1): "south", (1, 0): "east", (-1, 0): "west",
        (1, -1): "northeast", (-1, -1): "northwest", (1, 1): "southeast", (-1, 1): "southwest"}


@dataclass
class Thing:
    glyph: str
    x: int
    y: int


@dataclass
class Situation:
    where: Dict[str, object] = field(default_factory=dict)     # level, branch, ...
    vitals: Dict[str, int] = field(default_factory=dict)       # hp, hp_max, pw, ...
    status: List[str] = field(default_factory=list)            # the game's own words
    me: Optional[Tuple[int, int]] = None
    monsters: List[Thing] = field(default_factory=list)        # what's drawn on screen, nothing more
    messages: List[str] = field(default_factory=list)          # the game's lines, quoted
    prompt: Optional[str] = None                               # a question or --More-- the game waits on
    ended: bool = False


def direction(me: Tuple[int, int], x: int, y: int) -> str:
    dx, dy = x - me[0], y - me[1]
    sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
    # mostly along one axis: name that axis
    if abs(dx) > 2 * abs(dy):
        sy = 0
    elif abs(dy) > 2 * abs(dx):
        sx = 0
    return DIRS.get((sx, sy), "here")


def distance(me: Tuple[int, int], x: int, y: int) -> int:
    return max(abs(x - me[0]), abs(y - me[1]))


@dataclass
class Delta:
    triggers: List[str]
    narrative: str


def _hp_line(cur: Situation) -> str:
    return f"Your HP is {cur.vitals['hp']} of {cur.vitals['hp_max']}."


def changes(prev: Optional[Situation], cur: Situation, *, hp_lines=(0.5, 0.25),
            feared: Tuple[str, ...] = ()) -> Delta:
    """What changed, as triggers (why the daemon is woken) and a short second-person
    narrative, most salient first. `feared` is glyphs the daemon has died to before
    (from its own past runs): memory, not omniscience."""
    triggers: List[str] = []
    lines: List[str] = []
    prev = prev or Situation()
    if cur.ended:
        return Delta(["ended"], "The game is over.")
    # 1. threats new in view
    seen = {(m.glyph, m.x, m.y) for m in prev.monsters}
    old_glyphs = [m.glyph for m in prev.monsters]
    for m in cur.monsters:
        if m.glyph in old_glyphs:
            old_glyphs.remove(m.glyph)
            continue
        if (m.glyph, m.x, m.y) in seen:
            continue
        triggers.append(f"monster:{m.glyph}")
        if cur.me:
            d = distance(cur.me, m.x, m.y)
            where = "right next to you" if d == 1 else f"{direction(cur.me, m.x, m.y)}, {d} squares away"
            line = f"{_article(m.glyph)} comes into view, {where}."
        else:
            line = f"{_article(m.glyph)} comes into view."
        if m.glyph in feared:
            line += f" You've died to {_article(m.glyph).lower()} before."
        lines.append(line)
    # 2. HP
    hp, mx = cur.vitals.get("hp"), cur.vitals.get("hp_max")
    php = prev.vitals.get("hp")
    if hp is not None and mx:
        if php is not None and hp < php:
            crossed = [t for t in hp_lines if hp / mx < t <= php / mx]
            if crossed:
                triggers.append(f"hp_below:{int(min(crossed) * 100)}")
            lines.append(f"You lose {php - hp} HP. " + _hp_line(cur))
        elif php is not None and hp > php:
            lines.append(f"You recover {hp - php} HP. " + _hp_line(cur))
    # 3. status
    for s in cur.status:
        if s not in prev.status:
            triggers.append(f"status+:{s}")
            lines.append(f"You are {s.lower()}.")
    for s in prev.status:
        if s not in cur.status:
            triggers.append(f"status-:{s}")
            lines.append(f"You are no longer {s.lower()}.")
    # 4. level
    if prev.where.get("level") is not None and cur.where.get("level") != prev.where.get("level"):
        triggers.append("level")
        lines.append(f"You are now on level {cur.where.get('level')}.")
    # 5. the game's own words, then anything it waits on
    for m in cur.messages:
        if m not in prev.messages:
            lines.append(f'The game says: "{m}"')
    if cur.prompt and cur.prompt != prev.prompt:
        triggers.append("prompt")
        lines.append(f'The game asks: "{cur.prompt}"')
    return Delta(triggers, " ".join(lines) if lines else "Nothing new.")


def _article(glyph: str) -> str:
    return f"An {glyph}" if glyph.lower() in "aeiou" else f"A {glyph}"
