"""The house turn trace (plan "Show the work", phase 1, c47aee3b): daemon-core's
session logs in the shape Pandemonium's cockpit stream also writes. Synthetic logs."""
import jsonschema
import pytest

import turn_trace as tt


def test_the_schema_is_the_pinned_house_copy():
    """Pandemonium keeps a byte-identical copy, pinned by the same constant in
    its tests/test_trace.py. Change both files and both pins together."""
    assert tt.schema_sha256() == tt.SCHEMA_SHA256
    assert tt.schema()["$id"] == tt.SCHEMA
    jsonschema.Draft202012Validator.check_schema(tt.schema())


def _log(**over):
    log = {"session_id": "s1", "session_type": "reflection", "kind": "session", "started_at": "2026-12-16T10:00:00",
           "completed_at": "2026-12-16T10:05:00", "status": "completed", "summary": "Quiet one.",
           "model": "claude-haiku-5-5", "prompt_sections": ["kernel", "seam"], "trigger": "scheduler",
           "total_input_tokens": 1200, "total_output_tokens": 80, "cache_read_tokens": 900,
           "turns": [{"turn_number": 1, "timestamp": "2026-12-16T10:01:00", "role": "assistant", "content": "Looking.",
                      "tool_calls": [{"id": "tu_1", "name": "journal", "input": {"q": "x"}}],
                      "tool_results": [{"tool_name": "journal", "result": {"error": "no journal yet"}}],
                      "token_usage": {"input": 1200, "output": 80}}]}
    log.update(over)
    return log


def test_a_session_log_without_provenance_names_its_sections_only():
    t = tt.from_session_log(_log(), agent="d1")
    jsonschema.validate(t, tt.schema())
    assert t["context"]["sections"] == [{"section": "kernel"}, {"section": "seam"}]
    step = t["steps"][0]
    assert step["tool_calls"] == [{"id": "tu_1", "name": "journal", "input": {"q": "x"}}]
    assert step["tool_results"][0]["error"] == "no journal yet"
    assert t["tokens"] == {"input": 1200, "output": 80, "cache_read": 900, "cache_write": None}


def test_provenance_becomes_the_contexts_items():
    prov = [{"section": "thymos", "hash": "ab" * 8, "chars": 40,
             "items": [{"source": "felt_state", "id": "2026-12-16T09:59:00", "hash": "cd" * 8, "chars": 20}]}]
    t = tt.from_session_log(_log(prompt_provenance=prov, prompt_cut=["housekeeping"]), agent="d1")
    jsonschema.validate(t, tt.schema())
    assert t["context"]["sections"][0]["items"][0]["source"] == "felt_state"
    assert t["context"]["cut"] == ["housekeeping"]


@pytest.mark.parametrize("raw,status", [("completed", "completed"), ("interrupted", "interrupted"),
                                        ("max_turns", "max_turns"), ("failed", "error")])
def test_status_keeps_the_shared_four_and_its_own_word(raw, status):
    t = tt.from_session_log(_log(status=raw, end_reason="why"), agent="d1")
    jsonschema.validate(t, tt.schema())
    assert t["end"]["status"] == status
    assert t["end"]["reason"] == ("why" if raw == status else f"{raw}: why")


def test_an_old_runner_log_reads_too():
    """Logs from before the loop have no kind, model, sections or cache counts."""
    old = {k: v for k, v in _log().items() if k not in ("kind", "model", "prompt_sections", "cache_read_tokens", "trigger")}
    t = tt.from_session_log(old, agent="d1")
    jsonschema.validate(t, tt.schema())
    assert t["kind"] == "session" and t["trigger"] == "reflection" and t["context"]["sections"] == []
