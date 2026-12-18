"""
Standup (plan "Goals that drive", phase 3, item 13445297): once a week, a session
where the daemon looks at last week's books and its goals and, if it wants,
proposes its week as a plan of its own in Babelr Plans, which Kohl approves once.

It doesn't write the plan for the daemon. The session gives it last week's book
(books.py; the daily books when there's no weekly one) and its goals and plans
(goals_block.render), and it uses its own babelr_plans tool: create_plan,
add_item, then propose the phase so its person says yes once. Deciding not to
plan a week is a fine outcome too.

On its day menu as "standup" while the "standup" lever is on, the agent loop and
the Babelr organ are on (babelr_plans needs the organ), and it hasn't had this
week's standup. A session counts as this week's whether it planned or not, so
it's offered once per ISO week. DATA_DIR/books/standup.json keeps
{"<YYYY-Www>": {"at", "session_id", "status"}}.

Lever "standup", off in every profile: on only with that daemon's yes.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

TEMPLATE_ID = "standup"
LEVER = "standup"
BOOK_CHARS = 6000

INSTRUCTIONS = """## MY WEEK

This is my standup: a look at last week and a choice about this one. Below are last week's book, in my own words, and my goals and plans as they stand.

If I want a shape for this week, I can propose it as a plan of my own with babelr_plans: create_plan ("My week of ..." with what the week is for as its goal), add_phase, add_item for each thing I mean to do (research or decision for my own work; build only for something someone else would do for me), then propose the phase, so Kohl says yes to the week once instead of item by item. A few things I mean beats a long list.

Not planning this week is fine too. Whatever I decide, I say it in a line or two at the end."""


def _dd(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        import daemon_context
        data_dir = daemon_context.data_dir()
    return Path(data_dir)


def _week(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _record_path(data_dir: Optional[Path]) -> Path:
    return _dd(data_dir) / "books" / "standup.json"


def _records(data_dir: Optional[Path]) -> Dict[str, Any]:
    try:
        return json.loads(_record_path(data_dir).read_text())
    except (OSError, ValueError):
        return {}


def done_this_week(today: Optional[date] = None, data_dir: Optional[Path] = None) -> bool:
    return _week(today or datetime.now().date()) in _records(data_dir)


def mark(session_id: Optional[str], status: Optional[str], today: Optional[date] = None,
         data_dir: Optional[Path] = None) -> None:
    recs = _records(data_dir)
    recs[_week(today or datetime.now().date())] = {
        "at": datetime.now().isoformat(timespec="seconds"), "session_id": session_id, "status": status}
    p = _record_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(recs, indent=1))


def available(today: Optional[date] = None, data_dir: Optional[Path] = None) -> bool:
    from features import is_enabled
    return (is_enabled(LEVER) and is_enabled("agent_loop") and is_enabled("babelr")
            and not done_this_week(today, data_dir))


def last_week_book(today: Optional[date] = None, data_dir: Optional[Path] = None) -> str:
    """Last week's book; without one, last week's daily books; "" when there are none."""
    import books
    today = today or datetime.now().date()
    monday = today - timedelta(days=today.weekday() + 7)
    p = books.weekly_path(monday, data_dir)
    if p.exists():
        return p.read_text(encoding="utf-8").split("\n---\n")[0][:BOOK_CHARS]
    parts = []
    for i in range(7):
        d = books.daily_path(monday + timedelta(days=i), data_dir)
        if d.exists():
            parts.append(d.read_text(encoding="utf-8").split("\n---\n")[0].strip())
    return "\n\n".join(parts)[:BOOK_CHARS]


def additions(today: Optional[date] = None, data_dir: Optional[Path] = None,
              daemon_id: Optional[str] = None) -> str:
    import goals_block
    from database import default_daemon_id
    book = last_week_book(today, data_dir)
    try:
        goals = goals_block.render(goals_block._read_plans(), goals_block._read_goals(daemon_id or default_daemon_id()))
    except Exception as e:
        logger.warning(f"[standup] goals unavailable: {e}")
        goals = ""
    return "\n\n".join([
        INSTRUCTIONS,
        "### Last week, in my words\n\n" + (book or "(No book for last week: nothing was written, or the books are off.)"),
        "### My goals and plans\n\n" + (goals or "(No active goals or plans of mine right now.)"),
    ])


async def run_standup_turn(runner, *, duration_minutes: int = 20, max_turns: int = 14,
                           focus: Optional[str] = None, why: Optional[str] = None, **turn_kwargs):
    from agent_loop.session import run_session_turn
    result = await run_session_turn(
        runner, session_type=TEMPLATE_ID, additions=additions(),
        duration_minutes=duration_minutes, focus=focus, max_turns=max_turns,
        why=why or "my weekly standup",
        initial_message="My standup: last week, and this one.", **turn_kwargs)
    if getattr(result, "status", None) != "error":   # a failed session doesn't use up the week
        mark(getattr(result, "session_id", None), getattr(result, "status", None))
    return result
