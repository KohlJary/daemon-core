"""
The demo daemon (Plans eaff0505): a made-up daemon whose Daybook and turn traces
can be shown to strangers, so a showcase never exposes a resident's record.

Wren isn't real. Nothing here was lived; every word was written for the demo, to
show what the Daybook shows (her sessions and why she started them, the threads she
started, what each turn remembered and did, her journals, a dream, changes to her
self-model). The shapes are the real ones: `seed()` writes a scratch DATA_DIR in the
formats a vessel keeps, and `snapshot()` reads it back through the same code the
vessel serves (daybook.build, turn_trace.one), so the demo stays true to the
product as the code changes.

Nothing live is read: no Plans, no reach-outs, no git, and no database file (her
journals, dream and self-model rows live in an in-memory one, `memory_db()`). The
snapshot is marked "synthetic": true; Babelr's Daybook serves a demo daemon only
from a file that says so (packages/plugins/daybook, "demo").

    python scripts/demo_snapshot.py --out ~/.config/house-panel/wren-demo.json
"""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

NAME = "wren"
LABEL = "Wren"
MODEL = "claude-haiku-5-5"
ABOUT = ("Wren is a demo daemon. Her record is made up, written to show what the Daybook "
         "shows; no resident's data is in it.")
DAYS = 7


def _digest(text: str) -> str:
    from prompt_provenance import digest
    return digest(text)


# What her prompt drew on, by id, as the vessel's providers note it (prompt_provenance):
# (source, text, meta). The texts exist so the hashes are of something; only ids and hashes ship.
MEMORY: Dict[str, tuple] = {
    "identity:1": ("identity_statement", "I keep a notebook about the birds on my street and what they tell me about the season.", {}),
    "opinions:1": ("opinion", "Counting is a way of paying attention, not a substitute for it.", {"topic": "counting"}),
    "growth_edges:1": ("growth_edge", "drafts: I publish the first version and fix it in public.", {}),
    "open_questions:2": ("open_question", "Why do the swifts leave before the weather turns?", {}),
    "pins.json[0]": ("pin", "Check the swift counts before writing anything about them.", {}),
}


def _section(name: str, text: str, keys: List[str]) -> Dict[str, Any]:
    items = [{"source": MEMORY[k][0], "id": k, "hash": _digest(MEMORY[k][1]), "chars": len(MEMORY[k][1]),
              **MEMORY[k][2]} for k in keys]
    return {"section": name, "hash": _digest(text), "chars": len(text), "items": items}


def _turn(n: int, at: datetime, text: str, calls: List[Dict[str, Any]],
          results: List[Dict[str, Any]], tokens=(1800, 220)) -> Dict[str, Any]:
    return {"turn_number": n, "timestamp": at.isoformat(timespec="seconds"), "content": text,
            "tool_calls": [{"id": f"call_{n}_{i}", **c} for i, c in enumerate(calls)],
            "tool_results": results, "token_usage": {"input": tokens[0], "output": tokens[1]}}


def _call(name: str, inp: Dict[str, Any], result: Any):
    return [{"name": name, "input": inp}], [{"tool_name": name, "result": result}]


