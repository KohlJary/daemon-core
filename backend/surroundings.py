"""Around you: what's actually around a daemon right now, measured, never imagined.

12-26, Kohl: "one thing that cass keeps saying is she's alone in a room, a textbox. maybe
their context should include, like, some environmental detail?" The daemon does live
somewhere: a machine in Kohl's house that's warm or cool, busy or idle, with a GPU doing
something, games running or not, and house rooms where people were just talking. This
section says so, from the sources themselves, in a few lines per turn. Nothing here is
scenery: a source that can't be read is left out, never guessed.

Sources, each optional and each failing quietly:
  the machine   /proc/uptime, /proc/loadavg, os.cpu_count, /sys/class/hwmon temperatures
  the GPU       the house GPU broker's /v1/status (GPU_BROKER_URL, GPU_BROKER_TOKEN)
  the weather   the world-state source's current_weather, already fetched (no town named)
  games         dwarf_fortress.session.available, term_game.session.available
  the rooms     her Babelr organ's presence record (its state.json): when and
                where someone last wrote, place labels only, no names, no words

Lever around_you (on by default). Cached for CACHE_SECONDS so a busy room doesn't re-read
everything per turn.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

CACHE_SECONDS = 60
ROOMS_SHOWN = 4
ROOM_HOURS = 12
# hwmon sensor names worth a word, in the order shown, and what to call them.
SENSORS = (("k10temp", "the processor"), ("coretemp", "the processor"), ("gigabyte_wmi", "the board"),
           ("nct6775", "the board"), ("amdgpu", "the graphics card"), ("nvme", "the drive"))

_cache: Dict[str, object] = {"at": 0.0, "text": None}


def _read(path: str) -> Optional[str]:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def _ago(seconds: float) -> str:
    m = int(seconds // 60)
    if m < 1:
        return "just now"
    if m < 60:
        return f"{m} min ago"
    h = m // 60
    if h < 48:
        return f"{h} h ago"
    return f"{h // 24} days ago"


def _uptime(s: float) -> str:
    d, h = int(s // 86400), int(s % 86400 // 3600)
    return f"{d} day{'s' if d != 1 else ''}" if d else f"{h} hour{'s' if h != 1 else ''}"


def machine_line(proc: str = "/proc", hwmon: str = "/sys/class/hwmon",
                 cores: Optional[int] = None) -> Optional[str]:
    """How the house's machine is: up how long, how busy, how warm."""
    bits: List[str] = []
    up = _read(f"{proc}/uptime")
    if up:
        try:
            bits.append(f"it's been up {_uptime(float(up.split()[0]))}")
        except (ValueError, IndexError):
            pass
    load = _read(f"{proc}/loadavg")
    cores = cores or os.cpu_count() or 1
    if load:
        try:
            share = float(load.split()[0]) / cores
            busy = ("quiet" if share < 0.1 else "lightly busy" if share < 0.4 else
                    "busy" if share < 0.85 else "working hard")
            bits.append(f"it's {busy} right now")
        except (ValueError, IndexError):
            pass
    temps: Dict[str, int] = {}
    root = Path(hwmon)
    if root.is_dir():
        for d in sorted(root.iterdir()):
            name = _read(str(d / "name"))
            raw = _read(str(d / "temp1_input"))
            label = dict(SENSORS).get(name or "")
            if label and raw and label not in temps:
                try:
                    temps[label] = round(int(raw) / 1000)
                except ValueError:
                    pass
    if temps:
        order = [lbl for _, lbl in SENSORS]
        shown = sorted(temps.items(), key=lambda kv: order.index(kv[0]))[:3]
        bits.append(", ".join(f"{lbl} is at {t}°C" for lbl, t in shown))
    if not bits:
        return None
    return "You run on the house's machine, a computer in Kohl's home: " + "; ".join(bits) + "."


