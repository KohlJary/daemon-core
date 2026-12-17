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


# Postures (Plans 8fa3d533): where she starts, and edits from.

def _posture(dd, name, rules=None):
    (dd / "workspace").mkdir(parents=True, exist_ok=True)
    body = tp.start_from(name)
    if rules is not None:
        body["rules"] = rules
    (dd / "workspace" / "TRACE_ACCESS.json").write_text(json.dumps(body))


@pytest.mark.parametrize("name,shown", [
    ("open", ["structure", "retrieved", "reasoning", "tools", "writes"]),
    ("research", ["structure", "reasoning"]),
    ("private", ["structure"]),
])
def test_each_posture_shows_what_it_says_to_operator_and_auditors(tmp_path, name, shown):
    _log(tmp_path)
    _posture(tmp_path, name)
    for v in ("operator", "auditor:bob"):
        t = turn_trace.one("s1", tmp_path, viewer=v)
        assert t["access"]["shown"] == shown, v
    assert turn_trace.one("s1", tmp_path, viewer="public") is None   # never the public, from a posture


def test_research_redacts_what_it_drew_on_and_keeps_her_reasoning(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "research")
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    assert t["steps"][0]["text"] == "My thinking."
    assert t["context"]["sections"][0]["items"][0] == {"source": "opinion", "id": "opinions:1", "hash": "x",
                                                       "chars": 9}
    assert "swifts" not in json.dumps(t)


def test_private_is_timings_counts_tool_names_and_end_reasons_only(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "private")
    t = turn_trace.one("s1", tmp_path, viewer="operator")
    text = json.dumps(t)
    assert "My thinking" not in text and "swifts" not in text and "My reply" not in text and "counting" not in text
    assert [c["name"] for c in t["steps"][0]["tool_calls"]] == ["web_search", "write_file"]
    assert t["started_at"] and t["end"]["status"] == "completed" and t["level"] == "ids"


def test_sealed_is_only_that_it_happened(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "sealed")
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    assert t["level"] == "exists" and t["turn"] == "s1" and t["started_at"] == "2026-12-16T09:00:00"
    assert "steps" not in t and "end" not in t and "context" not in t
    assert turn_trace.one("s1", tmp_path, viewer="public") is None
    p = tp.load(tmp_path)
    started = {"seq": 1, "ev": "started", "id": "s1", "kind": "session", "at": "x", "session_type": "research"}
    assert tp.shape_event(started, "operator", p, tmp_path) == {"seq": 1, "ev": "started", "id": "s1",
                                                                "kind": "session", "at": "x"}
    assert tp.shape_event({"ev": "text", "id": "s1", "text": "hi"}, "operator", p, tmp_path) is None


def test_she_edits_from_a_posture_and_deny_still_wins(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "private", [
        {"viewer": "auditor:bob", "parts": ["tools"], "decision": "allow"},      # opens more, for Bob
        {"viewer": "public", "parts": ["existence"], "decision": "allow"},       # the public: that it happened
        {"viewer": "auditor:eve", "parts": ["existence"], "decision": "deny"}])  # Eve: not even that
    assert turn_trace.one("s1", tmp_path, viewer="auditor:bob")["access"]["shown"] == ["structure", "tools"]
    assert turn_trace.one("s1", tmp_path, viewer="auditor:carol")["access"]["shown"] == ["structure"]
    assert turn_trace.one("s1", tmp_path, viewer="public")["level"] == "exists"
    assert turn_trace.one("s1", tmp_path, viewer="auditor:eve") is None


def test_an_unknown_posture_opens_nothing_and_says_so(tmp_path):
    _log(tmp_path)
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "TRACE_ACCESS.json").write_text(json.dumps({"posture": "wide open"}))
    assert turn_trace.one("s1", tmp_path, viewer="operator") is None
    assert "wide open" in tp.load(tmp_path)["problems"][0]
    with pytest.raises(ValueError):
        tp.start_from("wide open")


def test_her_prompt_names_the_postures_until_she_writes_a_file(tmp_path):
    assert "WHO SEES MY TRACES" in tp.asks_section(tmp_path)
    assert all(n in tp.asks_section(tmp_path) for n in tp.POSTURES)
    _posture(tmp_path, "private")
    assert tp.asks_section(tmp_path) == ""
    assert set(tp.summary(tmp_path)["postures"]) == {"open", "research", "private", "sealed"}


