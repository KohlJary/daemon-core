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

Step 2 adds DaemonState, the per-daemon view websocket_handlers._state is now: the
process's own daemon reads and writes the same dict as always; another daemon gets its
own layer, and a key that belongs to a daemon (its memory, self-model, managers) never
falls through to the process daemon's. Read it and it raises instead.

Since then: memory (Chroma, c4eca5d2) and most files under DATA_DIR (ca1eb782) are per
daemon, and daemon_factory.build(label) makes a daemon's own managers (its memory,
self-model, people, goals, conversations, ledger) for DaemonState. Not yet per daemon:
its LLM clients and tool executors, the chat entry points, rhythm and budget. Those are the next steps of
the plan (ca1eb782, c4eca5d2, 73e9c66e); until they land, nothing outside tests enters
a context or registers a daemon.
"""
from __future__ import annotations

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from collections.abc import MutableMapping
from typing import Any, Iterable, Iterator, Optional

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


def own_label() -> str:
    """The process's own daemon's label (CASS_DAEMON_LABEL, "cass" when unset)."""
    return os.getenv("CASS_DAEMON_LABEL", "cass")


def other_label() -> Optional[str]:
    """The label of the daemon this work is for, when it isn't the process's own."""
    ref = _current.get()
    if ref is None or ref.label == own_label():
        return None
    return ref.label


_other = other_label


def collection_name(base: str, label: Optional[str] = None) -> str:
    """The Chroma collection `base` for daemon `label` (default: the daemon this work is
    for). The process's own daemon keeps the plain name, so its memory stays exactly
    where it is (Plans c4eca5d2: no migration); any other daemon gets `<base>__<label>`,
    a collection of its own in the same store."""
    if label is None:
        ref = _current.get()
        label = ref.label if ref is not None else None
    if label is None or label == own_label():
        return base
    if not LABEL_RE.match(label):
        raise ValueError(f"not a daemon label: {label!r}")
    return f"{base}__{label}"


def data_dir(label: Optional[str] = None):
    """Where daemon `label`'s files live (default: the daemon this work is for). The
    process's own daemon keeps DATA_DIR itself, so none of its files move (Plans
    ca1eb782); any other daemon gets DATA_DIR/daemons/<label>, laid out the same way
    inside (its self-model graph at <that>/cass/self_model_graph.json, and so on)."""
    from pathlib import Path
    from config import DATA_DIR
    if label is None:
        ref = _current.get()
        label = ref.label if ref is not None else None
    if label is None or label == own_label():
        return Path(DATA_DIR)
    if not LABEL_RE.match(label):
        raise ValueError(f"not a daemon label: {label!r}")
    return Path(DATA_DIR) / "daemons" / label


class DaemonStateMissing(RuntimeError):
    """A daemon's own state was read in its context, and it has none. Not a KeyError
    on purpose: `.get()` must not turn it into None and carry on as if it were fine."""


class DaemonState(MutableMapping):
    """A module's state dict, per daemon.

    Outside any context (or inside use() of the process's own label) every read and
    write goes to `base`, the very dict it was built on, so the process's daemon sees
    exactly what it did before. In another daemon's context:

      - writes go to that daemon's layer, never to base;
      - a key in `scoped` (its memory, self-model, managers: anything that belongs to
        one daemon) comes only from its layer. If its layer doesn't have it, reading it
        raises DaemonStateMissing rather than handing it the process daemon's;
      - any other key (process-wide settings) comes from its layer if set there, else
        from base.
    """

    def __init__(self, base: dict, scoped: Iterable[str]):
        self._base = base
        self._scoped = frozenset(scoped)
        self._layers: dict[str, dict] = {}

    # ── daemons ─────────────────────────────────────────────────────────
    def register(self, label: str, values: dict) -> None:
        """Give daemon `label` its own state (its managers, built for it)."""
        if not LABEL_RE.match(label or ""):
            raise ValueError(f"not a daemon label: {label!r}")
        if label == own_label():
            raise ValueError(f"{label!r} is this process's own daemon; its state is the base")
        self._layers.setdefault(label, {}).update(values)

    def unregister(self, label: str) -> None:
        self._layers.pop(label, None)

    def registered(self) -> list[str]:
        return sorted(self._layers)

    def own(self, label: str, key: str) -> Any:
        """Daemon `label`'s own value for `key`, or None. Only its layer, never base:
        for a caller outside its context that must not be lent the process daemon's."""
        return self._layers.get(label, {}).get(key)

    @property
    def scoped(self) -> frozenset:
        return self._scoped

    # ── the mapping ─────────────────────────────────────────────────────
    def __getitem__(self, key: str) -> Any:
        label = _other()
        if label is None:
            return self._base[key]
        layer = self._layers.get(label, {})
        if key in layer:
            return layer[key]
        if key in self._scoped:
            raise DaemonStateMissing(
                f"daemon {label!r} has no {key!r} of its own (it is never lent the process daemon's)")
        return self._base[key]

    def __setitem__(self, key: str, value: Any) -> None:
        label = _other()
        if label is None:
            self._base[key] = value
        else:
            self._layers.setdefault(label, {})[key] = value

    def __delitem__(self, key: str) -> None:
        label = _other()
        if label is None:
            del self._base[key]
        else:
            del self._layers.get(label, {})[key]

    def __iter__(self) -> Iterator[str]:
        label = _other()
        if label is None:
            return iter(self._base)
        layer = self._layers.get(label, {})
        return iter(list(layer) + [k for k in self._base if k not in layer and k not in self._scoped])

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __contains__(self, key: object) -> bool:
        label = _other()
        if label is None:
            return key in self._base
        layer = self._layers.get(label, {})
        return key in layer or (key in self._base and key not in self._scoped)

    def __repr__(self) -> str:
        return f"DaemonState(own={own_label()!r}, others={self.registered()!r})"
