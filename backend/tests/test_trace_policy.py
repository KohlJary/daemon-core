"""Her trace access rules (trace_policy.py, Plans 9465afe4): she writes them in her
workspace; deny wins, then ask, then allow; an ask asks her and her answer is logged."""
import json
from datetime import datetime

import pytest

import panel
import trace_policy as tp
import turn_trace

NOW = datetime(2026, 12, 16, 12, 0, 0)


def _log(dd, sid="s1"):
    log = {
        "session_id": sid, "session_type": "research", "trigger": "schedule", "status": "completed",
        "started_at": "2026-12-16T09:00:00", "completed_at": "2026-12-16T09:10:00", "summary": "My reply.",
        "prompt_provenance": [{"section": "self", "hash": "h", "chars": 3, "items": [
            {"source": "opinion", "id": "opinions:1", "hash": "x", "chars": 9, "topic": "counting"}]}],
        "turns": [{"turn_number": 1, "timestamp": "2026-12-16T09:01:00", "content": "My thinking.",
                   "tool_calls": [{"id": "a", "name": "web_search", "input": {"q": "swifts"}},
                                  {"id": "b", "name": "write_file", "input": {"path": "n.md"}}],
                   "tool_results": [{"tool_name": "web_search", "result": {"hits": 3}},
                                    {"tool_name": "write_file", "result": {"ok": True}}]}],
    }
    p = dd / "session_logs" / "research" / "2026-12-16"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"20261216_090000_{sid}.json").write_text(json.dumps(log))
    return log


def _rules(dd, rules, name="TRACE_ACCESS.json"):
    (dd / "workspace").mkdir(parents=True, exist_ok=True)
    body = json.dumps({"version": 1, "rules": rules})
    if name.endswith(".yaml"):
        import yaml
        body = yaml.safe_dump({"version": 1, "rules": rules})
    (dd / "workspace" / name).write_text(body)


def test_deny_wins_then_ask_then_allow():
    p = {"rules": [{"viewer": "*", "parts": list(tp.PARTS), "decision": "allow"},
                   {"viewer": "auditor:*", "parts": ["reasoning"], "decision": "ask"},
                   {"viewer": "auditor:eve", "parts": ["reasoning"], "decision": "deny"}]}
    assert tp.decide(p, "auditor:bob", "reasoning") == "ask"
    assert tp.decide(p, "auditor:eve", "reasoning") == "deny"
    assert tp.decide(p, "public", "reasoning") == "allow"
    assert tp.decide({"rules": []}, "operator", "structure") == "deny"   # nothing allows: withheld


def test_bad_rules_are_named_and_dropped_not_guessed():
    rules, problems = tp.validate({"rules": [
        {"viewer": "operator", "parts": "*", "decision": "allow"},
        {"viewer": "everyone", "parts": ["structure"], "decision": "allow"},
        {"viewer": "public", "parts": ["thoughts"], "decision": "allow"},
        {"viewer": "public", "parts": ["structure"], "decision": "maybe"}]})
    assert len(rules) == 1 and len(problems) == 3
    assert tp.validate([])[1]


def test_unreadable_file_withholds_everything(tmp_path):
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "TRACE_ACCESS.json").write_text("{not json")
    _log(tmp_path)
    assert turn_trace.one("s1", tmp_path, viewer="operator") is None
    assert tp.load(tmp_path)["problems"]


def test_no_file_means_her_panel_answer_as_before(tmp_path):
    _log(tmp_path)
    assert turn_trace.one("s1", tmp_path) is None   # not_yet
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    t = turn_trace.one("s1", tmp_path)
    assert t["level"] == "full" and t["steps"][0]["text"] == "My thinking."
    assert turn_trace.one("s1", tmp_path, viewer="auditor:bob")["level"] == "full"
    assert turn_trace.one("s1", tmp_path, viewer="public") is None


def test_her_file_governs_each_part_for_each_reader(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "no"}, data_dir=tmp_path)   # the file, once she writes one, is what holds
    _rules(tmp_path, [{"viewer": "operator", "parts": "*", "decision": "allow"},
                      {"viewer": "public", "parts": ["structure", "tools"], "decision": "allow"},
                      {"viewer": "*", "parts": ["writes"], "decision": "deny"}])
    op = turn_trace.one("s1", tmp_path, viewer="operator")
    assert op["access"]["withheld"] == ["writes"]
    assert op["steps"][0]["text"] == "My thinking."
    assert op["steps"][0]["tool_calls"][1]["input"]["hash"]           # write_file: a hash only
    pub = turn_trace.one("s1", tmp_path, viewer="public")
    s = pub["steps"][0]
    assert s["text"] == "" and s["text_digest"]["chars"] == len("My thinking.")
    assert s["tool_calls"][0]["input"] == {"q": "swifts"}             # tools: shown
    assert s["tool_calls"][1]["name"] == "write_file" and "path" not in s["tool_calls"][1]["input"]
    assert pub["end"]["reply"] is None
    item = pub["context"]["sections"][0]["items"][0]
    assert item == {"source": "opinion", "id": "opinions:1", "hash": "x", "chars": 9}   # no retrieved text
    assert pub["level"] == "partial"
    assert turn_trace.one("s1", tmp_path, viewer="auditor:bob") is None   # nothing opens structure to him