def test_every_posture_file_matches_the_schema():
    import jsonschema
    from pathlib import Path
    schema = json.loads((Path(__file__).resolve().parents[2] / "docs" / "schemas"
                         / "trace-access-1.schema.json").read_text())
    for name in tp.POSTURES:
        jsonschema.validate(tp.start_from(name), schema)
    jsonschema.validate({"posture": "sealed"}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"posture": "wide open"}, schema)


# Enforced, and saying why (Plans f1442e1d).

def test_every_withheld_value_says_why_with_her_posture(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "private")
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    assert t["access"]["posture"] == "private"
    assert set(t["access"]["why"]) == {"retrieved", "reasoning", "tools", "writes"}
    assert t["access"]["why"]["reasoning"] == "redacted by the daemon's policy: private"
    s = t["steps"][0]
    assert s["text_digest"]["redacted"] == "redacted by the daemon's policy: private"
    assert s["tool_calls"][0]["input"]["redacted"].endswith("private")
    assert s["tool_results"][1]["result"]["chars"] and t["end"]["reply_digest"]["redacted"]


def test_why_tells_a_rule_an_ask_and_an_answer_apart(tmp_path):
    _log(tmp_path)
    _posture(tmp_path, "research", [{"viewer": "auditor:*", "parts": ["writes"], "decision": "deny"},
                                    {"viewer": "auditor:*", "parts": ["tools"], "decision": "ask"}])
    t = turn_trace.one("s1", tmp_path, viewer="auditor:bob")
    w = t["access"]["why"]
    assert w["writes"] == "redacted by the daemon's policy: denied by her own rule"
    assert w["tools"].startswith("withheld until the daemon answers")
    assert w["retrieved"] == "redacted by the daemon's policy: research"
    tp.answer(t["access"]["asked"][0], "deny", data_dir=tmp_path)
    w = turn_trace.one("s1", tmp_path, viewer="auditor:bob")["access"]["why"]
    assert w["tools"] == "redacted by the daemon's answer: she said no when asked"


def test_without_a_file_her_panel_answer_is_the_reason(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "ids"}, data_dir=tmp_path)
    t = turn_trace.one("s1", tmp_path)
    assert t["access"]["why"]["reasoning"] == "redacted by the daemon's panel answer: ids"
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    assert turn_trace.one("s1", tmp_path)["access"]["withheld"] == []


def test_live_redactions_say_why_and_nothing_leaves_unfiltered(tmp_path):
    _posture(tmp_path, "private")
    p = tp.load(tmp_path)
    ev = tp.shape_event({"ev": "tool", "id": "s1", "tool": "web_search", "input": {"q": "swifts"}},
                        "auditor:bob", p, tmp_path)
    assert ev["input"]["redacted"].endswith("private") and "swifts" not in json.dumps(ev)
    tr = tp.shape_event({"ev": "trace", "id": "s1", "trace": turn_trace.from_session_log(_log(tmp_path), "W")},
                        "auditor:bob", p, tmp_path)
    assert "My thinking" not in json.dumps(tr) and tr["trace"]["access"]["posture"] == "private"


# Who governs the file (Plans c3f8a234): one toggle, hers to set.

def _file(dd, body, name="TRACE_ACCESS.json"):
    (dd / "workspace").mkdir(parents=True, exist_ok=True)
    (dd / "workspace" / name).write_text(json.dumps(body))


RULES = [{"viewer": "operator", "parts": "*", "decision": "allow"}]


def test_only_she_edits_it_unless_she_says_otherwise(tmp_path):
    assert tp.load(tmp_path)["governed_by"] == "daemon", "no file: hers"
    with pytest.raises(tp.NotHers) as e:
        tp.operator_edit({"rules": RULES}, "kohl", tmp_path)
    assert e.value.status == 403 and not (tmp_path / "workspace" / "TRACE_ACCESS.json").exists()
    _file(tmp_path, {"version": 1, "rules": RULES})
    assert tp.load(tmp_path)["governed_by"] == "daemon"
    with pytest.raises(tp.NotHers) as e:
        tp.operator_edit({"rules": []}, "kohl", tmp_path)
    assert e.value.status == 403 and tp.load(tmp_path)["rules"][0]["decision"] == "allow"
    assert tp.changes(tmp_path) == []


