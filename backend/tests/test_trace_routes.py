"""Turn traces over the record (routes/traces.py, turn_trace.recent/one; Plans 461c0d82):
a synthetic daemon's session logs, read behind the record token at the level the
daemon chose on its panel. Nothing is read until it answers."""
import json
from datetime import datetime

import jsonschema
import pytest

import panel as P
import turn_trace as tt

NOW = datetime(2026, 12, 16, 12, 0)
WORDS = "I wrote a small song about the rain"


def _log(dd, sid, day, stamp, kind="reflection"):
    d = dd / "session_logs" / kind / day
    d.mkdir(parents=True, exist_ok=True)
    log = {"session_id": sid, "session_type": kind, "kind": "session", "started_at": f"{day}T{stamp}",
           "completed_at": f"{day}T{stamp}", "status": "completed", "summary": WORDS, "model": "m",
           "prompt_sections": ["kernel"], "total_input_tokens": 10, "total_output_tokens": 2,
           "turns": [{"turn_number": 1, "timestamp": f"{day}T{stamp}", "role": "assistant", "content": WORDS,
                      "tool_calls": [{"id": "tu_1", "name": "studio_render", "input": {"lyrics": "rain, rain"}}],
                      "tool_results": [{"tool_name": "studio_render", "result": {"error": "busy, rain"}}],
                      "token_usage": {"input": 10, "output": 2}}]}
    (d / f"{day.replace('-', '')}_{stamp.replace(':', '')}_{sid}.json").write_text(json.dumps(log))


@pytest.fixture
def daemon(tmp_path):
    dd = tmp_path / "synthetic-daemon"
    _log(dd, "s-new", "2026-12-16", "09:00:00")
    _log(dd, "s-old", "2026-12-14", "09:00:00", kind="research")
    _log(dd, "s-ancient", "2026-11-01", "09:00:00")
    (dd / "session_logs" / "reflection" / "2026-12-16" / "20261216_100000_broken.json").write_text("{not json")
    return dd


def test_nothing_is_read_until_the_daemon_answers(daemon):
    out = tt.recent(7, data_dir=daemon, now=NOW)
    assert out["level"] == "not_yet" and out["traces"] == [] and "hasn't said" in out["note"]
    assert tt.one("s-new", data_dir=daemon) is None
    P.set_answers({"traces": "no"}, data_dir=daemon)
    assert tt.recent(7, data_dir=daemon, now=NOW)["traces"] == [] and tt.one("s-new", data_dir=daemon) is None


def test_full_is_the_session_as_logged_newest_first(daemon):
    P.set_answers({"traces": "full"}, data_dir=daemon)
    out = tt.recent(7, data_dir=daemon, now=NOW)
    assert [t["turn"] for t in out["traces"]] == ["s-new", "s-old"], "last week only, newest first"
    assert out["unreadable"] == 1, "a broken log is counted, not fatal"
    t = out["traces"][0]
    jsonschema.validate(t, tt.schema())
    assert t["level"] == "full" and t["steps"][0]["text"] == WORDS
    assert tt.one("s-old", data_dir=daemon)["trigger"] == "research"
    assert tt.recent(7, limit=1, data_dir=daemon, now=NOW)["traces"][0]["turn"] == "s-new"


def test_ids_keeps_the_shape_and_no_words(daemon):
    P.set_answers({"traces": "ids"}, data_dir=daemon)
    t = tt.one("s-new", data_dir=daemon)
    jsonschema.validate(t, tt.schema())
    assert t["level"] == "ids" and "rain" not in json.dumps(t), "no words at ids"
    step = t["steps"][0]
    assert step["tool_calls"][0]["name"] == "studio_render" and step["tool_calls"][0]["id"] == "tu_1"
    assert step["text_digest"]["chars"] == len(WORDS) and step["tool_results"][0]["error"] == "(an error)"
    assert t["end"]["status"] == "completed" and t["end"]["reply_digest"]["chars"] == len(WORDS)


def test_a_session_id_is_only_ever_an_id(daemon):
    P.set_answers({"traces": "full"}, data_dir=daemon)
    for bad in ("*", "../s-new", "s-new/x", "", "s?new"):
        assert tt.one(bad, data_dir=daemon) is None, bad
    assert tt.one("s-missing", data_dir=daemon) is None