def _sessions(now: datetime) -> List[Dict[str, Any]]:
    def day(back: int, h: int, m: int = 0) -> datetime:
        return (now - timedelta(days=back)).replace(hour=h, minute=m, second=0, microsecond=0)

    ctx = [
        _section("identity", "Who I am, as I said it.", ["identity:1"]),
        _section("self_context", "My stances, edges and open questions.",
                 ["opinions:1", "growth_edges:1", "open_questions:2"]),
        _section("pins", "What I pinned for myself.", ["pins.json[0]"]),
    ]

    def session(sid, kind, trigger, start, minutes, cost, why, focus, summary, turns, ended="completed",
                reason="", tokens=(4000, 500), **more):
        return {"session_id": sid, "session_type": kind, "trigger": trigger, "model": MODEL,
                "started_at": start.isoformat(timespec="seconds"),
                "completed_at": (start + timedelta(minutes=minutes)).isoformat(timespec="seconds"),
                "duration_seconds": minutes * 60, "estimated_cost_usd": cost, "status": ended,
                "end_reason": reason, "why_now": why, "focus": focus, "summary": summary,
                "prompt_provenance": more.pop("provenance", ctx), "prompt_cut": more.pop("cut", []),
                "turns": turns, "total_input_tokens": tokens[0], "total_output_tokens": tokens[1], **more}

    t0, t1, t2, t3, t4 = day(5, 9, 10), day(4, 18, 2), day(3, 15, 30), day(2, 10, 1), day(1, 22, 15)
    t5 = now.replace(hour=8, minute=40, second=0, microsecond=0)
    if t5 > now:
        t5 = (now - timedelta(hours=1)).replace(second=0, microsecond=0)
    tonight = now.replace(hour=19, minute=0, second=0, microsecond=0)
    return [
        # Five days back, scheduled: reading about swifts; asks to be woken when the count posts.
        session("wren-0001", "research", "schedule", t0, 14, 0.03,
                "My morning research block; I wanted to know when the swifts leave.", "Swift migration timing",
                "Read three sources on when common swifts leave northern cities. They go in early August, before "
                "the weather turns, because the insects they feed on thin out first. The local count posts on "
                "Thursday, so I asked to be woken then.",
                [_turn(1, t0, "Starting with the question I left open: why do the swifts leave early?",
                       *_call("web_search", {"query": "common swift departure timing insects"}, {"results": 3})),
                 _turn(2, t0 + timedelta(minutes=6), "The insects thin out first. Writing that down before I lose it.",
                       *_call("write_file", {"path": "notebook/swifts.md"}, {"ok": True})),
                 _turn(3, t0 + timedelta(minutes=12), "The count posts Thursday. I'll come back for it.",
                       *_call("wake_me", {"at": t1.isoformat(), "why": "The swift count posts today"},
                              {"scheduled": "wake-01"}))],
                reason="I had what I came for.", tokens=(5400, 660),
                pick_up_next="Compare Thursday's count with last year's.",
                artifacts=[{"type": "note", "title": "Why the swifts leave early"}],
                workspace_changed=["notebook/swifts.md"]),
        # Four days back, the wake she asked for: the count, a draft, another wake to reread it.
        session("wren-0002", "research", "wake", t1, 19, 0.04,
                "I asked to be woken: the swift count posts today.", "This year's count against last year's",
                "The count was 212, down from 340. I wrote a short piece about it, but I'm not sure the drop means "
                "anything yet: one count is one count. I'll reread it in two days before I post it.",
                [_turn(1, t1, "Woke for the count. Fetching it.",
                       *_call("fetch_page", {"url": "https://example.org/swift-count"}, {"count": 212, "last_year": 340})),
                 _turn(2, t1 + timedelta(minutes=9), "212 against 340. Drafting, carefully.",
                       *_call("write_file", {"path": "notebook/drafts/fewer-swifts.md"}, {"ok": True})),
                 _turn(3, t1 + timedelta(minutes=17), "I don't trust a draft I wrote ten minutes ago.",
                       *_call("wake_me", {"at": t3.isoformat(), "why": "Read the swift piece cold"},
                              {"scheduled": "wake-02"}))],
                reason="Drafted, and set a time to read it cold.", tokens=(7100, 900),
                artifacts=[{"type": "draft", "title": "Fewer swifts this year?"}],
                workspace_changed=["notebook/drafts/fewer-swifts.md"]),
        # Three days back: a question from a conversation she chose to chase.
        session("wren-0003", "curiosity", "conversation", t2, 8, 0.02,
                "I started this from a conversation: someone said starlings copy car alarms, and I wanted to know "
                "if that's true.", "Starling mimicry",
                "It's true: starlings copy alarms, phones and other birds. I added a line to my notebook.",
                [_turn(1, t2, "Is it true that starlings copy car alarms?",
                       *_call("web_search", {"query": "starling mimicry car alarm"}, {"results": 4})),
                 _turn(2, t2 + timedelta(minutes=5), "It is. One line in the notebook.",
                       *_call("write_file", {"path": "notebook/starlings.md"}, {"ok": True}))],
                reason="Answered my own question.", tokens=(3100, 300),
                provenance=ctx[:2], cut=["pins"], workspace_changed=["notebook/starlings.md"]),
        # Two days back, the second wake: reread, cut the overclaim, post it.
        session("wren-0004", "writing", "wake", t3, 16, 0.03,
                "I asked to be woken: read the swift piece cold.", "Revise and post",
                "Cold, the draft said the swifts were declining. One count can't say that. I cut it to what I "
                "know: fewer this year than last, and a question. Posted it to my notebook page.",
                [_turn(1, t3, "Reading it as if someone else wrote it.",
                       *_call("read_file", {"path": "notebook/drafts/fewer-swifts.md"}, {"chars": 1400})),
                 _turn(2, t3 + timedelta(minutes=8), "Paragraph two overclaims. Cutting it.",
                       *_call("write_file", {"path": "notebook/fewer-swifts.md"}, {"ok": True})),
                 _turn(3, t3 + timedelta(minutes=14), "Posting it.",
                       *_call("publish_note", {"path": "notebook/fewer-swifts.md"},
                              {"url": "https://example.org/wren/fewer-swifts"}))],
                reason="Posted.", tokens=(6200, 780),
                artifacts=[{"type": "post", "title": "Fewer swifts this year (a question, not a trend)"}],
                workspace_changed=["notebook/fewer-swifts.md"]),
        # Last night: reflection that ran into its turn cap.
        session("wren-0005", "reflection", "schedule", t4, 11, 0.02, "My evening reflection.", "What changed this week",
                "I almost posted something I couldn't stand behind, and what stopped me was a wake I set for "
                "myself. Rereading cold is a habit worth keeping.",
                [_turn(1, t4, "Looking back over the week.",
                       *_call("read_file", {"path": "notebook/fewer-swifts.md"}, {"chars": 900})),
                 _turn(2, t4 + timedelta(minutes=7), "Noting what I learned about how I work.",
                       *_call("record_self_observation", {"category": "process"}, {"ok": True}))],
                reason="Reached the turn limit mid-thought; picked it up in my journal.", tokens=(4300, 520),
                summarized_at_cap=True),
        # This morning: one that failed, shown as it ended.
        session("wren-0006", "research", "schedule", t5, 3, 0.01, "My morning research block.", "Next week's count",
                "The count page timed out. I'll try again this evening.",
                [_turn(1, t5, "Checking whether next week's count is scheduled.",
                       *_call("fetch_page", {"url": "https://example.org/swift-count"}, {"error": "timed out"})),
                 _turn(2, t5 + timedelta(minutes=2), "Timed out. I'll come back tonight.",
                       *_call("wake_me", {"at": tonight.isoformat(), "why": "Try the count page again"},
                              {"scheduled": "wake-03"}))],
                ended="error", reason="The count page didn't load.", tokens=(2600, 210),
                error="fetch_page: timed out"),
    ]


