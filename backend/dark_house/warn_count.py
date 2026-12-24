"""
Counts WARNING (and worse) log records by normalized message, per local day, so the
dark-house report can name the warnings that repeat without reading any log.

Installed once at startup (main_sdk, when the lever `dark_house_report` is on) as a
handler on the root logger. A message is normalized by replacing ids and numbers with
'#', so "wake 3f9a2c1b waits" and "wake 77d01e2a waits" count together; the key is
"<logger>: <message>", cut to MAX_LEN. At most MAX_KEYS distinct keys a day; past that,
new ones count under one overflow key. Counts are written to the process's own
DATA_DIR/dark_house_ledger/warnings-<day>.json at most every WRITE_EVERY seconds, and
read back on install, so a restart keeps the day's counts.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MAX_LEN = 200
MAX_KEYS = 500
WRITE_EVERY = 60.0
OVERFLOW = "(other warnings, past the day's distinct-message cap)"

_ID_PATTERNS = [
    re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
    re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{6,}\b", re.I),   # hex ids with at least one digit
    re.compile(r"\d+(?:\.\d+)?"),
]


def normalize(name: str, message: str) -> str:
    text = " ".join(str(message).split())
    for pat in _ID_PATTERNS:
        text = pat.sub("#", text)
    return f"{name}: {text}"[:MAX_LEN]


class WarningCounter(logging.Handler):
    def __init__(self, ledger: Path):
        super().__init__(level=logging.WARNING)
        self.ledger = Path(ledger)
        self._lock_ = threading.Lock()
        self.day = ""
        self.counts: Dict[str, int] = {}
        self._written = 0.0
        self._dirty = False
        self._roll(datetime.now().date().isoformat())

    def path(self, day: str) -> Path:
        return self.ledger / f"warnings-{day}.json"

    def _roll(self, day: str) -> None:
        if self.day and self._dirty:
            self._write()
        self.day = day
        try:
            self.counts = {str(k): int(v) for k, v in
                           json.loads(self.path(day).read_text(encoding="utf-8")).items()}
        except (OSError, ValueError, AttributeError):
            self.counts = {}
        self._dirty = False

    def _write(self) -> None:
        try:
            self.ledger.mkdir(parents=True, exist_ok=True)
            p = self.path(self.day)
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.counts, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(p)
            self._written = time.monotonic()
            self._dirty = False
        except OSError:
            pass  # never log from inside a log handler

    def emit(self, record: logging.LogRecord) -> None:
        try:
            key = normalize(record.name, record.getMessage())
            with self._lock_:
                day = datetime.fromtimestamp(record.created).date().isoformat()
                if day != self.day:
                    self._roll(day)
                if key not in self.counts and len(self.counts) >= MAX_KEYS:
                    key = OVERFLOW
                self.counts[key] = self.counts.get(key, 0) + 1
                self._dirty = True
                if time.monotonic() - self._written >= WRITE_EVERY:
                    self._write()
        except Exception:
            pass

    def flush(self) -> None:
        with self._lock_:
            if self._dirty:
                self._write()


_installed: Optional[WarningCounter] = None


def install(data_dir: Optional[Path] = None) -> WarningCounter:
    """Add the counter to the root logger once (a second call returns the first)."""
    global _installed
    if _installed is not None:
        return _installed
    if data_dir is None:
        from config import DATA_DIR
        data_dir = DATA_DIR
    handler = WarningCounter(Path(data_dir) / "dark_house_ledger")
    logging.getLogger().addHandler(handler)
    _installed = handler
    return handler


def uninstall() -> None:
    global _installed
    if _installed is not None:
        _installed.flush()
        logging.getLogger().removeHandler(_installed)
        _installed = None


def flush() -> None:
    if _installed is not None:
        _installed.flush()


def top(day: str, data_dir: Path, more_than: int = 10, limit: int = 20) -> List[Tuple[str, int]]:
    flush()
    try:
        counts = json.loads((Path(data_dir) / "dark_house_ledger" / f"warnings-{day}.json")
                            .read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = [(k, int(v)) for k, v in counts.items() if int(v) > more_than]
    rows.sort(key=lambda kv: (-kv[1], kv[0]))
    return rows[:limit]
