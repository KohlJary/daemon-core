"""The used column, live (Plans e17b7f32, on a33e2afb's method): with lever
used_marks on, a loop session's end marks which prompt items its output repeated
wording from; the log keeps marks, never text; each reader sees them only as far
as the daemon's rules let them see her words. A synthetic daemon only."""
import json
from types import SimpleNamespace

import features
import panel
import prompt_provenance as pp
import turn_columns as tc
import turn_trace
import used_marks

ITEM = "The heron waits at the weir every morning before the fog lifts."
QUOTE = "I keep thinking how the heron waits at the weir every morning."
OTHER = "A grey bird stands by the dam at dawn."            # a paraphrase: no shared run


def test_off_in_every_profile(monkeypatch):
    for profile in ("fresh", "full", "quiet", "test"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        monkeypatch.delenv("CASS_FEATURE_USED_MARKS", raising=False)
        assert features.is_enabled("used_marks") is False, profile


def test_texts_are_held_beside_the_items_never_in_them():
    with pp.collecting(keep_text=True) as items:
        pp.note("memory", "m1", ITEM, topic="herons")
    assert items.texts == [ITEM]
    assert ITEM not in json.dumps(items) and ITEM not in json.dumps(list(items))
    with pp.collecting(keep_text=False) as items:
        pp.note("memory", "m1", ITEM)
    assert items.texts == [] and len(items) == 1


def test_collecting_keeps_text_only_when_both_levers_are_on(levers):
    for prov, used, keep in ((False, True, False), (True, False, False), (True, True, True)):
        with levers(prompt_provenance=prov, used_marks=used):
            with pp.collecting() as items:
                pp.note("memory", "m1", ITEM)
        assert bool(items.texts) is keep, (prov, used)


def _sections():
    with pp.collecting(keep_text=True) as items:
        pp.note("memory", "m1", ITEM)
        pp.note("journal", "j1", OTHER)
        pp.note("felt", None, "curious and a little tired today, nothing else")
    return [SimpleNamespace(name="memories", items=items)]


def _steps(text, calls=()):
    return [SimpleNamespace(number=1, text=text, tool_calls=list(calls))]


def test_for_turn_is_none_with_the_lever_off(levers):
    with levers(prompt_provenance=True, used_marks=False):
        assert used_marks.for_turn(_sections(), _steps(QUOTE)) is None


def test_for_turn_marks_by_wording_in_steps_and_tool_inputs_and_keeps_no_text(levers):
    calls = [{"name": "write_file", "input": {"text": "the heron waits at the weir every morning"}}]
    with levers(prompt_provenance=True, used_marks=True):
        got = used_marks.for_turn(_sections(), _steps("At dawn a grey bird stood by the dam. " + QUOTE + " [[ctx:j1]]", calls))
    assert got["method"] == "overlap" and got["items_checked"] == 3 and got["outputs_checked"] == 2
    assert [m["id"] for m in got["marks"]] == ["m1"], "the paraphrase (j1) and the felt line aren't marked"
    m = got["marks"][0]
    assert m["method"] == "overlap" and m["section"] == "memories" and m["hash"] == pp.digest(ITEM)
    assert m["overlap"]["where"] == ["step:1", "tool:write_file"] and m["overlap"]["longest_run_words"] >= 8
    assert "declared" not in json.dumps(got), "a tag she wrote unasked isn't read as a citation"
    assert "heron" not in json.dumps(got), "marks carry no words"


def test_for_turn_without_kept_texts_marks_nothing(levers):
    with pp.collecting(keep_text=False) as items:
        pp.note("memory", "m1", ITEM)
    with levers(prompt_provenance=True, used_marks=True):
        got = used_marks.for_turn([SimpleNamespace(name="memories", items=items)], _steps(QUOTE))
    assert got["items_checked"] == 0 and got["marks"] == []


def test_for_turn_never_fails_a_turn(levers, monkeypatch):
    monkeypatch.setenv("CASS_STRICT", "0")   # production: logged, and the turn goes on
    class Bad:
        name = "x"

        @property
        def items(self):
            raise RuntimeError("boom")
    with levers(prompt_provenance=True, used_marks=True):
        got = used_marks.for_turn([Bad()], _steps(QUOTE))
    assert got["marks"] == [] and got["error"].startswith("not computed")


# --- the trace and the columns, per reader --------------------------------

MARKS = {"method": "overlap", "phrase_words": 5, "items_checked": 2, "outputs_checked": 3, "marks": [
    {"section": "memories", "source": "memory", "id": "m1", "hash": "aa", "method": "overlap",
     "overlap": {"where": ["step:1"], "longest_run_words": 9}},
    {"section": "memories", "source": "journal", "id": "j1", "hash": "bb", "method": "overlap",
     "overlap": {"where": ["tool:web_search"], "longest_run_words": 6}},
    {"section": "memories", "source": "letter", "id": "l1", "hash": "cc", "method": "overlap",
     "overlap": {"where": ["tool:write_file", "step:1"], "longest_run_words": 5}}]}


def _log(dd, used=MARKS, sid="s1"):
    log = {"session_id": sid, "session_type": "research", "status": "completed",
           "started_at": "2026-12-22T09:00:00", "completed_at": "2026-12-22T09:10:00", "summary": "Done.",
           "turns": [{"turn_number": 1, "content": "Thinking.",
                      "tool_calls": [{"id": "a", "name": "web_search", "input": {"q": "x"}},
                                     {"id": "b", "name": "write_file", "input": {"path": "n.md"}}],
                      "tool_results": []}],
           "prompt_provenance": [{"section": "memories", "hash": "h", "chars": 3, "items": [
               {"source": "memory", "id": "m1", "hash": "aa", "chars": 9},
               {"source": "journal", "id": "j1", "hash": "bb", "chars": 9},
               {"source": "letter", "id": "l1", "hash": "cc", "chars": 9}]}]}
    if used is not None:
        log["used_marks"] = used
    p = dd / "session_logs" / "research" / "2026-12-22"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"20261222_090000_{sid}.json").write_text(json.dumps(log))


