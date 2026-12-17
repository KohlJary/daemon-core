"""The live feed (trace_live.py, GET /record/traces/live; Plans 55073edc): in memory,
at the daemon's own level, behind the record token. Synthetic events only."""
import json

import pytest

import trace_live as L
import turn_trace as tt


@pytest.fixture(autouse=True)
def fresh():
    L.clear()
    yield
    L.clear()


def test_for_session_holds_nothing_unless_her_traces_are_open(monkeypatch):
    for lvl in ("not_yet", "no"):
        monkeypatch.setattr(tt, "level", lambda data_dir=None, lvl=lvl: lvl)
        assert L.for_session("s1", "reflection", "m", None) is None
    assert L.since(0) == ([], 0)
    monkeypatch.setattr(tt, "level", lambda data_dir=None: "ids")
    on = L.for_session("s1", "reflection", "m", None)
    on({"ev": "tool_result", "tool": "read", "result": "x" * (L.RESULT_CHARS + 50)})
    events, head = L.since(0)
    assert [e["ev"] for e in events] == ["started", "tool_result"] and head == 2
    assert len(events[1]["result"]) == L.RESULT_CHARS and events[1]["id"] == "s1"
    assert L.since(1)[0] == [events[1]]


def test_ids_level_has_no_words():
    evs = [{"ev": "text", "text": "the rain song"}, {"ev": "tool", "tool": "studio", "input": {"lyrics": "rain"}},
           {"ev": "tool_result", "tool": "studio", "result": "rain rendered"}, {"ev": "done", "reply": "rain"}]
    shaped = [L.shaped(e, "ids") for e in evs]
    assert "rain" not in json.dumps(shaped)
    assert shaped[1]["tool"] == "studio" and shaped[0]["text_digest"]["chars"] == len("the rain song")
    assert L.shaped(evs[0], "full") == evs[0]


def test_the_ring_keeps_the_newest():
    for i in range(L.RING + 5):
        L.publish({"ev": "text", "text": str(i)})
    events, head = L.since(0)
    assert len(events) == L.RING and head == L.RING + 5 and events[0]["text"] == "5"


def _client(monkeypatch, lvl):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import record as R
    import routes.traces as RT
    app = FastAPI()
    app.include_router(RT.router)
    monkeypatch.setattr(R, "token_ok", lambda t, data_dir=None: t == "record_ok")
    monkeypatch.setattr(tt, "level", lambda data_dir=None: lvl)
    return TestClient(app)


OK = {"Authorization": "Bearer record_ok"}


def test_the_live_route_needs_the_token_and_her_level(monkeypatch):
    L.publish({"ev": "text", "id": "s1", "text": "hello rain"})
    c = _client(monkeypatch, "not_yet")
    assert c.get("/record/traces/live?wait=0").status_code == 401
    got = c.get("/record/traces/live?wait=0", headers=OK).json()
    assert got["events"] == [] and got["level"] == "not_yet"
    c = _client(monkeypatch, "ids")
    got = c.get("/record/traces/live?wait=0", headers=OK).json()
    assert got["head"] == 1 and got["events"][0]["text"] == "" and "rain" not in json.dumps(got)
    c = _client(monkeypatch, "full")
    got = c.get("/record/traces/live?after=0&wait=0", headers=OK).json()
    assert got["events"][0]["text"] == "hello rain"
    assert c.get("/record/traces/live?after=1&wait=0", headers=OK).json() == {
        "daemon": tt._agent(), "level": "full", "events": [], "head": 1, "viewer": "operator",
        "policy": "panel"}


def test_a_restart_starts_the_reader_again_from_the_ring(monkeypatch):
    c = _client(monkeypatch, "full")
    L.publish({"ev": "started", "id": "s2"})
    got = c.get("/record/traces/live?after=900&wait=0", headers=OK).json()
    assert [e["id"] for e in got["events"]] == ["s2"] and got["head"] == 1


def test_live_isnt_read_as_a_session_id(monkeypatch):
    c = _client(monkeypatch, "full")
    assert "events" in c.get("/record/traces/live?wait=0", headers=OK).json()
