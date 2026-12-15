"""
The DFHack connector: what a daemon can see of a running Dwarf Fortress, and the
only ways it can act on it.

It talks to the game through `dfhack-run` (DFHack's command-line client, which
reaches a running DF over DFHack's local RPC port) and runs only the Lua scripts
bundled in ./lua:

  observe  screen.lua      the screen as text, and DF's focus strings      read-only
           situation.lua   date, place, self, gear, who's near, messages   read-only
           path.lua        a walking route to someone, as movement keys     read-only
  act      key.lua         DF interface keys, as keypresses
           click.lua       a left click on a screen tile
           click_text.lua  a left click on a label that's on screen

Nothing else reaches the game: no arbitrary Lua, no world edits, no teleports, no
DFHack cheats. Whatever a daemon does in DF, a player could have done with the
keyboard and mouse. (The df-lab runs used a few disclosed cheats on top of this;
see docs/dwarf-fortress.md. None of them are here.)

`command` is how to run dfhack-run: ["/path/to/df/dfhack-run"] for the real game,
or [python, fake_dfhack.py] for tests (fake_dfhack.py in this folder).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

LUA_DIR = Path(__file__).parent / "lua"
SCRIPTS = frozenset({"screen", "situation", "path", "key", "click", "click_text"})

ENV_DFHACK_RUN = "DF_DFHACK_RUN"   # path to dfhack-run, in the DF folder

KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,47}$")   # a DF interface key name, e.g. A_MOVE_N, SELECT
MAX_KEYS = 30          # keys in one act
MAX_LABEL = 80         # characters in a click_text label
MAX_COORD = 400        # screen tiles; DF's grid is far smaller
ANSI = re.compile(r"\x1b\[[0-9;]*m")


class DFHackError(RuntimeError):
    """dfhack-run failed or isn't reachable (DF not running, DFHack not loaded)."""


@dataclass
class Screen:
    focus: List[str]
    lines: Dict[int, str] = field(default_factory=dict)

    def text(self) -> str:
        return "\n".join(f"{y:2d} {line}" for y, line in sorted(self.lines.items()))


def parse_screen(out: str) -> Screen:
    focus: List[str] = []
    lines: Dict[int, str] = {}
    for raw in out.splitlines():
        if raw.startswith("FOCUS "):
            focus = [f for f in raw[6:].split(",") if f]
            continue
        m = re.match(r"^\s*(\d+) (.*)$", raw)
        if m:
            lines[int(m.group(1))] = m.group(2)
    return Screen(focus, lines)


class DFHack:
    """One running DF, through dfhack-run. `runner` is subprocess.run (tests may swap it)."""

    def __init__(self, command: Sequence[str], *, timeout: float = 30.0,
                 runner: Callable[..., Any] = subprocess.run, env: Optional[Dict[str, str]] = None):
        if not command:
            raise ValueError("command: how to run dfhack-run")
        self.command = list(command)
        self.timeout = timeout
        self.runner = runner
        self.env = env

    @classmethod
    def from_env(cls) -> Optional["DFHack"]:
        """The DF named by DF_DFHACK_RUN, else the one `python -m dwarf_fortress install` put in
        DF_HOME; None when neither is there."""
        path = find_dfhack_run()
        return cls([str(path)]) if path else None

    # -- the one way in ----------------------------------------------------

    def _run(self, script: str, *args: str) -> str:
        if script not in SCRIPTS:
            raise ValueError(f"not a connector script: {script}")
        cmd = self.command + ["lua", "-f", str(LUA_DIR / f"{script}.lua"), *[str(a) for a in args]]
        cwd = str(Path(self.command[-1]).parent) if Path(self.command[-1]).exists() else None
        try:
            proc = self.runner(cmd, capture_output=True, text=True, timeout=self.timeout, cwd=cwd,
                               env=self.env)
        except FileNotFoundError as e:
            raise DFHackError(f"dfhack-run not found: {e}") from e
        except subprocess.TimeoutExpired as e:
            raise DFHackError(f"dfhack-run timed out after {self.timeout}s ({script})") from e
        out = ANSI.sub("", proc.stdout or "")
        if proc.returncode != 0:
            err = ANSI.sub("", proc.stderr or "").strip() or out.strip()
            raise DFHackError(f"dfhack-run failed ({script}, rc={proc.returncode}): {err[:300]}")
        return out

    # -- observe -------------------------------------------------------------

    def screen(self) -> Screen:
        return parse_screen(self._run("screen"))

    def situation(self) -> Dict[str, Any]:
        out = self._run("situation").strip()
        start = out.find("{")
        if start < 0:
            raise DFHackError(f"situation: no JSON in {out[:200]!r}")
        return json.loads(out[start:])

    def path_to(self, name: str) -> List[str]:
        """Movement keys to a tile next to the first unit whose name contains `name`.
        Empty when nobody matches or there's no way there."""
        name = _label(name)
        keys = [l.strip() for l in self._run("path", name).splitlines() if l.strip()]
        if not keys or keys[0] in ("NOTARGET", "NOPATH"):
            return []
        return [k for k in keys if KEY_RE.match(k)]

    # -- act -----------------------------------------------------------------

    def press(self, keys: Sequence[str]) -> str:
        keys = [str(k).strip() for k in keys if str(k).strip()]
        if not keys:
            raise ValueError("no keys")
        if len(keys) > MAX_KEYS:
            raise ValueError(f"at most {MAX_KEYS} keys at a time")
        bad = [k for k in keys if not KEY_RE.match(k)]
        if bad:
            raise ValueError(f"not DF interface key names: {bad}")
        out = self._run("key", *keys).strip()
        if out.startswith("UNKNOWN KEY"):
            raise ValueError(out.lower().replace("unknown key", "DF has no interface key"))
        return out

    def click(self, x: int, y: int) -> str:
        x, y = int(x), int(y)
        if not (0 <= x < MAX_COORD and 0 <= y < MAX_COORD):
            raise ValueError("off the screen")
        return self._run("click", str(x), str(y)).strip()

    def click_text(self, label: str) -> bool:
        """Click `label` where it appears on screen. False if it isn't there."""
        out = self._run("click_text", _label(label)).strip()
        return not out.startswith("NOT FOUND")


def find_dfhack_run() -> Optional[Path]:
    """DF_DFHACK_RUN if set (and there), else DF_HOME/game/dfhack-run from the installer."""
    path = os.environ.get(ENV_DFHACK_RUN, "").strip()
    if path:
        return Path(path) if Path(path).exists() else None
    from .install import installed_dfhack_run
    return installed_dfhack_run()


def _label(text: str) -> str:
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("empty label")
    if len(text) > MAX_LABEL:
        raise ValueError(f"labels are at most {MAX_LABEL} characters")
    return text
