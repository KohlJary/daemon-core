"""
Retrieval provenance: what went into each section of a turn's prompt (plan
"Show the work", phase 1, item 4984fe85).

The session log has always named the prompt's sections ("self_context",
"thymos", ...). This keeps, per section, the items a provider pulled in: a
memory, a journal, a self-observation, a growth edge, a felt state, a letter,
a line of My life lately. Each item is its source, its id where it has one,
and a hash of the text that went in, never the text. The ids point at where
the text already lives; whether an auditor may see the text itself is a
separate question, per daemon (Plans f7ecfd99).

An item is noted when its provider picks it; a provider that clips its
section to a length cap afterwards can clip a noted item's words. The
section's own hash (SystemPrompt.provenance) is of exactly what went in.

How: assemble() opens a collector around each provider (`collecting()`), and
providers call `note()` for each item they put in. Outside a collector `note()`
does nothing, so chat and anything else that calls the same providers is
unchanged. It never fails a turn.

Lever `prompt_provenance`, off in every profile: it's a new record about what
a daemon was given to think with, so it goes on for a daemon with its yes.
"""
from __future__ import annotations

import hashlib
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, List, Optional

LEVER = "prompt_provenance"
MAX_ITEMS = 60          # per section; a runaway provider can't bloat the log
META_CHARS = 80

_SINK: ContextVar[Optional[List[Dict[str, Any]]]] = ContextVar("prompt_provenance_sink", default=None)


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def digest(text: str) -> str:
    """A short sha256 of the text as it went into the prompt."""
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]


def note(source: str, id: Any = None, text: Optional[str] = None, **meta: Any) -> None:
    """Record one item a provider put into the section being built. No-op outside a collector."""
    sink = _SINK.get()
    if sink is None or len(sink) >= MAX_ITEMS:
        return
    try:
        item: Dict[str, Any] = {"source": source}
        if id is not None:
            item["id"] = str(id)
        if text is not None:
            text = str(text)
            item["hash"] = digest(text)
            item["chars"] = len(text)
        for k, v in meta.items():
            if v is None:
                continue
            item[k] = v if isinstance(v, (bool, int, float)) else str(v)[:META_CHARS]
        sink.append(item)
    except Exception:
        return


@contextmanager
def collecting() -> Iterator[List[Dict[str, Any]]]:
    """Collect what note() records inside this block."""
    sink: List[Dict[str, Any]] = []
    token = _SINK.set(sink)
    try:
        yield sink
    finally:
        _SINK.reset(token)