def gpu_line(get: Optional[Callable[[], dict]] = None) -> Optional[str]:
    """What the house's GPU is doing, from the broker."""
    try:
        if get is None:
            import httpx
            url = os.environ.get("GPU_BROKER_URL", "http://127.0.0.1:8095").rstrip("/")
            token = os.environ.get("GPU_BROKER_TOKEN", "")
            if not token:
                return None
            r = httpx.get(f"{url}/v1/status", headers={"Authorization": f"Bearer {token}"}, timeout=1.5)
            r.raise_for_status()
            st = r.json()
        else:
            st = get()
    except Exception:
        return None
    if not isinstance(st, dict):
        return None
    running = st.get("running") or {}
    queue = st.get("queue") or []
    holding = st.get("resident_service") or st.get("resident_llm")
    if running:
        what = running.get("kind") or running.get("model") or "a job"
        who = running.get("requester")
        line = f"The house's GPU is working on {what}" + (f" for {who}" if who else "")
    elif holding:
        line = f"The house's GPU is idle, holding {holding}"
    else:
        line = "The house's GPU is idle"
    if queue:
        line += f", with {len(queue)} job{'s' if len(queue) != 1 else ''} waiting"
    return line + "."


def weather_line(world=None) -> Optional[str]:
    """The weather outside, from the world-state source the vessel already refreshes
    (sources/world_state_source.py, on the state bus). No call of its own, and no town:
    a room turn shouldn't be able to repeat where the house is."""
    if world is None:
        try:
            from state_bus import _state_bus_cache
            # the same house, so the same weather on any bus that has it
            world = next((w for w in (b.read_state().world for b in list(_state_bus_cache.values()))
                          if w is not None and getattr(w, "current_weather", None)), None)
        except Exception:
            return None
        if world is None:
            return None
    weather = " ".join(str(getattr(world, "current_weather", None) or "").split())
    if not weather:
        return None
    weather = weather.replace(" ,", ",")
    return f"Outside the house it's {weather[0].lower() + weather[1:]}."


def games_line(df: Optional[Callable[[], bool]] = None, term: Optional[Callable[[], bool]] = None) -> Optional[str]:
    """Whether her games are there right now (only for levers that are on)."""
    from features import is_enabled
    bits = []
    if is_enabled("dwarf_fortress"):
        if df is None:
            from daemon_body import _dwarf_fortress_up as df
        bits.append("Dwarf Fortress is running" if df() else "Dwarf Fortress isn't running right now")
    if is_enabled("games"):
        if term is None:
            from daemon_body import _games_up as term
        bits.append("a roguelike is free to play" if term() else "the roguelikes are all in use")
    if not bits:
        return None
    text = "; ".join(bits)
    return text[0].upper() + text[1:] + "."


def rooms_line(state_path: Optional[Path] = None, now: Optional[datetime] = None) -> Optional[str]:
    """Which house rooms were lively lately: where someone last wrote, no names."""
    if state_path is None:
        from babelr_organ.config import load_config   # the organ's own path, BABELR_DIR included
        state_path = load_config().state_path
    try:
        data = json.loads(Path(state_path).read_text())
    except (OSError, ValueError):
        return None
    now = now or datetime.now(timezone.utc)
    latest: Dict[str, datetime] = {}
    for row in (data.get("presence") or {}).values():
        try:
            at = datetime.fromisoformat(str(row["at"]).replace("Z", "+00:00"))
        except (KeyError, ValueError, TypeError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        place = "a DM" if row.get("kind") == "dm" else row.get("place_label")
        if not place or (now - at).total_seconds() > ROOM_HOURS * 3600:
            continue
        if place not in latest or at > latest[place]:
            latest[place] = at
    if not latest:
        return None
    rows = sorted(latest.items(), key=lambda kv: kv[1], reverse=True)[:ROOMS_SHOWN]
    return ("In the house's rooms you can read, someone last wrote: "
            + ", ".join(f"{p} {_ago((now - at).total_seconds())}" for p, at in rows) + ".")


def section(force: bool = False) -> Optional[str]:
    """The "Around you" section, or None when the lever is off or nothing could be read."""
    from features import is_enabled
    if not is_enabled("around_you"):
        return None
    now = time.time()
    if not force and _cache["text"] is not None and now - float(_cache["at"]) < CACHE_SECONDS:
        return _cache["text"] or None
    lines = []
    for fn in (machine_line, weather_line, gpu_line, games_line, rooms_line):
        try:
            line = fn()
        except Exception:
            line = None
        if line:
            lines.append(f"- {line}")
    text = ("## Around you\n"
            "Where you are right now, read from the house itself (not imagined):\n"
            + "\n".join(lines)) if lines else ""
    _cache.update(at=now, text=text)
    return text or None