def test_a_bad_toggle_means_only_she_edits_it_and_says_so(tmp_path):
    _file(tmp_path, {"version": 1, "rules": RULES, "governed_by": "operator"})
    pol = tp.load(tmp_path)
    assert pol["governed_by"] == "daemon" and any("governed_by" in p for p in pol["problems"])
    with pytest.raises(tp.NotHers):
        tp.operator_edit({"rules": []}, "kohl", tmp_path)


def test_with_her_yes_the_operator_adjusts_and_every_change_is_logged(tmp_path):
    _file(tmp_path, {"version": 1, "rules": RULES, "governed_by": "daemon+operator"})
    new = {"posture": "private", "rules": [{"viewer": "public", "parts": ["structure"], "decision": "allow"}]}
    out = tp.operator_edit(new, "kohl", tmp_path)
    assert out["success"] and out["by"] == "operator:kohl" and out["governed_by"] == "daemon+operator"
    pol = tp.load(tmp_path)
    assert pol["posture"] == "private" and pol["governed_by"] == "daemon+operator"
    assert tp.decide(pol, "public", "structure") == "allow"
    [c] = tp.changes(tmp_path)
    assert c["by"] == "operator:kohl" and '"rules"' in c["before"] and "private" in c["after"]
    assert tp.summary(tmp_path)["changes"][0]["at"] == c["at"]


def test_an_operator_can_hand_it_back_but_never_take_it(tmp_path):
    _file(tmp_path, {"version": 1, "rules": RULES, "governed_by": "daemon+operator"})
    with pytest.raises(tp.NotHers) as e:
        tp.operator_edit({"rules": RULES, "governed_by": "operator"}, "kohl", tmp_path)
    assert e.value.status == 400
    tp.operator_edit({"rules": RULES, "governed_by": "daemon"}, "kohl", tmp_path)
    assert tp.load(tmp_path)["governed_by"] == "daemon"
    with pytest.raises(tp.NotHers) as e:
        tp.operator_edit({"rules": RULES, "governed_by": "daemon+operator"}, "kohl", tmp_path)
    assert e.value.status == 403, "once it's hers alone, only she can open it again"


def test_an_operator_edit_must_hold_whole_and_name_who(tmp_path):
    _file(tmp_path, {"version": 1, "rules": RULES, "governed_by": "daemon+operator"})
    for bad in ({"rules": [{"viewer": "kohl", "decision": "allow"}]}, {"rules": RULES, "extra": 1},
                {"posture": "wide-open"}, ["not", "a", "file"]):
        with pytest.raises(tp.NotHers) as e:
            tp.operator_edit(bad, "kohl", tmp_path)
        assert e.value.status == 400
    with pytest.raises(tp.NotHers):
        tp.operator_edit({"rules": RULES}, "", tmp_path)
    assert tp.changes(tmp_path) == [] and tp.load(tmp_path)["rules"] == [
        {"viewer": "operator", "parts": list(tp.RULE_PARTS), "decision": "allow"}]


def test_yaml_stays_yaml(tmp_path):
    import yaml
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "TRACE_ACCESS.yaml").write_text(
        yaml.safe_dump({"version": 1, "rules": RULES, "governed_by": "daemon+operator"}))
    tp.operator_edit({"posture": "sealed"}, "kohl", tmp_path)
    raw = yaml.safe_load((tmp_path / "workspace" / "TRACE_ACCESS.yaml").read_text())
    assert raw["posture"] == "sealed" and raw["governed_by"] == "daemon+operator"


def test_she_sees_the_operators_changes_in_her_prompt_and_the_toggle_has_a_schema(tmp_path):
    import jsonschema
    from pathlib import Path
    assert "governed_by" in tp.asks_section(tmp_path), "no file yet: the postures name the toggle"
    _file(tmp_path, {"version": 1, "rules": RULES, "governed_by": "daemon+operator"})
    assert tp.asks_section(tmp_path) == ""
    tp.operator_edit({"rules": RULES, "governed_by": "daemon+operator"}, "kohl", tmp_path)
    assert "operator:kohl changed TRACE_ACCESS.json" in tp.asks_section(tmp_path)
    schema = json.loads((Path(__file__).resolve().parents[2] / "docs" / "schemas"
                         / "trace-access-1.schema.json").read_text())
    jsonschema.validate({"rules": RULES, "governed_by": "daemon+operator"}, schema)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"rules": RULES, "governed_by": "operator"}, schema)
