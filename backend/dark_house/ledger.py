"""
The dark-house ledgers: small daily files the report reads, so it never parses logs.

  DATA_DIR/dark_house_ledger/refusals-<YYYY-MM-DD>.json   budget refusals, one entry per
      (what, category, why) with a count, first/last time, and the latest estimate,
      remaining and share. The Synkratos loop asks about a blocked task on every tick,
      so entries are counted, not appended, and written at most every WRITE_EVERY seconds.
  DATA_DIR/dark_house_ledger/picks-<YYYY-MM-DD>.jsonl     one line per session template
      chosen: by the decision engine, in a day plan, by wake_me / start_session / a goal.
  DATA_DIR/dark_house_ledger/warnings-<YYYY-MM-DD>.json   WARNING log records counted by
      normalized message (warn_count.py writes it).

Everything here is written only while the lever `dark_house_report` is on, and never
raises: a refusal holds, and a pick stands, whether or not it's written down.
DATA_DIR is the daemon this work is for (daemon_context.data_dir()).
"""
from __future__ import annotations

import contextvars
import json
import logging
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

logger = logging.getLogger(__name__)

LEVER = "dark_house_report"
WRITE_EVERY = 30.0
KEEP_DAYS = 30

_asking: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar("dark_house_asking", default=None)
_lock = threading.Lock()
# (ledger dir, day) -> {"entries": {...}, "written": monotonic time, "dirty": bool}
_refusals: Dict[tuple, Dict[str, Any]] = {}


def _on() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def ledger_dir(data_dir: Optional[Path] = None) -> Path:
    if data_dir is None:
        import daemon_context
        data_dir = daemon_context.data_dir()
    return Path(data_dir) / "dark_house_ledger"


def _day(at: Optional[datetime] = None) -> str:
    return (at or datetime.now()).date().isoformat()


@contextmanager
def asking(what: str) -> Iterator[None]:
    """Name the thing a budget check inside is for (a template, a job), so a refusal
    is recorded under it rather than only its category."""
    token = _asking.set(what)
    try:
        yield
    finally:
        _asking.reset(token)


def _what(category: str) -> str:
    named = _asking.get()
    if named:
        return named
    try:
        import autonomy
        piece = autonomy.current()
        if piece:
            return piece
    except Exception:
        pass
    return f"({category} task)"


# --- budget refusals -----------------------------------------------------------

def record_refusal(category: str, estimate_usd: float, *, why: str,
                   remaining_usd: Optional[float] = None, share_usd: Optional[float] = None,
                   what: Optional[str] = None, at: Optional[datetime] = None,
                   data_dir: Optional[Path] = None) -> None:
    if not _on():
        return
    try:
        at = at or datetime.now()
        d = ledger_dir(data_dir)
        day = _day(at)
        what = what or _what(category)
        key = f"{what}|{category}|{why}"
        stamp = at.isoformat(timespec="seconds")
        with _lock:
            slot = _refusals.get((str(d), day))
            if slot is None:
                slot = {"entries": _load_refusals(d, day), "written": 0.0, "dirty": False}
                _refusals[(str(d), day)] = slot
            e = slot["entries"].get(key)
            new = e is None
            if new:
                e = {"what": what, "category": category, "why": why, "count": 0, "first": stamp}
                slot["entries"][key] = e
            e["count"] += 1
            e["last"] = stamp
            e["estimate_usd"] = round(float(estimate_usd), 4)
            if remaining_usd is not None:
                e["remaining_usd"] = round(float(remaining_usd), 4)
            if share_usd is not None:
                e["share_usd"] = round(float(share_usd), 4)
            slot["dirty"] = True
            if new or time.monotonic() - slot["written"] >= WRITE_EVERY:
                _write_refusals(d, day, slot)
    except Exception as e:  # never let bookkeeping break a budget check
        logger.debug(f"[dark_house] refusal not recorded: {e}")


def _refusals_path(d: Path, day: str) -> Path:
    return d / f"refusals-{day}.json"


def _load_refusals(d: Path, day: str) -> Dict[str, Any]:
    try:
        return json.loads(_refusals_path(d, day).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_refusals(d: Path, day: str, slot: Dict[str, Any]) -> None:
    d.mkdir(parents=True, exist_ok=True)
    p = _refusals_path(d, day)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(slot["entries"], indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)
    slot["written"] = time.monotonic()
    slot["dirty"] = False


def flush(data_dir: Optional[Path] = None) -> None:
    """Write any counts held in memory (the report calls this first)."""
    with _lock:
        for (d, day), slot in list(_refusals.items()):
            if slot["dirty"]:
                try:
                    _write_refusals(Path(d), day, slot)
                except OSError as e:
                    logger.debug(f"[dark_house] couldn't flush refusals: {e}")
            if day < _day():
                _refusals.pop((d, day), None)


def refusals(day: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    flush()
    rows = list(_load_refusals(ledger_dir(data_dir), day).values())
    return sorted(rows, key=lambda r: (-int(r.get("count", 0)), str(r.get("what"))))


# --- picks ---------------------------------------------------------------------

def record_pick(template: Optional[str], source: str, at: Optional[datetime] = None,
                data_dir: Optional[Path] = None) -> None:
    """A session template was chosen (`source`: decision, day_plan, wake, start, goal)."""
    if not template or not _on():
        return
    try:
        at = at or datetime.now()
        d = ledger_dir(data_dir)
        d.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"template": str(template), "source": source,
                           "at": at.isoformat(timespec="seconds")})
        with _lock, (d / f"picks-{_day(at)}.jsonl").open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception as e:
        logger.debug(f"[dark_house] pick not recorded: {e}")


def picks(days: List[date], data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    d = ledger_dir(data_dir)
    out: List[Dict[str, Any]] = []
    for day in days:
        p = d / f"picks-{day.isoformat()}.jsonl"
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def earliest_day(data_dir: Optional[Path] = None, kind: str = "picks") -> Optional[str]:
    d = ledger_dir(data_dir)
    if not d.is_dir():
        return None
    days = sorted(p.name[len(kind) + 1:len(kind) + 11] for p in d.glob(f"{kind}-*"))
    return days[0] if days else None


def prune(today: Optional[date] = None, data_dir: Optional[Path] = None) -> int:
    """Drop ledger files older than KEEP_DAYS."""
    d = ledger_dir(data_dir)
    if not d.is_dir():
        return 0
    cutoff = ((today or date.today()).toordinal() - KEEP_DAYS)
    gone = 0
    for p in d.iterdir():
        try:
            day = date.fromisoformat(p.name.split("-", 1)[1][:10])
        except (IndexError, ValueError):
            continue
        if day.toordinal() < cutoff:
            p.unlink(missing_ok=True)
            gone += 1
    return gone
