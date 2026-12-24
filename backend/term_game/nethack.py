"""NetHack 3.6 (tty) at the player's resolution: everything comes from the screen it draws."""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import List, Optional

from .pty import PtyGame, Screen
from .senses import Situation, Thing

BINARY = "/usr/lib/nethack/nethack"
SYSTEM_PLAYGROUND = Path("/var/games/nethack")
PLAYGROUND_FILES = ("nhdat", "symbols", "sysconf", "license")
EMPTY_FILES = ("record", "logfile", "perm", "xlogfile")

# Letters NetHack draws for monsters (and @ for people). The daemon's own @ is at the cursor.
MONSTER = re.compile(r"[A-Za-z@&';:]")
STATUS_WORDS = ("Satiated", "Hungry", "Weak", "Fainting", "Fainted", "Burdened", "Stressed",
                "Strained", "Overtaxed", "Overloaded", "Conf", "Stun", "Blind", "Hallu",
                "FoodPois", "Ill", "Stone", "Slime", "Strngl", "Deaf", "Lev", "Fly", "Ride")
HP = re.compile(r"HP:(\d+)\((\d+)\)")
PW = re.compile(r"Pw:(\d+)\((\d+)\)")
DLVL = re.compile(r"Dlvl:(\d+)")
ENDED = ("Do you want your possessions identified?", "You die...", "Goodbye ", "You quit")


def playground(home: Path) -> Path:
    """One private playground for the house: bones left by one daemon turn up for another."""
    home.mkdir(parents=True, exist_ok=True)
    for name in PLAYGROUND_FILES:
        src = SYSTEM_PLAYGROUND / name
        if not (home / name).exists() and src.exists():
            shutil.copy(src, home / name)
    (home / "save").mkdir(exist_ok=True)
    for name in EMPTY_FILES:
        (home / name).touch()
    return home


def launch(home: Path, player: str, *, binary: str = BINARY) -> PtyGame:
    return PtyGame([binary, "-d", str(playground(home)), "-u", player])


def parse(screen: Screen) -> Situation:
    lines = screen.lines + [""] * (24 - len(screen.lines))
    top, status1, status2 = lines[0].strip(), lines[22], lines[23]
    s = Situation()
    m = HP.search(status2)
    if m:
        s.vitals["hp"], s.vitals["hp_max"] = int(m.group(1)), int(m.group(2))
    m = PW.search(status2)
    if m:
        s.vitals["pw"], s.vitals["pw_max"] = int(m.group(1)), int(m.group(2))
    m = DLVL.search(status2)
    if m:
        s.where["level"] = int(m.group(1))
    s.status = [w for w in STATUS_WORDS if re.search(rf"\b{w}\b", status2)]
    text = screen.text()
    s.ended = any(e in text for e in ENDED)
    window = _window(lines)
    if window is None and "hp" not in s.vitals:
        # No status line: the map isn't up yet (the copyright page, character choice, the
        # end). Its letters aren't monsters; the page is what the game waits on.
        body = [l.strip() for l in lines if l.strip()]
        window = " / ".join(body) if body else None
        if window is None:
            return s
    if window:
        # A text page or menu over the map (the intro, an inventory, a list): its letters
        # aren't monsters, and the map under it can't be read. It's what the game waits on.
        s.prompt = window
        return s
    if top:
        if "--More--" in top or top.rstrip().endswith(("]", "?")):
            s.prompt = top
        else:
            s.messages = [top]
    cx, cy = screen.cursor
    if 1 <= cy <= 21 and cx < len(lines[cy]) and lines[cy][cx] == "@":
        s.me = (cx, cy)
    s.monsters = _monsters(lines, s.me)
    return s


PAGER = re.compile(r"--More--|\(end\)|\(\d+ of \d+\)")


def _window(lines: List[str]) -> Optional[str]:
    """The text of a window over the map: a --More--, (end) or (n of m) below the top line."""
    for y in range(1, 22):
        if PAGER.search(lines[y]):
            body = [l.strip() for l in lines[:y + 1] if l.strip()]
            return " / ".join(body)
    return None


def _monsters(lines: List[str], me: Optional[tuple]) -> List[Thing]:
    out = []
    for y in range(1, 22):
        for x, ch in enumerate(lines[y]):
            if MONSTER.fullmatch(ch) and (x, y) != me:
                out.append(Thing(ch, x, y))
    return out
