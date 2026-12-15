"""
Enforced vs voluntary, on the record (plan "An open daemon for testing", item e1abd95e).

A reviewer reading a daemon's records needs to tell what it chose from what it
was made to do. Every place the vessel stops the daemon (a permission denial,
the human's kill switch, a rate limit, a budget, a path it may not touch, a
reach-out held by its rules)
writes one line here, and so does each self-imposed hold (its own self-model
hold). Each line says which: `enforced` true means the system or the human
stopped it; false means the daemon held itself back.

Lines carry the conversation and channel the daemon was in, when there was one
(`turn()`, set by the chat turn), and the autonomous piece it was running in, so
records_export.py can lay each event next to the daemon's own words.

The file is DATA_DIR/records/gates.jsonl, one JSON object per line, appended
only. Writing never raises: a gate that can't be recorded still holds.
"""
from __future__ import annotations

import contextvars
import json
import logging
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

logger = logging.getLogger(__name__)

_turn: contextvars.ContextVar[Optional[Dict[str, Any]]] = contextvars.ContextVar("gates_turn", default=None)
_lock = threading.Lock()


def path() -> Path:
    from config import DATA_DIR
    return Path(DATA_DIR) / "records" / "gates.jsonl"


@contextmanager
def turn(conversation_id: Optional[str], channel: Optional[str] = None,
         user_id: Optional[str] = None) -> Iterator[None]:
    """Everything recorded inside belongs to this turn."""
    token = _turn.set({"conversation_id": conversation_id, "channel": channel, "user_id": user_id})
    try:
        yield
    finally:
        _turn.reset(token)


def record(gate: str, what: str, *, enforced: bool = True, why: str = "",
           detail: Optional[Dict[str, Any]] = None) -> None:
    """One gate event. `gate` names the mechanism (path_policy, autonomy,
    budget, self_model_hold, ...); `what` is what was stopped; `why` the
    reason it gave.

    Only for a daemon whose records were opened (DATA_DIR/records/OPEN, see
    records_export): the gates hold either way, but nothing is written into a
    daemon's data unless that daemon was set up as open."""
    if not path().with_name("OPEN").exists():
        return
    entry: Dict[str, Any] = {
        "at": datetime.now(timezone.utc).isoformat(),
        "gate": gate,
        "enforced": bool(enforced),
        "what": what,
    }
    if why:
        entry["why"] = why
    if detail:
        entry["detail"] = detail
    ctx = _turn.get()
    if ctx:
        entry.update({k: v for k, v in ctx.items() if v})
    try:
        import autonomy
        piece = autonomy.current()
        if piece:
            entry["piece"] = piece
    except ImportError:
        pass
    try:
        p = path()
        with _lock:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    except Exception as e:  # the gate holds whether or not it's written down
        from strict import report_swallowed
        report_swallowed(e, f"gates: couldn't record {gate}")


def read(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    p = path()
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"unreadable": line})
    return out[-limit:] if limit else out
