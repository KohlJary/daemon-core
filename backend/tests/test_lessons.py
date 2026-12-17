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
    monkeypatch.setattr(WK, "budget_refusal", lambda activity, budget=None: None)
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
                "score": {"value_error_overall": 0.8, "cells_exact": 0.4, "shape_overlay_mean": 0.9}}
    now = at("2026-12-18", 11)
    out = asyncio.run(L.handle({"action": "paint", "note": "the dark end ran"}, daemon_id="eris", data_dir=dd,
                               now=now, drill_runner=drill))
    assert out["painted"] == "value_scale" and out["score"]["value_error_overall"] == 0.8
    assert calls == [("eris", None, "value_scale")]
    rec = L.records(dd)[0]
    assert rec["status"] == "painted" and rec["note"] == "the dark end ran" and rec["folder"].endswith("p1")
    assert (dd / "art_school" / "progress.png").stat().st_size > 1000
    md = (dd / "art_school" / "progress.md").read_text()
    assert "| 2026-12-18 | value_scale | painted | 0.8 | 0.4 | the dark end ran |" in md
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
