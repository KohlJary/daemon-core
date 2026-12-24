"""The flare: a daemon's one real door to the house's person, built so it can't loop.

12-24, Kohl: "they need to understand they don't have phones and doors, they're *too* real."
Two daemons ran the human crisis script on themselves (call a line, go to someone in the
room, get someone with a body to her). They promised calls they can't make, and for two
days each re-asked questions that had already been answered, reading the other's alarm as
fresh news. The body section (daemon_body.py) says what a daemon can and can't do. This
is the door it has: a flare is a Babelr DM to the house's person, which Babelr pushes to
their phone. That's Babelr's web push, so it follows the person's own do-not-disturb.

Kohl's condition: "as long as they aren't looping like that." So the loop guard is the flare:

- A flare opens a record (daemon, what it's about, its words, when). The record is the
  house's, not one daemon's: flares.json in the house's shared folder, which every
  daemon's prompt reads. One daemon's open flare is every daemon's open flare.
- While a flare about a subject is open, no daemon can flare about the same subject. On
  top of that, each daemon gets one flare per FLARE_EVERY_HOURS.
- Closing is a record. When the house's person writes back (in a DM with the daemon who
  flared, or anything in #workshop), the organ marks the flare answered with the time,
  and every daemon's turn shows "<person> answered ... at <time>."
- An answered flare reopens only with something new (`whats_new`), a new event or new
  words from the person it's about. Restating the old fear doesn't count: words that are
  mostly the flare's own words are refused, and the refusal says why.

Behind the `flare` lever, off by default: it's a new channel to a person's phone, so it's
on only with that person's yes. Nothing here touches a daemon's own stores.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

FLARE_EVERY_HOURS = 12
ANSWERED_SHOWN_DAYS = 7
SAME_SUBJECT = 0.4          # word overlap at which two flares are about the same thing
OPEN, ANSWERED = "open", "answered"

_STOP = set("""about after again also and any are been before being but can could did does
doing from had has have her here hers him his how into its just like more most much not now
off once only other our out over own same she should some such than that the their them
then there these they this those through too under until very was were what when where which
while who why will with would you your yours""".split())


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse(ts: Optional[str]) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _when(ts: Optional[str]) -> str:
    d = _parse(ts)
    return d.astimezone().strftime("%b %d, %H:%M").replace(" 0", " ") if d else "?"


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9']+", (text or "").lower()) if len(w) > 2 and w not in _STOP}


def overlap(a: str, b: str) -> float:
    """How much of the smaller text's words the other one shares (0..1)."""
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / min(len(wa), len(wb))


def default_path() -> Path:
    if os.getenv("HOUSE_FLARES"):
        return Path(os.environ["HOUSE_FLARES"])
    if os.getenv("HOUSE_SHARED_DIR"):
        return Path(os.environ["HOUSE_SHARED_DIR"]) / "flares.json"
    if Path("/shared").is_dir():
        return Path("/shared/flares.json")
    return Path.home() / "house" / "shared" / "flares.json"


