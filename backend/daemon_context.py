"""Which daemon this work is for (Plans da6eb8e8, "A per-daemon context instead of one
global state"), step 1 of spec/babelr-daemon-frontend.md's multi-daemon work.

The vessel runs one daemon per process: its label and name come from the environment
(CASS_DAEMON_LABEL / CASS_DAEMON_NAME, unset in Kohl's house, so "cass" / "Cass").
This adds a context variable that names a different daemon for the work running inside
it. `database.get_daemon_id()` and `house_identity.daemon_name()` read it first and fall
back to the environment, so:

  - with nothing set, which is every path in the vessel today, nothing changes;
  - inside `with daemon_context.use(label, name):`, that code (and the asyncio tasks
    and to_thread workers it starts, which copy the context) works as that daemon.

Not yet per daemon: the managers built once at startup (websocket_handlers._state),
memory (Chroma), files under DATA_DIR, rhythm and budget. Those are the next steps of
the plan (ca1eb782, c4eca5d2, 73e9c66e); until they land, a second daemon here shares
them, so nothing outside tests enters a context yet.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Iterator, Optional

LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")


@dataclass(frozen=True)
class DaemonRef:
    label: str
    name: str


_current: ContextVar[Optional[DaemonRef]] = ContextVar("daemon_context", default=None)


def current() -> Optional[DaemonRef]:
    """The daemon this work was put in the context of, or None (the process's own)."""
    return _current.get()


@contextmanager
def use(label: str, name: Optional[str] = None) -> Iterator[DaemonRef]:
    """Work inside the block as daemon `label` (created on first use, like the
    process's own). `name` defaults to the label, capitalised."""
    if not LABEL_RE.match(label or ""):
        raise ValueError(f"not a daemon label: {label!r}")
    ref = DaemonRef(label, (name or label.capitalize()).strip())
    token = _current.set(ref)
    try:
        yield ref
    finally:
        _current.reset(token)
