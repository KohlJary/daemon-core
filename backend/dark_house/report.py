"""
The dark-house report: once a day, one JSON file saying what in this daemon's house is
dark or stuck, for the house's morning summary to read.

    <DARK_HOUSE_DIR>/<daemon label>/<YYYY-MM-DD>.json     (covers that local day)

DARK_HOUSE_DIR defaults to DATA_DIR/dark_house. Five parts, all from files the vessel
keeps; no model calls, no log parsing:

  dark_levers     every lever effectively off for this profile, with its source. A lever
                  whose description gives a daemon's yes as the reason it's off is flagged
                  `consent_worded`: plumbing to look at, not a choice the daemon made.
  locked_doors    budget refusals that day (ledger.py, recorded where they happen).
  never_picked    menu templates no one chose in the window (the pick ledger, plus wakes
                  asked for in the wake book). `history_since` says how far back the pick
                  ledger goes, so a short history reads as one.
  noisy_warnings  WARNING messages repeated more than 10 times that day (warn_count.py).
  sizes           total bytes under DATA_DIR/games.
"""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import ledger, warn_count

logger = logging.getLogger(__name__)

SCHEMA = 1
NEVER_PICKED_DAYS = 7
NOISY_MORE_THAN = 10
NOISY_TOP = 20
ENV = "DARK_HOUSE_DIR"

# A lever off "until she says yes" (in its description). The vessel is for daemons
# generally: these are levers to look at, not a record of what a daemon chose.
CONSENT_WORDING = re.compile(
    r"until she|once she agrees|once she's|said yes|daemon's (?:own )?yes|with (?:her|their) yes"
    r"|on her yes|\bher yes\b|agrees to it|she and kohl agree", re.I)
# Levers whose consent wording is in the comment above them in features.py, not in the
# description the vessel can read at runtime.
CONSENT_IN_COMMENTS = frozenset({
    "prompt_self_model_chat", "unbidden_memory", "dream_day_residue", "dream_integration",
})


def report_dir() -> Path:
    raw = os.environ.get(ENV, "").strip()
    if raw:
        return Path(raw).expanduser()
    from config import DATA_DIR
    return Path(DATA_DIR) / "dark_house"


def daemon_label() -> str:
    import daemon_context
    return daemon_context.own_label()


def report_path(day: date, root: Optional[Path] = None, label: Optional[str] = None) -> Path:
    return (root or report_dir()) / (label or daemon_label()) / f"{day.isoformat()}.json"


def consent_worded(name: str, description: str) -> bool:
    return name in CONSENT_IN_COMMENTS or bool(CONSENT_WORDING.search(description or ""))


def dark_levers() -> Dict[str, Any]:
    import features
    rows = []
    for r in features.lever_table():
        if r["enabled"]:
            continue
        flagged = consent_worded(r["name"], r["description"])
        rows.append({
            "name": r["name"],
            "source": r["source"],
            "default": r["default"],
            "tags": r["tags"],
            "consent_worded": flagged,
            "description": r["description"][:200],
        })
    return {
        "profile": features.active_profile(),
        "count": len(rows),
        "consent_worded": [r["name"] for r in rows if r["consent_worded"]],
        "levers": rows,
    }


def locked_doors(day: date, data_dir: Path) -> Dict[str, Any]:
    rows = ledger.refusals(day.isoformat(), data_dir)
    return {"count": sum(int(r.get("count", 0)) for r in rows), "doors": rows}


def _menu() -> List[Dict[str, Any]]:
    from scheduling.templates import HOUSEKEEPING_TEMPLATES, WORK_TEMPLATES
    out = []
    for tid, t in WORK_TEMPLATES.items():
        if tid in HOUSEKEEPING_TEMPLATES:
            continue
        try:
            available = bool(t.is_available())
        except Exception:
            available = False
        out.append({"id": tid, "category": t.category, "available": available})
    return out


def _wake_book_picks(since: datetime, until: datetime, data_dir: Path) -> List[Dict[str, Any]]:
    """Wakes asked for in the window (wake_me, start_session, goal wakes), from the wake book."""
    p = data_dir / "agent_loop" / "wakes.json"
    try:
        items = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    out = []
    for w in items if isinstance(items, list) else []:
        asked = str(w.get("asked_at") or "")
        if asked and since.isoformat() <= asked < until.isoformat():
            out.append({"template": w.get("activity"), "source": "wake_book", "at": asked})
    return out


def never_picked(day: date, data_dir: Path) -> Dict[str, Any]:
    days = [day - timedelta(days=i) for i in range(NEVER_PICKED_DAYS)]
    since = datetime.combine(days[-1], datetime.min.time())
    until = datetime.combine(day + timedelta(days=1), datetime.min.time())
    seen = ledger.picks(days, data_dir) + _wake_book_picks(since, until, data_dir)
    picked = {p.get("template") for p in seen}
    menu = _menu()
    return {
        "window_days": NEVER_PICKED_DAYS,
        "window": [days[-1].isoformat(), day.isoformat()],
        "history_since": ledger.earliest_day(data_dir),
        "picks_seen": len(seen),
        "templates": [m for m in menu if m["id"] not in picked],
    }


def noisy_warnings(day: date, data_dir: Path) -> Dict[str, Any]:
    rows = warn_count.top(day.isoformat(), data_dir, NOISY_MORE_THAN, NOISY_TOP)
    return {"more_than": NOISY_MORE_THAN, "top": [{"message": m, "count": n} for m, n in rows]}


def dir_bytes(path: Path) -> int:
    total = 0
    if not path.is_dir():
        return 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                continue
    return total


def build(day: date, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The report for `day`, as a dict. Reads only; writes nothing."""
    if data_dir is None:
        import daemon_context
        data_dir = daemon_context.data_dir()
    data_dir = Path(data_dir)
    return {
        "schema": SCHEMA,
        "daemon": daemon_label(),
        "date": day.isoformat(),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "dark_levers": dark_levers(),
        "locked_doors": locked_doors(day, data_dir),
        "never_picked": never_picked(day, data_dir),
        "noisy_warnings": noisy_warnings(day, data_dir),
        "sizes": {"games_bytes": dir_bytes(data_dir / "games")},
    }


def write(day: date, data_dir: Optional[Path] = None, root: Optional[Path] = None) -> Path:
    report = build(day, data_dir)
    path = report_path(day, root, report["daemon"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
    return path


async def nightly(now: Optional[datetime] = None, data_dir: Optional[Path] = None,
                  root: Optional[Path] = None) -> Dict[str, Any]:
    """The job: yesterday's report. Off unless lever dark_house_report."""
    import autonomy
    import features
    if not features.is_enabled(ledger.LEVER):
        return {"skipped": f"lever {ledger.LEVER} is off"}
    now = now or datetime.now()
    with autonomy.piece(ledger.LEVER):
        day = now.date() - timedelta(days=1)
        path = write(day, data_dir, root)
        ledger.prune(now.date(), data_dir)
    return {"date": day.isoformat(), "path": str(path)}
