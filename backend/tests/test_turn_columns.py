"""A turn in three columns (turn_columns.py, Plans e17b7f32): remembered, used, did,
built from a trace already shaped for its reader. A synthetic daemon's logs only."""
import json

import panel
import turn_columns as tc
import turn_trace

TOPIC = "the swifts over the old mill"
REPLY = "My reply, about the swifts."


def _log(dd, sid="s1", provenance=True, day="2026-12-16"):
    log = {
        "session_id": sid, "session_type": "research", "trigger": "schedule", "status": "completed",
        "started_at": "2026-12-16T09:00:00", "completed_at": "2026-12-16T09:10:00", "summary": REPLY,
        "turns": [{"turn_number": 1, "timestamp": "2026-12-16T09:01:00", "content": "My thinking.",
                   "tool_calls": [{"id": "a", "name": "web_search", "input": {"q": TOPIC}},
                                  {"id": "b", "name": "write_file", "input": {"path": "n.md"}},
                                  {"id": "c", "name": "send_dm", "input": {"text": "hello"}}],
                   "tool_results": [{"tool_name": "web_search", "result": {"hits": 3}},
                                    {"tool_name": "write_file", "result": {"ok": True}},
                                    {"tool_name": "send_dm", "result": {"error": "nobody home"}}]}],
    }
    if provenance:
        log["prompt_provenance"] = [{"section": "self", "hash": "h", "chars": 3, "items": [
            {"source": "opinion", "id": "opinions:1", "hash": "x", "chars": 9, "topic": TOPIC}]}]
    else:
        log["prompt_sections"] = ["kernel", "self"]
    p = dd / "session_logs" / "research" / day
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{day.replace('-', '')}_090000_{sid}.json").write_text(json.dumps(log))


def _rules(dd, rules):
    (dd / "workspace").mkdir(parents=True, exist_ok=True)
    (dd / "workspace" / "TRACE_ACCESS.json").write_text(json.dumps({"version": 1, "rules": rules}))


def test_full_trace_gives_all_three_columns(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    col = tc.columns(turn_trace.one("s1", data_dir=tmp_path))
    assert col["schema"] == tc.SCHEMA and col["turn"] == "s1"
    rem = col["remembered"]
    assert rem["items"] == 1 and rem["sections"][0]["items"][0]["id"] == "opinions:1" and "withheld" not in rem
    did = col["did"]
    assert [(a["name"], a["kind"]) for a in did["actions"]] == [
        ("web_search", "tool"), ("write_file", "write"), ("send_dm", "message")]
    assert did["counts"] == {"message": 1, "write": 1, "tool": 1}
    assert did["actions"][0]["input"] == {"q": TOPIC} and did["actions"][0]["result"] == {"hits": 3}
    assert did["reply"] == REPLY and did["status"] == "completed"


def test_used_is_never_guessed(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path))["used"]
    assert used["computed"] is False and used["marks"] == [] and "a33e2afb" in used["why"]


def test_ids_level_keeps_no_words_in_any_column(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "ids"}, data_dir=tmp_path)
    col = tc.columns(turn_trace.one("s1", data_dir=tmp_path))
    assert "swifts" not in json.dumps(col) and "hello" not in json.dumps(col)
    assert col["did"]["reply_digest"]["chars"] == len(REPLY) and "reply" not in col["did"]
    assert [a["kind"] for a in col["did"]["actions"]] == ["tool", "write", "message"]


def test_withheld_parts_stay_withheld_with_her_reason(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "auditor:*", "parts": ["structure", "tools"], "decision": "allow"}])
    col = tc.columns(turn_trace.one("s1", data_dir=tmp_path, viewer="auditor:ann"))
    assert col["remembered"]["withheld"].startswith("redacted")
    assert TOPIC not in json.dumps(col["remembered"]), "an item's own words don't come back"
    acts = {a["name"]: a for a in col["did"]["actions"]}
    assert acts["web_search"]["input"] == {"q": TOPIC}, "tools were opened to this reader"
    assert "hello" not in json.dumps(acts["send_dm"]) and acts["send_dm"]["input"]["redacted"]
    assert set(col["did"]["withheld"]) == {"writes", "reasoning"} and "reply" not in col["did"]


def test_sealed_shows_only_that_it_happened(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "public", "parts": ["existence"], "decision": "allow"}])
    col = tc.columns(turn_trace.one("s1", data_dir=tmp_path, viewer="public"))
    assert col["level"] == "exists" and col["turn"] == "s1"
    assert all("withheld" in col[k] for k in ("remembered", "used", "did")) and "actions" not in col["did"]


def test_without_provenance_it_says_names_only(tmp_path):
    _log(tmp_path, provenance=False)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    rem = tc.columns(turn_trace.one("s1", data_dir=tmp_path))["remembered"]
    assert rem["items"] == 0 and [s["section"] for s in rem["sections"]] == ["kernel", "self"]
    assert "provenance" in rem["note"]


def test_routes_and_jsonl_export(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import daemon_context
    import record as R
    import routes.traces as RT
    from datetime import date
    today = date.today().isoformat()   # the list reads the last `days` from now
    _log(tmp_path, "s1", day=today)
    _log(tmp_path, "s2", day=today)
    app = FastAPI()
    app.include_router(RT.router)
    monkeypatch.setattr(R, "token_ok", lambda t, data_dir=None: t == "record_ok")
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: tmp_path)
    ok = {"Authorization": "Bearer record_ok"}
    c = TestClient(app)
    assert c.get("/record/traces/columns").status_code == 401
    assert c.get("/record/traces/s1/columns", headers=ok).status_code == 404, "nothing until she answers"
    assert c.get("/record/traces/columns", headers=ok).json()["turns"] == []
    panel.set_answers({"traces": "ids"}, data_dir=tmp_path)
    one = c.get("/record/traces/s1/columns", headers=ok).json()
    assert one["schema"] == tc.SCHEMA and "swifts" not in json.dumps(one)
    got = c.get("/record/traces/columns?days=2", headers=ok).json()
    assert sorted(t["turn"] for t in got["turns"]) == ["s1", "s2"]
    exp = c.get("/record/traces/columns?days=2&format=jsonl", headers=ok)
    assert exp.headers["content-type"].startswith("application/x-ndjson")
    rows = [json.loads(line) for line in exp.text.splitlines()]
    assert sorted(r["turn"] for r in rows) == ["s1", "s2"] and all(r["used"]["computed"] is False for r in rows)
    assert c.get("/record/traces/columns?format=csv", headers=ok).status_code == 422


def test_ids_level_trace_drops_words_from_item_metadata(tmp_path):
    """The plain trace endpoint at ids level kept a provenance item's metadata (a topic,
    in words). It keeps only source, id, hash and chars now, like the policy path."""
    _log(tmp_path)
    panel.set_answers({"traces": "ids"}, data_dir=tmp_path)
    t = turn_trace.one("s1", data_dir=tmp_path)
    assert t["context"]["sections"][0]["items"] == [
        {"source": "opinion", "id": "opinions:1", "hash": "x", "chars": 9}]
    assert "swifts" not in json.dumps(t)
