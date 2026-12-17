"""The demo daemon (Plans eaff0505): Wren's made-up Daybook and traces, read through
the vessel's own code, with nothing live read and nobody's record in it."""
import json
from datetime import datetime

import jsonschema
import pytest

import demo_daemon
import record
import turn_trace

NOW = datetime(2026, 12, 16, 12, 0, 0)


@pytest.fixture
def snap(monkeypatch):
    def live(*_a, **_k):
        raise AssertionError("the demo daemon read something live")
    monkeypatch.setattr(record, "_live_plans", live)
    monkeypatch.setattr(record, "_live_reach_outs", live)
    monkeypatch.setattr(record, "from_git", live)
    return demo_daemon.build(NOW)


def test_it_says_it_is_synthetic_and_whose_it_is(snap):
    assert snap["synthetic"] is True
    assert snap["name"] == "wren" and snap["label"] == "Wren"
    assert "made up" in snap["about"]
    assert snap["daybook"]["daemon"] == "Wren"


def test_nothing_live_was_read_and_no_source_went_missing(snap):
    assert snap["daybook"]["unavailable"] == []


def test_every_kind_the_daybook_shows_is_there(snap):
    kinds = {e["kind"] for e in snap["daybook"]["entries"]}
    assert {"sessions", "journals", "dreams", "self_model", "day", "change"} <= kinds
    assert snap["daybook"]["coming_up"]
    assert all(v == "yes" for v in snap["daybook"]["answers"].values())


def test_sessions_carry_cards_and_open_traces(snap):
    sessions = [e for e in snap["daybook"]["entries"] if e["kind"] == "sessions"]
    assert len(sessions) == 6
    for e in sessions:
        assert e["why_now"] and e["did"] and e["trace"] and e["trace_level"] == "full"
        assert e["session_id"] in snap["traces"]
    assert {e["ended"]["status"] for e in sessions} == {"completed", "error"}


def test_traces_are_house_turn_traces_with_what_it_remembered(snap):
    schema = turn_trace.schema()
    for t in snap["traces"].values():
        jsonschema.validate(t, schema)
        assert t["agent"] == "Wren" and t["level"] == "full"
        items = [i for s in t["context"]["sections"] for i in s.get("items", [])]
        assert items and all(i["id"] and i["hash"] for i in items)
        assert t["steps"] and all(s["tool_calls"] for s in t["steps"])


def test_her_wakes_chain_across_days(snap):
    threads = {t["id"]: t for t in snap["daybook"]["threads"]}
    assert threads["wake-01"]["asked_in"] == "wren-0001" and threads["wake-01"]["came_back_in"] == "wren-0002"
    assert threads["wake-02"]["asked_in"] == "wren-0002"   # asked from the session the last wake woke
    assert threads["wake-c1"]["from"] == "conversation"
    assert threads["wake-03"]["status"] == "scheduled" and threads["wake-03"]["came_back_in"] is None


def test_no_resident_or_person_is_named(snap):
    text = json.dumps(snap).lower()
    for name in ("cass", "kohl", "jaryk", "eris", "robokohl", "daedalus"):
        assert name not in text, name


def test_seed_only_writes_a_fresh_directory(tmp_path):
    (tmp_path / "something").write_text("x")
    with pytest.raises(ValueError):
        demo_daemon.seed(tmp_path, NOW)


def test_the_snapshot_moves_with_the_clock():
    later = demo_daemon.build(datetime(2027, 3, 1, 12, 0, 0))
    assert later["daybook"]["entries"] and all(e["at"] >= "2027-02-2" for e in later["daybook"]["entries"]
                                               if e.get("at"))
