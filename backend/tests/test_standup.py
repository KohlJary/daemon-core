"""A daemon's weekly standup (standup_turn.py): offered once per ISO week, with its lever,
the loop and Babelr on; it opens with last week's book and its goals."""
import asyncio
from datetime import date
from types import SimpleNamespace

import pytest

import books
import features
import standup_turn

TUESDAY = date(2026, 12, 15)
LAST_MONDAY = date(2026, 12, 7)


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_STANDUP", raising=False)
    for profile in ("", "fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("standup") is False


@pytest.mark.parametrize("missing", ["standup", "agent_loop", "babelr"])
def test_needs_its_lever_the_loop_and_babelr(levers, tmp_path, missing):
    on = {"standup": True, "agent_loop": True, "babelr": True}
    with levers(**on):
        assert standup_turn.available(TUESDAY, tmp_path) is True
    with levers(**{**on, missing: False}):
        assert standup_turn.available(TUESDAY, tmp_path) is False


def test_offered_once_per_iso_week(levers, tmp_path):
    with levers(standup=True, agent_loop=True, babelr=True):
        standup_turn.mark("s1", "completed", TUESDAY, tmp_path)
        assert standup_turn.available(date(2026, 12, 20), tmp_path) is False   # same week, Sunday
        assert standup_turn.available(date(2026, 12, 21), tmp_path) is True    # next Monday


def test_last_week_book_prefers_the_weekly_then_the_dailies(tmp_path):
    assert standup_turn.last_week_book(TUESDAY, tmp_path) == ""
    d = books.daily_path(date(2026, 12, 9), tmp_path)
    d.parent.mkdir(parents=True)
    d.write_text("# Wednesday\n\nA daily line.\n\n---\nWritten by x.\n")
    got = standup_turn.last_week_book(TUESDAY, tmp_path)
    assert "A daily line." in got and "Written by x." not in got
    w = books.weekly_path(LAST_MONDAY, tmp_path)
    w.parent.mkdir(parents=True)
    w.write_text("# Week\n\nThe weekly book.\n\n---\nWritten by y.\n")
    assert "The weekly book." in standup_turn.last_week_book(TUESDAY, tmp_path)
    assert "A daily line." not in standup_turn.last_week_book(TUESDAY, tmp_path)


def test_additions_carry_the_book_goals_and_the_choice(tmp_path, daemon_id, monkeypatch):
    import goals_block
    monkeypatch.setattr(goals_block, "_read_plans", lambda: [])
    text = standup_turn.additions(TUESDAY, tmp_path, daemon_id)
    assert "## MY WEEK" in text and "babelr_plans" in text and "propose the phase" in text
    assert "Not planning this week is fine too." in text
    assert "No book for last week" in text and "No active goals" in text


def test_a_failed_session_doesnt_use_up_the_week(monkeypatch, tmp_path):
    import agent_loop.session as session
    marks = []
    monkeypatch.setattr(standup_turn, "additions", lambda: "x")
    monkeypatch.setattr(standup_turn, "mark", lambda sid, st: marks.append((sid, st)))
    for status in ("error", "completed"):
        async def fake(runner, **kw):
            return SimpleNamespace(session_id="s", status=status)
        monkeypatch.setattr(session, "run_session_turn", fake)
        asyncio.run(standup_turn.run_standup_turn(object()))
    assert marks == [("s", "completed")]


def test_on_the_menu_and_in_the_inward_kind():
    from scheduling import day_shape
    from scheduling.templates import WORK_TEMPLATES
    from agent_loop import spec
    assert WORK_TEMPLATES["standup"].action_sequence == ["session.standup"]
    assert day_shape.kind_of("standup") == "inward"
    assert "plans" in spec.ACTIVITY_PACKS["standup"]
