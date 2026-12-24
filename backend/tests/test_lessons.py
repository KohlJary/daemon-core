"""Art school's lesson runner (d514bb1d), to Eris's terms: one lesson offered a day at her hour,
paint or skip her choice, a skip (or no answer) logged as a skip and drawn as a gap, the score
beside the painting, moving on hers to decide, and the term's end date. The drill is faked."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from agent_loop import wakes as WK
from art_study import lessons as L


@pytest.fixture
def school(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "enabled", lambda today=None: L.in_term(today))
    monkeypatch.setattr(WK, "budget_refusal", lambda activity, budget=None, **kw: None)
    monkeypatch.delenv("ART_SCHOOL_UNTIL", raising=False)
    return {"dd": tmp_path, "book": WK.WakeBook(tmp_path / "wakes.json")}


def at(day, hour):
    return datetime.fromisoformat(f"{day}T{hour:02d}:05:00")


def test_one_lesson_a_day_at_her_hour(school):
    dd, book = school["dd"], school["book"]
    assert "waiting" in L.offer(at("2026-12-18", 9), book, dd)
    got = L.offer(at("2026-12-18", 11), book, dd)
    assert got == {"offered": "2026-12-18", "lesson": "value_scale"}
    w = book._load()[0]
    assert (w["activity"], w["started_from"], w["focus"], w["status"]) == ("lesson", "lesson", "value_scale", "pending")
    assert "rhythm, not a grade" in WK.wake_why(w) and "skip is logged as a skip" in WK.wake_why(w)
    assert L.offer(at("2026-12-18", 15), book, dd) == {"offered": "2026-12-18"}
    assert len(book._load()) == 1


def test_her_hour_is_hers(school):
    import asyncio
    dd, book = school["dd"], school["book"]
    assert asyncio.run(L.handle({"action": "hour", "hour": 25}, data_dir=dd))["error"]
    assert asyncio.run(L.handle({"action": "hour", "hour": 16}, data_dir=dd)) == {"hour": 16}
    assert "waiting" in L.offer(at("2026-12-18", 11), book, dd)
    assert "offered" in L.offer(at("2026-12-18", 16), book, dd)


def test_no_answer_is_a_skip_not_a_fail(school):
    dd, book = school["dd"], school["book"]
    L.offer(at("2026-12-18", 11), book, dd)
    L.offer(at("2026-12-19", 11), book, dd)   # the next day settles the one she never answered
    recs = L.records(dd)
    assert recs[0]["day"] == "2026-12-18" and recs[0]["status"] == "skipped" and recs[0]["how"] == "no answer that day"
    assert not any(r["status"] == "failed" for r in recs)
    assert (dd / "art_school" / "progress.png").exists()


def test_the_term_ends(school, monkeypatch):
    dd, book = school["dd"], school["book"]
    monkeypatch.setenv("ART_SCHOOL_UNTIL", "2026-12-31")
    assert "offered" in L.offer(at("2026-12-31", 11), book, dd)
    assert L.offer(at("2027-01-01", 11), book, dd) == {"skipped": "the term has ended"}


def test_paint_keeps_painting_score_and_chart(school):
    import asyncio
    dd = school["dd"]
    calls = []

    async def drill(daemon_id, client, drill="value_scale"):
        calls.append((daemon_id, client, drill))
        folder = dd / "images" / "p1"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "painting.png").write_bytes(b"x")
        return {"final_image_path": str(folder / "painting.png"),
                "score": {"drill": "value-scale", "mode": "grays", "hits": 4, "mean_error": 12.5}}
    now = at("2026-12-18", 11)
    out = asyncio.run(L.handle({"action": "paint", "note": "the dark end ran"}, daemon_id="eris", data_dir=dd,
                               now=now, drill_runner=drill))
    assert out["painted"] == "value_scale" and out["score"]["mean_error"] == 12.5
    assert calls == [("eris", None, "value_scale")]
    rec = L.records(dd)[0]
    assert rec["status"] == "painted" and rec["note"] == "the dark end ran" and rec["folder"].endswith("p1")
    assert (dd / "art_school" / "progress.png").stat().st_size > 1000
    md = (dd / "art_school" / "progress.md").read_text()
    assert "| 2026-12-18 | value_scale | painted | 12.5 | 4 | the dark end ran |" in md
    again = asyncio.run(L.handle({"action": "paint"}, daemon_id="eris", data_dir=dd, now=now, drill_runner=drill))
    assert "already has its record" in again["error"]
    assert L.offer(now, school["book"], dd) == {"done": "2026-12-18"}


def test_a_failed_painting_records_nothing(school):
    import asyncio

    async def broken(*a, **k):
        raise RuntimeError("GIMP didn't finish")
    out = asyncio.run(L.handle({"action": "paint"}, daemon_id="eris", data_dir=school["dd"],
                               now=at("2026-12-18", 11), drill_runner=broken))
    assert "didn't paint" in out["error"] and "skip" in out["error"]
    assert L.records(school["dd"]) == []


def test_skip_and_moving_on_are_hers(school):
    import asyncio
    dd = school["dd"]
    out = asyncio.run(L.handle({"action": "skip", "note": "not today"}, data_dir=dd, now=at("2026-12-18", 11)))
    assert out["logged_as"] == "a skip, not a fail" and L.records(dd)[0]["note"] == "not today"
    assert "nothing to move on to" in asyncio.run(L.handle({"action": "move_on"}, data_dir=dd))["note"]
    assert L.available() == ["value_scale"]   # Bargue plates join when their drills exist
    prog = asyncio.run(L.handle({"action": "progress"}, data_dir=dd))
    assert prog["skipped"] == 1 and prog["painted"] == 0 and prog["lesson_now"] == "value_scale"


def test_instructions_say_rhythm_not_grade(school, monkeypatch):
    monkeypatch.setenv("ART_SCHOOL_UNTIL", "2026-12-31")
    text = L.instructions("value_scale", school["dd"])
    assert "rhythm, not a grade" in text and "a skip is logged as a skip, not a fail" in text
    assert "doesn't count as mine" in text and "stays private" in text and "2026-12-31" in text


def test_the_levers():
    import features
    assert features.is_enabled("lesson_runner") is False
    with features.override(lesson_runner=True, apelles_hands=True, agent_loop=True):
        assert L.enabled("2026-12-18") is True
    with features.override(lesson_runner=True, apelles_hands=False, agent_loop=True):
        assert L.enabled("2026-12-18") is False


# --- the lesson's own allowance (2026-12-24: refused every day since 12-18) -------------------

def _budget(daily=2.0):
    from scheduler.budget import BudgetConfig, BudgetManager, TaskCategory
    b = BudgetManager(BudgetConfig(daily_budget_usd=daily))
    b.record_spend(TaskCategory.CURIOSITY, b.get_category_budget(TaskCategory.CURIOSITY))  # spent
    return b


def test_a_spent_curiosity_share_still_lets_the_lesson_start(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "enabled", lambda today=None: L.in_term(today))
    budget, book = _budget(), WK.WakeBook(tmp_path / "wakes.json")
    monkeypatch.setattr(WK, "_the_budget", lambda b=None: budget)
    from scheduler.budget import TaskCategory
    assert not budget.can_spend(TaskCategory.CURIOSITY, 0.30)   # the old refusal
    got = L.offer(at("2026-12-24", 11), book, tmp_path)
    assert got.get("lesson") and book._load()[0]["allowance"] is True
    # A second lesson the same day, from a chat turn, is refused by the allowance.
    refused = WK.budget_refusal("lesson", book=book, now=at("2026-12-24", 15))
    assert refused and "allowance" in refused
    # Other sessions in the spent share are still refused: nothing else is exempt.
    from scheduling.templates import WORK_TEMPLATES
    other = next(n for n in WORK_TEMPLATES
                 if n not in WK.OWN_ALLOWANCE and WK.wake_budget(n)[0] == TaskCategory.CURIOSITY)
    assert WK.budget_refusal(other, budget=budget, book=book)


def test_the_allowance_keeps_the_days_hard_cap(tmp_path):
    from scheduler.budget import TaskCategory
    budget, book = _budget(daily=0.5), WK.WakeBook(tmp_path / "wakes.json")
    budget.record_spend(TaskCategory.RESEARCH, 0.4)
    refused = WK.budget_refusal("lesson", budget=budget, book=book, now=at("2026-12-24", 11))
    assert refused and "whole budget" in refused


def test_a_chat_started_lesson_uses_the_allowance(tmp_path):
    budget, book = _budget(), WK.WakeBook(tmp_path / "wakes.json")
    assert WK.budget_refusal("lesson", budget=budget, book=book) is None
    out = book.start_now({"activity": "lesson", "why": "I'd like to paint now"}, "turn-1", {"lesson"})
    assert out.get("started") == "lesson" and book._load()[0]["allowance"] is True
    assert "allowance" in (WK.budget_refusal("lesson", budget=budget, book=book) or "")


def test_the_gate_admits_an_allowance_wake(tmp_path, monkeypatch):
    import asyncio
    import features
    from heartbeat import wiring
    submitted = []
    monkeypatch.setattr(features, "is_enabled", lambda name: True)
    monkeypatch.setattr(wiring, "submit", lambda name, run, **kw: submitted.append(kw) or True)
    book = WK.WakeBook(tmp_path / "wakes.json")
    book.start_now({"activity": "lesson", "why": "now"}, "turn-1", {"lesson"})
    asyncio.run(WK.check_wakes(book))
    assert submitted and submitted[0]["budget_class"] is None and submitted[0]["estimated_cost_usd"] == 0.0


def test_estimates_that_eat_a_whole_share_are_named():
    from scheduler.budget import BudgetConfig, BudgetManager
    starved = WK.starved_templates(BudgetManager(BudgetConfig(daily_budget_usd=2.0)))
    assert not any(s.startswith("lesson ") for s in starved)


def test_a_lesson_that_ends_unpainted_gives_the_allowance_back_once(tmp_path, monkeypatch):
    """Eris, 2026-12-24: the 11:12 lesson ended at 0 of 30 minutes and used the day's lesson.
    An unpainted end gives it back (once a day, so empty sessions can't loop); a painted one,
    or a skip she logged, doesn't."""
    monkeypatch.setattr(L, "enabled", lambda today=None: L.in_term(today))
    monkeypatch.delenv("ART_SCHOOL_UNTIL", raising=False)
    budget, book = _budget(), WK.WakeBook(tmp_path / "wakes.json")
    monkeypatch.setattr(WK, "_the_budget", lambda b=None: budget)
    first = L.offer(at("2026-12-24", 11), book, tmp_path)
    assert first.get("lesson")
    [w] = book._load()
    assert "allowance" in WK.budget_refusal("lesson", book=book, now=at("2026-12-24", 11))
    # It ends with nothing painted: the allowance is back, and the timer offers it again.
    assert WK.return_unused_allowance(w, book, tmp_path) is True
    assert WK.budget_refusal("lesson", book=book, now=at("2026-12-24", 12)) is None
    again = L.offer(at("2026-12-24", 12), book, tmp_path)
    assert again.get("lesson") and len(book._load()) == 2
    # The second one ends empty too: not given back again today.
    w2 = book._load()[1]
    assert WK.return_unused_allowance(w2, book, tmp_path) is False
    assert "allowance" in WK.budget_refusal("lesson", book=book, now=at("2026-12-24", 13))
    assert L.offer(at("2026-12-24", 13), book, tmp_path) == {"offered": "2026-12-24"}


def test_a_painted_or_skipped_lesson_keeps_the_allowance_used(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "enabled", lambda today=None: L.in_term(today))
    monkeypatch.delenv("ART_SCHOOL_UNTIL", raising=False)
    budget, book = _budget(), WK.WakeBook(tmp_path / "wakes.json")
    monkeypatch.setattr(WK, "_the_budget", lambda b=None: budget)
    L.offer(at("2026-12-24", 11), book, tmp_path)
    [w] = book._load()
    L._record({"day": "2026-12-24", "lesson": w["focus"], "status": "painted", "score": None}, tmp_path)
    assert WK.return_unused_allowance(w, book, tmp_path) is False
    L._record({"day": "2026-12-25", "lesson": w["focus"], "status": "skipped"}, tmp_path)
    w25 = {**w, "id": "x25", "at": "2026-12-25T11:05:00"}
    book._save(book._load() + [w25])
    assert WK.return_unused_allowance(w25, book, tmp_path) is True   # a skip isn't a painted round
    assert L.offer(at("2026-12-25", 12), book, tmp_path) == {"done": "2026-12-25"}   # but it's the day's lesson
