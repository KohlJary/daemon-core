"""
The human's hand on everything the daemon does on its own: a kill switch, a rate limit and a
plain-text log. Plan "A stranger can run a daemon", phase 2.

Autonomous work runs inside `piece(name)`, set where it starts: a heartbeat job, a Synkratos job,
an action, a session turn, a spell, the Thymos tick, the nightly reach-out. Everything the work
does from there inherits the name (a context variable, so asyncio tasks it starts do too). Every
LLM call goes through llm_caller, which asks `refuse(call_site)` first; outward sends that need no
model (a reach-out delivery) ask `refuse_action(...)`. A chat turn someone started has no piece,
so it is never refused or counted here.

The kill switch is a file the human holds, DATA_DIR/autonomy/STOP: one piece per line, or `all`.
A name also stops everything under it (`heartbeat` stops `heartbeat:job_daily_journal`). It is read
on every check, so it takes effect without a restart, and deleting a line resumes that piece:

    python -m autonomy stop [PIECE]     # all, if no piece is named
    python -m autonomy go [PIECE]       # every piece, if none is named
    python -m autonomy status
    python -m autonomy log [N]

The rate limit: at most AUTONOMY_CALLS_PER_HOUR model calls per piece (its first name: every
`heartbeat:*` job shares one count) in any hour. It comes only from the environment, the human's
config; nothing in the vessel writes it, and there is no call that changes it. With the profile
`full` (how Cass runs) the default is 0, no limit beyond her own budgets, as before; any other
profile gets 60.

The log, DATA_DIR/autonomy/log.txt, gets a line for each call, each refusal and each outward act:
time, piece, what, detail. It rolls over at 5 MB to log.txt.1.
"""
from __future__ import annotations

import contextvars
import os
import sys
import threading
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Deque, Dict, Iterator, List, Optional, Tuple

DEFAULT_CALLS_PER_HOUR = 60
LOG_MAX_BYTES = 5 * 1024 * 1024
HOUR = 3600.0

_pieces: contextvars.ContextVar[Tuple[str, ...]] = contextvars.ContextVar("autonomy_pieces", default=())
_lock = threading.Lock()
_calls: Dict[str, Deque[float]] = defaultdict(deque)
_stop_cache: Dict[str, object] = {"mtime": None, "path": None, "names": frozenset()}


def _dir() -> Path:
    from config import DATA_DIR
    return Path(DATA_DIR) / "autonomy"


def stop_path() -> Path:
    return _dir() / "STOP"


def log_path() -> Path:
    return _dir() / "log.txt"


# ---- which piece is running --------------------------------------------------

@contextmanager
def piece(name: str) -> Iterator[None]:
    """Mark the work inside as the autonomous piece `name` (nested pieces stack)."""
    token = _pieces.set(_pieces.get() + (name,))
    try:
        yield
    finally:
        _pieces.reset(token)


def start(name: str, coro):
    """asyncio.create_task(coro) as the piece `name`: the task keeps the name for its whole life."""
    import asyncio
    with piece(name):
        return asyncio.create_task(coro)


def current() -> Optional[str]:
    """The innermost piece running here, or None in a turn someone started."""
    stack = _pieces.get()
    return stack[-1] if stack else None


# ---- the kill switch ---------------------------------------------------------

def stopped_names() -> frozenset:
    # Read afresh on every check. The names were cached by the file's mtime, and
    # two writes within one timestamp tick (a coarse filesystem clock, or fast
    # successive commands) share an mtime, so `stop` after `stop journal` kept
    # serving ["journal"] and `all` didn't stop everything. The file is a few lines.
    path = stop_path()
    try:
        text = path.read_text()
    except FileNotFoundError:
        return frozenset()
    return frozenset(
        line.split("#", 1)[0].strip() for line in text.splitlines()
        if line.split("#", 1)[0].strip()
    )


def _matches(name: str, stopped: frozenset) -> Optional[str]:
    if "all" in stopped:
        return "all"
    for s in stopped:
        if name == s or name.startswith(s + ":"):
            return s
    return None


def stopped_by(stack: Tuple[str, ...]) -> Optional[str]:
    """The STOP line that stops any piece in `stack`, or None."""
    names = stopped_names()
    if not names:
        return None
    for name in stack:
        hit = _matches(name, names)
        if hit:
            return hit
    return None