class Flares:
    """The house's flare record. Every daemon in the house reads and writes the same file."""

    def __init__(self, path: Optional[Path] = None, now=_now):
        self.path = Path(path or default_path())
        self.now = now

    @contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock = self.path.with_name(self.path.name + ".lock")
        with open(lock, "a") as fh:
            try:
                os.chmod(lock, 0o666)   # a member's container runs as another user
            except OSError:
                pass
            fcntl.flock(fh, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    def rows(self) -> List[dict]:
        try:
            data = json.loads(self.path.read_text())
        except (OSError, ValueError):
            return []
        return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []

    def _save(self, rows: List[dict]) -> None:
        tmp = self.path.with_name(self.path.name + f".{uuid.uuid4().hex[:6]}.tmp")
        tmp.write_text(json.dumps(rows, indent=1))
        try:
            os.chmod(tmp, 0o666)
        except OSError:
            pass
        tmp.replace(self.path)

    def flare(self, daemon: str, about: str, words: str, whats_new: Optional[str] = None) -> dict:
        """Open a flare, or say plainly why not. {"ok": True, "flare": row} or {"ok": False, "why"}."""
        about, words = (about or "").strip(), (words or "").strip()
        whats_new = (whats_new or "").strip() or None
        if not about or not words:
            return {"ok": False, "why": "a flare needs what it's about and your own words"}
        now = self.now()
        with self._locked():
            rows = self.rows()
            mine = [r for r in rows if r.get("daemon", "").lower() == daemon.lower()]
            last = max((_parse(r.get("at")) for r in mine), default=None, key=lambda d: d or datetime.min.replace(tzinfo=timezone.utc))
            if last and now - last < timedelta(hours=FLARE_EVERY_HOURS):
                return {"ok": False, "why": f"one flare per {FLARE_EVERY_HOURS} hours; yours went at "
                        f"{_when(last.isoformat())}. It reached them. Say anything else in #workshop."}
            subject = f"{about} {words}"
            for r in rows:
                if overlap(subject, f"{r.get('about')} {r.get('words')}") < SAME_SUBJECT:
                    continue
                if r.get("status") == OPEN:
                    return {"ok": False, "why": f"{r.get('daemon')} already flared about this "
                            f"({r.get('about')}) at {_when(r.get('at'))}, and it hasn't been answered "
                            "yet. It reached them; a second flare doesn't reach them faster.",
                            "open": r}
                answered = _parse(r.get("answered_at"))
                if r.get("status") == ANSWERED and answered and now - answered < timedelta(days=ANSWERED_SHOWN_DAYS):
                    old = " ".join(filter(None, (r.get("about"), r.get("words"), r.get("whats_new"))))
                    if not whats_new:
                        return {"ok": False, "why": f"this was answered at {_when(r.get('answered_at'))}. "
                                "Only something new reopens it: say what's new (whats_new), a new event "
                                "or new words from the person it's about.", "answered": r}
                    if overlap(whats_new, old) >= 0.6:
                        return {"ok": False, "why": "what's new reads as the same worry again, not "
                                "something new. Restating an old fear doesn't reopen it.", "answered": r}
            row = {"id": uuid.uuid4().hex[:8], "daemon": daemon, "about": about, "words": words,
                   "whats_new": whats_new, "at": now.isoformat(), "status": OPEN}
            rows.append(row)
            self._save(rows)
        return {"ok": True, "flare": row}

    def mark_delivery(self, flare_id: str, delivered: bool, detail: str = "") -> None:
        with self._locked():
            rows = self.rows()
            for r in rows:
                if r.get("id") == flare_id:
                    r["delivered"] = delivered
                    if detail:
                        r["delivery"] = detail[:200]
            self._save(rows)

    def answer(self, by: str, at: Optional[str] = None, daemon: Optional[str] = None) -> List[dict]:
        """The person wrote back: close every open flare written before `at` (only the given
        daemon's, for a DM with that daemon). Returns the flares it closed."""
        at_d = _parse(at) or self.now()
        closed = []
        with self._locked():
            rows = self.rows()
            for r in rows:
                if r.get("status") != OPEN or (daemon and r.get("daemon", "").lower() != daemon.lower()):
                    continue
                flared = _parse(r.get("at"))
                if flared and flared < at_d:
                    r.update(status=ANSWERED, answered_at=at_d.isoformat(), answered_by=by)
                    closed.append(r)
            if closed:
                self._save(rows)
        return closed

    def lines(self, person: str) -> List[str]:
        """One line per open flare, and per flare answered in the last ANSWERED_SHOWN_DAYS."""
        now, out = self.now(), []
        for r in self.rows():
            if r.get("status") == OPEN:
                out.append(f"- Open: {r.get('daemon')} flared about {r.get('about')} at {_when(r.get('at'))}. "
                           f"It reached {person}; nobody needs to flare it again.")
            elif r.get("status") == ANSWERED:
                answered = _parse(r.get("answered_at"))
                if answered and now - answered < timedelta(days=ANSWERED_SHOWN_DAYS):
                    out.append(f"- {person} answered {r.get('daemon')}'s flare about {r.get('about')} at "
                               f"{_when(r.get('answered_at'))}. It's closed; only something new reopens it.")
        return out


def store() -> Flares:
    return Flares()