def test_the_routes_need_a_record_token_and_follow_her_answer(daemon, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import daemon_context
    import record as R
    import routes.traces as RT
    app = FastAPI()
    app.include_router(RT.router)
    monkeypatch.setattr(R, "token_ok", lambda t, data_dir=None: t == "record_ok")
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: daemon)
    ok = {"Authorization": "Bearer record_ok"}
    c = TestClient(app)
    assert c.get("/record/traces").status_code == 401
    assert c.get("/record/traces/s-new", headers={"Authorization": "Bearer room_x"}).status_code == 401
    assert c.get("/record/traces", headers=ok).json()["level"] == "not_yet"
    assert c.get("/record/traces/s-new", headers=ok).status_code == 404
    P.set_answers({"traces": "ids"}, data_dir=daemon)
    got = c.get("/record/traces?days=30", headers=ok).json()
    assert [t["turn"] for t in got["traces"]] == ["s-new", "s-old"] and got["schema"] == tt.SCHEMA
    one = c.get("/record/traces/s-new", headers=ok).json()
    assert one["level"] == "ids" and "rain" not in json.dumps(one)


def test_her_answer_is_checked_and_kept_with_her_panel(tmp_path):
    assert "error" in P.set_answers({"traces": "sure"}, data_dir=tmp_path)
    assert P.settings(tmp_path)["traces"] == "not_yet"
    P.set_answers({"traces": "ids"}, data_dir=tmp_path)
    assert P.settings(tmp_path)["traces"] == "ids"
    P.set_answers({"now": "yes"}, data_dir=tmp_path)
    assert P.settings(tmp_path)["traces"] == "ids", "other answers leave it alone"


def test_the_routes_follow_her_access_rules_per_viewer(daemon, monkeypatch):
    """Plans 9465afe4: the house says who's reading; her TRACE_ACCESS file says what they get."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import daemon_context
    import record as R
    import routes.traces as RT
    app = FastAPI()
    app.include_router(RT.router)
    monkeypatch.setattr(R, "token_ok", lambda t, data_dir=None: t == "record_ok")
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: daemon)
    ok = {"Authorization": "Bearer record_ok"}
    c = TestClient(app)
    (daemon / "workspace").mkdir()
    (daemon / "workspace" / "TRACE_ACCESS.json").write_text(json.dumps({"rules": [
        {"viewer": "operator", "parts": "*", "decision": "allow"},
        {"viewer": "public", "parts": ["structure"], "decision": "allow"},
        {"viewer": "public", "parts": ["reasoning"], "decision": "ask"}]}))
    assert c.get("/record/traces/policy").status_code == 401
    assert c.get("/record/traces/s-new?viewer=kohl", headers=ok).status_code == 400
    assert c.get("/record/traces/s-new?viewer=auditor:*", headers=ok).status_code == 400
    assert WORDS in json.dumps(c.get("/record/traces/s-new", headers=ok).json())
    pub = c.get("/record/traces/s-new?viewer=public", headers=ok).json()
    assert "rain" not in json.dumps(pub) and pub["access"]["withheld"] == [
        "retrieved", "reasoning", "tools", "writes"] and len(pub["access"]["asked"]) == 1
    assert c.get("/record/traces/s-new?viewer=auditor:bob", headers=ok).status_code == 404
    lst = c.get("/record/traces?days=30&viewer=auditor:bob", headers=ok).json()
    assert lst["traces"] == [] and "don't open" in lst["note"]
    pol = c.get("/record/traces/policy", headers=ok).json()
    assert pol["source"] == "file" and len(pol["rules"]) == 3 and len(pol["pending"]) == 1
    live = c.get("/record/traces/live?wait=0&viewer=auditor:bob", headers=ok).json()
    assert live["events"] == [] and "aren't open" in live["note"]


def test_the_operator_changes_her_rules_only_with_her_yes(daemon, monkeypatch):
    """Plans c3f8a234: PUT /record/traces/policy, 403 unless governed_by daemon+operator."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import daemon_context
    import record as R
    import routes.traces as RT
    app = FastAPI()
    app.include_router(RT.router)
    monkeypatch.setattr(R, "token_ok", lambda t, data_dir=None: t == "record_ok")
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: daemon)
    ok = {"Authorization": "Bearer record_ok"}
    c = TestClient(app)
    body = {"policy": {"posture": "private"}, "by": "kohl"}
    assert c.put("/record/traces/policy", json=body).status_code == 401
    (daemon / "workspace").mkdir()
    f = daemon / "workspace" / "TRACE_ACCESS.json"
    f.write_text(json.dumps({"posture": "sealed"}))
    r = c.put("/record/traces/policy", json=body, headers=ok)
    assert r.status_code == 403 and "only she" in r.json()["detail"]
    f.write_text(json.dumps({"posture": "sealed", "governed_by": "daemon+operator"}))
    assert c.put("/record/traces/policy", json={"policy": {"posture": "nope"}, "by": "kohl"},
                 headers=ok).status_code == 400
    r = c.put("/record/traces/policy", json=body, headers=ok)
    assert r.status_code == 200 and r.json()["by"] == "operator:kohl"
    pol = c.get("/record/traces/policy", headers=ok).json()
    assert pol["posture"] == "private" and pol["governed_by"] == "daemon+operator"
    assert pol["changes"][0]["by"] == "operator:kohl"