# ---- the rate limit ----------------------------------------------------------

def calls_per_hour() -> int:
    raw = os.environ.get("AUTONOMY_CALLS_PER_HOUR", "").strip()
    if raw:
        try:
            return max(0, int(raw))
        except ValueError:
            pass
    import features
    return 0 if features.active_profile() == "full" else DEFAULT_CALLS_PER_HOUR


def _over_limit(root: str, now: float) -> Optional[int]:
    limit = calls_per_hour()
    if not limit:
        return None
    with _lock:
        q = _calls[root]
        while q and now - q[0] >= HOUR:
            q.popleft()
        if len(q) >= limit:
            return limit
        q.append(now)
    return None


# ---- the log -----------------------------------------------------------------

def note(who: str, what: str, detail: str = "") -> None:
    """One line in the human's log. Never raises: the log must not stop the work."""
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_name("log.txt.1"))
        stamp = datetime.now().isoformat(timespec="seconds")
        with path.open("a", encoding="utf-8") as f:
            f.write(f"{stamp}  {who}  {what}" + (f"  {detail}" if detail else "") + "\n")
    except OSError:
        pass


# ---- the checks --------------------------------------------------------------

def _refuse(what: str, detail: str) -> Optional[str]:
    stack = _pieces.get()
    if not stack:
        return None
    who = stack[-1]
    hit = stopped_by(stack)
    if hit:
        note(who, f"stopped {what}", f"{detail}  (STOP: {hit})")
        return f"autonomy: {who} is stopped (STOP has {hit!r}); {what} {detail} not done"
    limit = _over_limit(stack[0].split(":", 1)[0], time.monotonic())
    if limit is not None:
        note(who, f"limited {what}", f"{detail}  ({limit}/hour)")
        return f"autonomy: {who} reached {limit} calls this hour; {what} {detail} not done"
    note(who, what, detail)
    return None


def stopped_here() -> Optional[str]:
    """The STOP line that stops the autonomous work running here, or None (also None in a turn
    someone started). For gates that already have their own way to hold (reach_out.can_send)."""
    return stopped_by(_pieces.get())


def refuse(call_site: str) -> Optional[str]:
    """Why an LLM call for `call_site` can't run now, or None (and it's logged) if it can."""
    return _refuse("llm", call_site)


def refuse_action(action: str, target: str = "") -> Optional[str]:
    """The same for an outward act that needs no model (a delivery, a post)."""
    return _refuse(action, target)


# ---- the human's commands ----------------------------------------------------

def status(log_lines: int = 40) -> Dict[str, object]:
    """What `python -m autonomy status` and `log N` say, as data (the operator tool's read,
    Plans 5a2d9d07). Reads only; pressing STOP stays with the CLI and the file."""
    names = sorted(stopped_names())
    path = log_path()
    lines: List[str] = []
    if log_lines > 0 and path.exists():
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()[-log_lines:]
        except OSError:
            lines = []
    return {"stopped": names, "all_stopped": "all" in names,
            "calls_per_hour": calls_per_hour() or None, "log": lines}


def _write_stop(names: List[str]) -> None:
    path = stop_path()
    if names:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(f"{n}\n" for n in sorted(set(names))))
    else:
        path.unlink(missing_ok=True)


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args.pop(0) if args else "status"
    names = sorted(stopped_names())
    if cmd == "stop":
        _write_stop(names + [args[0] if args else "all"])
        print(f"Stopped: {args[0] if args else 'all'}. Takes effect at the next check; no restart.")
    elif cmd == "go":
        _write_stop([n for n in names if args and n != args[0]])
        print(f"Going again: {args[0] if args else 'everything'}.")
    elif cmd == "status":
        limit = calls_per_hour()
        print("Stopped: " + (", ".join(names) if names else "nothing"))
        print(f"Rate limit: {limit} model calls per piece per hour" if limit else "Rate limit: none")
        print(f"Log: {log_path()}")
    elif cmd == "log":
        n = int(args[0]) if args else 40
        lines = log_path().read_text().splitlines()[-n:] if log_path().exists() else []
        print("\n".join(lines) if lines else "(nothing logged yet)")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