def test_yaml_works_too(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "public", "parts": ["structure"], "decision": "allow"}], "TRACE_ACCESS.yaml")
    assert turn_trace.one("s1", tmp_path, viewer="public")["level"] == "ids"


def test_ask_withholds_asks_her_once_and_her_answer_holds(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "auditor:*", "parts": ["structure"], "decision": "allow"},
                      {"viewer": "auditor:*", "parts": ["reasoning"], "decision": "ask"}])
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    assert "reasoning" in t["access"]["withheld"] and len(t["access"]["asked"]) == 1
    turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    asks = tp.pending(tmp_path)
    assert len(asks) == 1 and asks[0]["viewer"] == "auditor:bob" and asks[0]["part"] == "reasoning"
    assert "auditor:bob" in tp.asks_section(tmp_path)
    # A list doesn't ask her
    turn_trace.recent(7, 20, tmp_path, now=NOW, viewer="auditor:carol")
    assert len(tp.pending(tmp_path)) == 1
    got = tp.run_answer_tool({"ask": asks[0]["id"], "decision": "allow", "note": "Bob can see this one."},
                             tmp_path)
    assert got["success"] and tp.pending(tmp_path) == []
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    assert t["steps"][0]["text"] == "My thinking." and t["access"]["asked"] == []
    logged = (tmp_path / "trace_policy" / "answers.jsonl").read_text()
    assert "Bob can see this one." in logged
    assert tp.answer(asks[0]["id"], "deny", data_dir=tmp_path)["error"]   # answered already
    assert tp.answer("ask-nope", "allow", data_dir=tmp_path)["error"]
    assert tp.answer(asks[0]["id"], "maybe", data_dir=tmp_path)["error"]


def test_a_denied_ask_stays_withheld(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "public", "parts": ["structure"], "decision": "allow"},
                      {"viewer": "public", "parts": ["tools"], "decision": "ask"}])
    turn_trace.one("s1", tmp_path, viewer="public")
    tp.answer(tp.pending(tmp_path)[0]["id"], "deny", data_dir=tmp_path)
    t = turn_trace.one("s1", tmp_path, viewer="public")
    assert "tools" in t["access"]["withheld"] and t["access"]["asked"] == []


def test_live_events_follow_her_rules_without_asking(tmp_path):
    _rules(tmp_path, [{"viewer": "public", "parts": ["structure"], "decision": "allow"},
                      {"viewer": "public", "parts": ["reasoning"], "decision": "ask"}])
    p = tp.load(tmp_path)
    ev = tp.shape_event({"ev": "text", "id": "s1", "text": "hi"}, "public", p, tmp_path)
    assert ev["text"] == "" and ev["text_digest"]["chars"] == 2
    assert tp.shape_event({"ev": "text", "id": "s1", "text": "hi"}, "auditor:x", p, tmp_path) is None
    assert tp.pending(tmp_path) == []


def test_writes_are_told_from_other_tools():
    for w in ("write_file", "social_post", "babelr_dm", "update_growth_edge", "say", "homepage_save_page"):
        assert tp.is_write(w), w
    for r in ("web_search", "read_file", "fetch_url", "recall_memories", "social_read"):
        assert not tp.is_write(r), r


@pytest.mark.parametrize("v,ok", [("operator", True), ("public", True), ("auditor:robokohl", True),
                                  ("auditor:*", True), ("*", True), ("auditor:", False), ("kohl", False)])
def test_viewers(v, ok):
    assert tp.viewer_ok(v) is ok


def test_a_shaped_trace_is_still_a_house_turn_trace_and_the_rules_have_a_schema(tmp_path):
    import jsonschema
    from pathlib import Path
    _log(tmp_path)
    rules = [{"viewer": "public", "parts": ["structure", "tools"], "decision": "allow"},
             {"viewer": "*", "parts": ["reasoning"], "decision": "ask"}]
    _rules(tmp_path, rules)
    jsonschema.validate(turn_trace.one("s1", tmp_path, viewer="public"), turn_trace.schema())
    schema = json.loads((Path(__file__).resolve().parents[2] / "docs" / "schemas"
                         / "trace-access-1.schema.json").read_text())
    jsonschema.validate({"version": 1, "rules": rules}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"rules": [{"viewer": "kohl", "decision": "allow"}]}, schema)
