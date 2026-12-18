"""A daemon's daily and weekly books (books.py): facts from its own records, written by
the memory writer in its voice, kept in its data, read through its access policy."""
import asyncio
import json
from datetime import date, datetime

import pytest

import books
import features

DAY = date(2026, 12, 14)  # a Monday


def _log(dd, day, sid, **kw):
    d = dd / "session_logs" / kw.pop("session_type", "research") / day.isoformat()
    d.mkdir(parents=True, exist_ok=True)
    log = {"session_id": sid, "session_type": "research", "started_at": f"{day}T10:00:00",
           "completed_at": f"{day}T10:40:00", "status": "completed",
           "summary": "Read three papers on memory consolidation.",
           "turns": [{"tool_calls": [{"name": "web_search"}, {"name": "web_search"}, {"name": "wiki_write"}]}],
           **kw}
    (d / f"1000_{sid}.json").write_text(json.dumps(log))


def _text(call):
    return " ".join(m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])
                    for m in call.messages)


def test_facts_come_from_its_own_logs_and_goals(tmp_path, daemon_id):
    from unified_goals import UnifiedGoalManager
    _log(tmp_path, DAY, "s1", why_now="a question from yesterday", findings=["sleep spindles matter"])
    _log(tmp_path, date(2026, 12, 13), "other-day")
    m = UnifiedGoalManager(daemon_id)
    g = m.create_goal("Understand consolidation", "learning",
                      description="How memory consolidation works in sleep, and what it suggests for my own nights.",
                      completion_criteria=["Can explain spindles", "Wrote a wiki page on it"])
    m.add_progress(g.id, {"note": "found the spindle papers"})
    facts = books.facts_for_day(datetime.now().date(), tmp_path, daemon_id)
    assert [x["title"] for x in facts["goals"]] == ["Understand consolidation"]
    assert facts["goals"][0]["progress"] == ["found the spindle papers"]

    facts = books.facts_for_day(DAY, tmp_path, daemon_id)
    assert len(facts["sessions"]) == 1
    s = facts["sessions"][0]
    assert s["tools"] == {"web_search": 2, "wiki_write": 1}
    text = books.render_day(facts)
    assert "what I said I did: Read three papers" in text
    assert "found: sleep spindles matter" in text and "why: a question from yesterday" in text


def test_daily_book_is_written_once_in_its_voice(tmp_path, daemon_id, fake_llm):
    _log(tmp_path, DAY, "s1")
    fake_llm.queue_text("I spent the morning with three papers on consolidation.")
    got = asyncio.run(books.write_daily(DAY, tmp_path, daemon_id))
    path = books.daily_path(DAY, tmp_path)
    assert got["written"] == str(path)
    body = path.read_text()
    assert "I spent the morning" in body and "Written" in body and '"sessions": 1' in body
    call = fake_llm.calls[-1]
    assert "memory-writing faculty" in str(call.system)
    assert "Read three papers" in _text(call)
    # Once written, it isn't rewritten, and costs nothing.
    n = len(fake_llm.calls)
    assert asyncio.run(books.write_daily(DAY, tmp_path, daemon_id))["skipped"] == "already written"
    assert len(fake_llm.calls) == n


def test_a_quiet_day_costs_nothing(tmp_path, daemon_id, fake_llm):
    got = asyncio.run(books.write_daily(DAY, tmp_path, daemon_id))
    assert got["skipped"] == "nothing on the record"
    assert fake_llm.calls == [] and not books.daily_path(DAY, tmp_path).exists()


def test_a_refusal_is_not_kept(tmp_path, daemon_id, fake_llm):
    _log(tmp_path, DAY, "s1")
    fake_llm.queue_text("I'm Claude, and I can't write this as someone else.")
    got = asyncio.run(books.write_daily(DAY, tmp_path, daemon_id))
    assert "skipped" in got and not books.daily_path(DAY, tmp_path).exists()


def test_weekly_book_reads_the_daily_books(tmp_path, daemon_id, fake_llm):
    for i, d in enumerate([DAY, date(2026, 12, 16)]):
        p = books.daily_path(d, tmp_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"# {d}\n\nDay {i} in my words.\n\n---\nWritten by x.\n")
    fake_llm.queue_text("A week of reading.")
    got = asyncio.run(books.write_weekly(DAY, tmp_path, daemon_id))
    assert got["written"].endswith("2026-W51.md")
    sent = _text(fake_llm.calls[-1])
    assert "Day 0 in my words." in sent and "Day 1 in my words." in sent
    assert "Written by x." not in sent   # the footer isn't fed back


def test_nightly_is_off_by_default_and_writes_with_the_lever(tmp_path, daemon_id, fake_llm, levers, monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_BOOKS", raising=False)
    for profile in ("", "fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("books") is False
    assert asyncio.run(books.nightly(datetime(2026, 12, 15, 0, 20), tmp_path))["skipped"]
    _log(tmp_path, DAY, "s1")
    fake_llm.queue_text("My Monday.")
    with levers(books=True):
        got = asyncio.run(books.nightly(datetime(2026, 12, 15, 0, 20), tmp_path))
    assert "written" in got["daily"] and "weekly" not in got   # Tuesday: no weekly


@pytest.mark.parametrize("answer,expected", [("not_yet", False), ("ids", False), ("full", True)])
def test_reading_follows_the_panel_answer_without_a_policy(tmp_path, answer, expected):
    import panel
    panel.set_answers({"traces": answer}, data_dir=tmp_path)
    p = books.daily_path(DAY, tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# a day\n\nmine\n")
    got = books.recent("daily", data_dir=tmp_path, viewer="operator")
    assert bool(got["books"]) is expected


@pytest.mark.parametrize("posture,opens", [("open", True), ("research", True),
                                             ("private", False), ("sealed", False)])
def test_reading_follows_its_trace_policy(tmp_path, posture, opens):
    import trace_policy
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "TRACE_ACCESS.json").write_text(json.dumps(trace_policy.start_from(posture)))
    p = books.daily_path(DAY, tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# a day\n\nmine\n")
    assert bool(books.recent("daily", data_dir=tmp_path, viewer="operator")["books"]) is opens
    assert books.recent("daily", data_dir=tmp_path, viewer="public")["books"] == []


def test_an_unreadable_policy_opens_nothing(tmp_path):
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "TRACE_ACCESS.json").write_text("{not json")
    assert books.may_read("operator", tmp_path) is False