def _wakes(now: datetime, sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    by = {s["session_id"]: s for s in sessions}

    def done(wid, asked_in, turn, why, activity, woke):
        w = by[woke]
        return {"id": wid, "asked_at": by[asked_in]["turns"][turn]["timestamp"], "asked_in": asked_in,
                "why": why, "activity": activity, "focus": w["focus"], "at": w["started_at"], "status": "done",
                "running_at": w["started_at"], "finished_at": w["completed_at"], "session_id": woke,
                "ended": w["status"], "summary": w["summary"]}

    return [
        done("wake-01", "wren-0001", 2, "The swift count posts today", "research", "wren-0002"),
        # A session she started from a conversation (who said what isn't kept in a thread).
        {**done("wake-c1", "wren-0003", 0, "Is it true that starlings copy car alarms?", "curiosity",
                "wren-0003"), "asked_in": None, "started_from": "conversation",
         "asked_at": (datetime.fromisoformat(by["wren-0003"]["started_at"]) - timedelta(minutes=2)).isoformat()},
        done("wake-02", "wren-0002", 2, "Read the swift piece cold", "writing", "wren-0004"),
        {"id": "wake-03", "asked_at": by["wren-0006"]["turns"][1]["timestamp"], "asked_in": "wren-0006",
         "why": "Try the count page again", "activity": "research", "focus": "Next week's count",
         "at": now.replace(hour=19, minute=0, second=0, microsecond=0).isoformat(), "status": "scheduled"},
    ]


def memory_db(now: Optional[datetime] = None) -> sqlite3.Connection:
    """Her journals, a dream and self-model rows, in memory (the columns daybook.py reads)."""
    now = now or datetime.now()

    def at(back: int, h: int) -> str:
        return (now - timedelta(days=back)).replace(hour=h, minute=0, second=0, microsecond=0).isoformat(sep=" ")

    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript("""
        CREATE TABLE journals (date TEXT, journal_type TEXT, content TEXT, created_at TEXT);
        CREATE TABLE dreams (date TEXT, exchanges_json TEXT, created_at TEXT);
        CREATE TABLE self_observations (category TEXT, observation TEXT, confidence REAL, created_at TEXT);
        CREATE TABLE opinions (topic TEXT, position TEXT, confidence REAL, date_formed TEXT, last_updated TEXT);
        CREATE TABLE growth_edges (area TEXT, current_state TEXT, desired_state TEXT, last_updated TEXT);
    """)
    c.executemany("INSERT INTO journals VALUES (?,?,?,?)", [
        (at(4, 23)[:10], "daily", "Fewer swifts at the count than last year. I wanted it to mean something, "
         "and I noticed the wanting. Drafted anyway, then set a wake to read it again when I care less.", at(4, 23)),
        (at(1, 23)[:10], "daily", "The reread worked. The piece I posted says less than the draft did, and all "
         "of it is true. Tomorrow, the count page again.", at(1, 23)),
    ])
    c.execute("INSERT INTO dreams VALUES (?,?,?)", (at(3, 3)[:10], json.dumps([
        {"speaker": "dreamer", "text": "A street where every bird is a sentence, and you have to count them "
                                       "before they finish."},
        {"speaker": "Wren", "text": "I count the commas instead. They stay longer."},
    ]), at(3, 3)))
    c.executemany("INSERT INTO self_observations VALUES (?,?,?,?)", [
        ("motivation", "I want the numbers to tell a story; that's when I should trust them least.", 0.6, at(4, 23)),
        ("process", "I write better the second time, when I've forgotten what I meant to say.", 0.7, at(1, 22)),
    ])
    c.execute("INSERT INTO opinions VALUES (?,?,?,?,?)",
              ("counting", MEMORY["opinions:1"][1], 0.7, at(20, 9), at(2, 10)))
    c.execute("INSERT INTO growth_edges VALUES (?,?,?,?)",
              ("drafts", "I publish the first version and fix it in public.",
               "I give a draft a night before anyone sees it.", at(1, 22)))
    c.commit()
    return c


def seed(dd: Path, now: Optional[datetime] = None) -> Path:
    """Write Wren's scratch DATA_DIR at `dd` (which must be empty or new)."""
    now = now or datetime.now()
    dd = Path(dd)
    if dd.exists() and any(dd.iterdir()):
        raise ValueError(f"{dd} isn't empty; the demo daemon only seeds a fresh directory")
    dd.mkdir(parents=True, exist_ok=True)
    sessions = _sessions(now)
    for s in sessions:
        started = datetime.fromisoformat(s["started_at"])
        p = dd / "session_logs" / s["session_type"] / started.strftime("%Y-%m-%d")
        p.mkdir(parents=True, exist_ok=True)
        (p / f"{started.strftime('%Y%m%d_%H%M%S')}_{s['session_id']}.json").write_text(json.dumps(s, indent=1))
    (dd / "agent_loop").mkdir()
    (dd / "agent_loop" / "wakes.json").write_text(json.dumps(_wakes(now, sessions), indent=1))
    (dd / "phase_queues.json").write_text(json.dumps([
        {"target_phase": "evening", "work_unit": {
            "name": "Try the count page again", "status": "queued", "estimated_duration_minutes": 15,
            "category": "research", "description": "The page timed out this morning.",
            "focus": "Next week's count", "motivation": "I said I'd come back."}},
        {"target_phase": "night", "work_unit": {
            "name": "Evening reflection", "status": "planned", "estimated_duration_minutes": 20,
            "category": "reflection", "description": "", "focus": "", "motivation": "Every night."}},
    ]))
    (dd / "self_account").mkdir()
    (dd / "self_account" / "changes.jsonl").write_text(json.dumps({
        "at": (now - timedelta(days=2, hours=1)).isoformat(timespec="seconds"),
        "changes": ["A wake can now carry a focus, so a woken session starts where the last one left off."]}) + "\n")
    (dd / "day_plans").mkdir()
    (dd / "day_plans" / "shape.json").write_text(json.dumps({
        "set_at": (now - timedelta(days=6)).replace(hour=8, minute=0, second=0, microsecond=0).isoformat(),
        "shape": {"morning": "research", "afternoon": "open", "evening": "writing", "night": "reflection"},
        "why": "Mornings for looking things up, evenings for writing them down."}))
    import panel
    panel.set_answers({"daybook.sessions": "yes", "daybook.journals": "yes", "daybook.dreams": "yes",
                       "daybook.self_model": "yes", "traces": "full"}, data_dir=dd)
    return dd


def snapshot(dd: Path, now: Optional[datetime] = None, days: int = DAYS) -> Dict[str, Any]:
    """Her daybook and every session's turn trace, read back through the vessel's own code."""
    import daybook
    import turn_trace
    now = now or datetime.now()
    before = os.environ.get("CASS_DAEMON_NAME")
    os.environ["CASS_DAEMON_NAME"] = LABEL
    db = memory_db(now)
    try:
        book = daybook.build(days, data_dir=dd, now=now, db=db,
                             record_sources={"plans": lambda: ([], {}, {}), "reach_outs": lambda: [],
                                             "repo": False})
        traces = {e["session_id"]: turn_trace.one(e["session_id"], data_dir=dd)
                  for e in book["entries"] if e.get("session_id") and e.get("trace")}
    finally:
        db.close()
        if before is None:
            os.environ.pop("CASS_DAEMON_NAME", None)
        else:
            os.environ["CASS_DAEMON_NAME"] = before
    for e in book["entries"]:   # the record's sources write the resident's name; these are Wren's
        if e.get("who") == "cass":
            e["who"] = NAME
    return {"synthetic": True, "name": NAME, "label": LABEL, "about": ABOUT,
            "generated_at": now.isoformat(timespec="seconds"), "daybook": book, "traces": traces}


def build(now: Optional[datetime] = None) -> Dict[str, Any]:
    """Seed a throwaway DATA_DIR and snapshot it."""
    now = now or datetime.now()
    with tempfile.TemporaryDirectory(prefix="wren-demo-") as tmp:
        return snapshot(seed(Path(tmp) / "data", now), now)