def _rules(dd, rules):
    (dd / "workspace").mkdir(parents=True, exist_ok=True)
    (dd / "workspace" / "TRACE_ACCESS.json").write_text(json.dumps({"version": 1, "rules": rules}))


def test_a_full_reader_sees_every_mark_labelled(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path))["used"]
    assert used["computed"] is True and used["label"] == "Drew on (by wording)"
    assert [m["id"] for m in used["marks"]] == ["m1", "j1", "l1"]
    assert "paraphrase" in used["unmarked"] and "hidden_marks" not in used


def test_an_unmarked_turn_still_says_not_computed(tmp_path):
    _log(tmp_path, used=None)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path))["used"]
    assert used["computed"] is False and used["marks"] == [] and "used_marks" in used["why"]


def test_ids_level_withholds_the_marks_with_the_reason(tmp_path):
    _log(tmp_path)
    panel.set_answers({"traces": "ids"}, data_dir=tmp_path)
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path))["used"]
    assert used["marks"] == [] and "panel answer: ids" in used["withheld"]


def test_without_her_reasoning_a_reader_gets_no_marks(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "auditor:*", "parts": ["structure", "retrieved", "tools", "writes"],
                       "decision": "allow"}])
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path, viewer="auditor:ann"))["used"]
    assert used["marks"] == [] and used["withheld"].startswith("redacted")


def test_a_mark_in_a_hidden_tool_input_is_dropped_and_counted(tmp_path):
    _log(tmp_path)
    _rules(tmp_path, [{"viewer": "auditor:*", "parts": ["structure", "reasoning", "writes"],
                       "decision": "allow"}])
    used = tc.columns(turn_trace.one("s1", data_dir=tmp_path, viewer="auditor:ann"))["used"]
    got = {m["id"]: m["overlap"]["where"] for m in used["marks"]}
    assert got == {"m1": ["step:1"], "l1": ["tool:write_file", "step:1"]}, "web_search's input is hidden"
    assert used["hidden_marks"] == 1


def test_the_live_trace_event_is_shaped_the_same(tmp_path):
    import trace_live
    _log(tmp_path)
    log = json.loads(next((tmp_path / "session_logs").rglob("*.json")).read_text())
    ev = {"ev": "trace", "id": "s1", "trace": turn_trace.from_session_log(log, "Wren")}
    assert trace_live.shaped(ev, "ids")["trace"]["context"]["used"].get("withheld")
    assert len(trace_live.shaped(ev, "full")["trace"]["context"]["used"]["marks"]) == 3


def test_the_trace_keeps_only_id_keys_on_a_mark(tmp_path):
    bad = {"method": "overlap", "marks": [{"id": "m1", "hash": "aa", "method": "overlap", "text": ITEM,
                                           "overlap": {"where": ["step:1"], "longest_run_words": 7,
                                                       "run": "heron waits"}}]}
    _log(tmp_path, used=bad)
    panel.set_answers({"traces": "full"}, data_dir=tmp_path)
    assert "heron" not in json.dumps(turn_trace.one("s1", data_dir=tmp_path))


def test_the_trace_still_validates_against_the_house_schema(tmp_path):
    import jsonschema
    _log(tmp_path)
    log = json.loads(next((tmp_path / "session_logs").rglob("*.json")).read_text())
    jsonschema.validate(turn_trace.from_session_log(log, "Wren"), turn_trace.schema())
