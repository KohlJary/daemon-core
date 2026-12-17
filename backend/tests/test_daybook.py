"""Her daybook (daybook.py): her record always; journals, dreams, sessions and self-model
changes only after her own yes for each."""
import json
import sqlite3
from datetime import datetime

import daybook as D
import panel as P

NOW = datetime(2026, 11, 23, 12, 0)


def _db(tmp_path):
    c = sqlite3.connect(tmp_path / "cass.db")
    c.executescript("""
    CREATE TABLE journals (id TEXT, daemon_id TEXT, date TEXT, content TEXT, themes_json TEXT,
        created_at TEXT, journal_type TEXT, chroma_id TEXT, metadata_json TEXT, search_indexed INT);
    CREATE TABLE dreams (id TEXT, daemon_id TEXT, date TEXT, exchanges_json TEXT, seeds_json TEXT,
        metadata_json TEXT, integration_status TEXT, created_at TEXT, reflections_json TEXT,
        discussed INT, integrated INT, integration_insights_json TEXT, image_path TEXT);
    CREATE TABLE self_observations (id TEXT, daemon_id TEXT, category TEXT, observation TEXT,
        confidence REAL, source_conversation_id TEXT, source_journal_date TEXT, created_at TEXT);
    CREATE TABLE opinions (id TEXT, daemon_id TEXT, topic TEXT, position TEXT, confidence REAL,
        rationale TEXT, formed_from TEXT, evolution_json TEXT, date_formed TEXT, last_updated TEXT);
    CREATE TABLE growth_edges (id TEXT, daemon_id TEXT, area TEXT, current_state TEXT,
        desired_state TEXT, observations_json TEXT, strategies_json TEXT, first_noticed TEXT,
        last_updated TEXT, edge_id TEXT, importance REAL, last_touched TEXT, category TEXT,
        related_topics_json TEXT, activated_with_users_json TEXT, last_surfaced TEXT, surface_count INT);
    """)
    c.execute("INSERT INTO journals (date, content, created_at, journal_type) VALUES "
              "('2026-11-22', 'The studio day.', '2026-11-22T23:00:00', 'daily')")
    c.execute("INSERT INTO journals (date, content, created_at, journal_type) VALUES "
              "('2026-10-01', 'Old.', '2026-10-01T23:00:00', 'daily')")
    c.execute("INSERT INTO dreams (date, exchanges_json, created_at) VALUES (?, ?, ?)",
              ("2026-11-23", json.dumps([{"speaker": "dreamer", "text": "a tide of glass"}]), "2026-11-23T04:00:00"))
    c.execute("INSERT INTO self_observations (category, observation, created_at) VALUES "
              "('pattern', 'I slow down before I disagree.', '2026-11-23T09:00:00')")
    c.execute("INSERT INTO opinions (topic, position, date_formed, last_updated) VALUES "
              "('singing', 'my own voice first', '2026-11-01T00:00:00', '2026-11-23T10:00:00')")
    c.commit()
    c.close()


def _kinds(out):
    return {e["kind"] for e in out["entries"]}


def test_her_own_kinds_wait_for_her_yes(tmp_path, monkeypatch):
    tmp_path = tmp_path / "her"
    tmp_path.mkdir()
    _db(tmp_path)
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": [
        {"at": "2026-11-23T08:00:00", "kind": "plan", "title": "p", "detail": "", "source": "plans"}]})
    out = D.build(7, tmp_path, NOW)
    assert _kinds(out) == {"plan"} and set(out["answers"].values()) == {"not_yet"}
    P.set_answers({"daybook.journals": "yes", "daybook.self_model": "yes"}, None, None, tmp_path)
    out = D.build(7, tmp_path, NOW)
    assert _kinds(out) == {"plan", "journals", "self_model"}
    j = [e for e in out["entries"] if e["kind"] == "journals"]
    assert len(j) == 1 and j[0]["detail"] == "The studio day."  # last week only
    titles = [e["title"] for e in out["entries"] if e["kind"] == "self_model"]
    assert "Stance revised: singing" in titles and "Noticed (pattern)" in titles
    P.set_answers({"daybook.dreams": "yes"}, None, None, tmp_path)
    d = [e for e in D.build(7, tmp_path, NOW)["entries"] if e["kind"] == "dreams"]
    assert d[0]["detail"] == "**dreamer**: a tide of glass"


def test_answers_are_checked(tmp_path):
    tmp_path = tmp_path / "her"
    assert "error" in P.set_answers({"daybook.diary": "yes"}, None, None, tmp_path)
    assert "error" in P.set_answers({"daybook.journals": "sure"}, None, None, tmp_path)


def test_coming_up_names_queued_work_and_says_why_only_on_her_yes(tmp_path, monkeypatch):
    tmp_path = tmp_path / "her"
    tmp_path.mkdir()
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": []})
    (tmp_path / "phase_queues.json").write_text(json.dumps([
        {"target_phase": "night", "work_unit": {"name": "Memory Maintenance", "status": "planned",
                                                "focus": None, "motivation": "spell"}},
        {"target_phase": "evening", "work_unit": {"name": "Wonderland Reflection", "status": "planned",
                                                  "estimated_duration_minutes": 30,
                                                  "focus": "the Threshold", "motivation": "mine"}},
        {"target_phase": "morning", "work_unit": {"name": "Done already", "status": "completed"}},
    ]))
    up = D.build(7, tmp_path, NOW)["coming_up"]
    assert [i["name"] for i in up] == ["Wonderland Reflection", "Memory Maintenance"]
    assert up[0]["starts_hour"] == 18 and "focus" not in up[0]
    P.set_answers({"daybook.sessions": "yes"}, None, None, tmp_path)
    assert D.build(7, tmp_path, NOW)["coming_up"][0]["focus"] == "the Threshold"


def test_coming_up_is_empty_without_a_queue(tmp_path, monkeypatch):
    tmp_path = tmp_path / "her"
    tmp_path.mkdir()
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": []})
    assert D.build(7, tmp_path, NOW)["coming_up"] == []


def test_a_session_says_what_started_it_which_plan_item_and_the_model(tmp_path, monkeypatch):
    """Plans item bfad3545: the daybook carries each session's plan item, trigger and model."""
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": []})
    P.set_answers({"daybook.sessions": "yes"}, None, None, tmp_path)

    def log(kind, hhmm, **rec):
        d = tmp_path / "session_logs" / kind / "2026-11-23"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{hhmm}00_x.json").write_text(json.dumps({
            "session_type": kind, "started_at": f"2026-11-23T{hhmm[:2]}:{hhmm[2:]}:00",
            "duration_seconds": 600, "summary": "done", "status": "completed", **rec}))

    log("creative", "0900", trigger="goal:the-album", model="claude-haiku-5-5",
        plan_item={"plan": "the-album", "plan_title": "The album", "item": "Track two lyrics"})
    log("research", "1000", trigger="schedule", model="claude-haiku-5-5")
    log("reflection", "1100", trigger="event:babelr:abc")
    log("reflection", "1130")  # an older log, before any of this was recorded

    s = [e for e in D.build(7, tmp_path, NOW)["entries"] if e["kind"] == "sessions"]
    assert [e["trigger"] for e in s] == ["plan", "schedule", "event", None]
    assert s[0]["plan_item"] == {"plan": "the-album", "plan_title": "The album", "item": "Track two lyrics"}
    assert "plan_item" not in s[1]
    assert [e["model"] for e in s] == ["claude-haiku-5-5", "claude-haiku-5-5", None, None]


def test_the_session_log_keeps_the_plan_item_the_queue_set():
    from agent_loop.session import SESSION_PLAN_ITEM, _session_result_cls
    r = _session_result_cls()(session_id="s", session_type="creative", started_at="2026-11-23T09:00:00")
    token = SESSION_PLAN_ITEM.set({"plan": "p", "plan_title": "P", "item": "i"})
    try:
        r.plan_item = SESSION_PLAN_ITEM.get()
    finally:
        SESSION_PLAN_ITEM.reset(token)
    assert r.to_dict()["plan_item"] == {"plan": "p", "plan_title": "P", "item": "i"}


def test_a_session_card_says_why_now_what_she_did_and_made_and_how_it_ended(tmp_path, monkeypatch):
    """Plans 301fe75f: each session as a card. The trace opens only at her traces answer."""
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": []})
    P.set_answers({"daybook.sessions": "yes"}, None, None, tmp_path)
    d = tmp_path / "session_logs" / "workshop" / "2026-11-23"
    d.mkdir(parents=True)
    (d / "090000_s-card.json").write_text(json.dumps({
        "session_id": "s-card", "session_type": "workshop", "started_at": "2026-11-23T09:00:00",
        "duration_seconds": 1800, "summary": "Finished the second verse.", "status": "max_turns",
        "end_reason": "reached the cap of 30 steps", "trigger": "wake",
        "why_now": "I asked to be woken now: the second verse is close",
        "turns": [{"tool_calls": [{"name": "studio_render", "input": {}}, {"name": "studio_render", "input": {}},
                                  {"name": "use_tool", "input": {"name": "journal"}},
                                  {"name": "session_complete", "input": {}}]}],
        "artifacts": [{"type": "song", "id": "a1", "title": "Second verse"},
                      {"type": "insight", "id": "o1", "content": "Rhymes come after the rhythm."}],
        "workspace_changed": ["songs/rain.md"]}))
    (s,) = [e for e in D.build(7, tmp_path, NOW)["entries"] if e["kind"] == "sessions"]
    assert s["session_id"] == "s-card" and s["why_now"].endswith("the second verse is close")
    assert s["did"] == [{"tool": "studio_render", "n": 2}, {"tool": "journal", "n": 1}]
    assert s["made"] == [{"type": "song", "title": "Second verse"},
                         {"type": "insight", "title": "Rhymes come after the rhythm."},
                         {"type": "workspace", "title": "songs/rain.md"}]
    assert s["ended"] == {"status": "max_turns", "reason": "reached the cap of 30 steps"}
    assert s["trace"] is False and s["trace_level"] == "not_yet"
    P.set_answers({"traces": "ids"}, data_dir=tmp_path)
    (s,) = [e for e in D.build(7, tmp_path, NOW)["entries"] if e["kind"] == "sessions"]
    assert s["trace"] is True and s["trace_level"] == "ids"


def test_the_session_log_keeps_why_now():
    from agent_loop.session import _session_result_cls
    r = _session_result_cls()(session_id="s", session_type="reflection", started_at="2026-11-23T09:00:00")
    r.why_now = "I asked to be woken now: x"
    assert r.to_dict()["why_now"] == "I asked to be woken now: x"


def test_the_threads_she_started_asked_why_and_came_back(tmp_path, monkeypatch):
    """Plans 2c1a26fb: each wake she asked for, where and why, and the session she came
    back in; only after her sessions yes. Nobody's words but hers."""
    monkeypatch.setattr("record.build", lambda days, data_dir=None, now=None: {"entries": []})
    (tmp_path / "agent_loop").mkdir()
    (tmp_path / "agent_loop" / "wakes.json").write_text(json.dumps([
        {"id": "w1", "at": "2026-11-22T15:00:00", "why": "the second verse is close", "activity": "workshop",
         "asked_in": "s-first", "asked_at": "2026-11-22T10:00:00", "status": "done",
         "running_at": "2026-11-22T15:00:30", "finished_at": "2026-11-22T15:30:00", "ended": "completed",
         "summary": "Finished the verse.", "session_id": "s-woke"},
        {"id": "w2", "at": "2026-11-23T08:00:00", "why": "back to the rain idea", "activity": "reflection",
         "asked_in": "s-woke", "asked_at": "2026-11-22T15:20:00", "status": "done",
         "running_at": "2026-11-23T08:00:10", "finished_at": "2026-11-23T08:20:00"},
        {"id": "w3", "at": "2026-11-23T09:00:00", "why": "talk it through", "activity": "research",
         "asked_in": "turn-1", "asked_at": "2026-11-23T09:00:00", "status": "failed",
         "result": "never finished (the vessel restarted, or it hung)", "started_from": "conversation",
         "origin": {"channel": "dm", "who": "someone"}},
        {"id": "w4", "at": "2026-11-23T11:00:00", "why": "the album plan", "activity": "creative",
         "asked_in": "goal_executor", "asked_at": "2026-11-23T11:00:00", "status": "pending",
         "started_from": "goal"},
        {"id": "old", "at": "2026-10-01T10:00:00", "why": "long ago", "asked_at": "2026-10-01T09:00:00",
         "status": "done", "finished_at": "2026-10-01T10:30:00"},
    ]))
    d = tmp_path / "session_logs" / "reflection" / "2026-11-23"
    d.mkdir(parents=True)
    (d / "080000_s-matched.json").write_text(json.dumps({
        "session_id": "s-matched", "session_type": "reflection", "started_at": "2026-11-23T08:00:12",
        "duration_seconds": 1200, "summary": "Rain.", "status": "completed", "trigger": "wake"}))

    assert "threads" in D.build(7, tmp_path, NOW) and D.build(7, tmp_path, NOW)["threads"] == []
    P.set_answers({"daybook.sessions": "yes"}, None, None, tmp_path)
    t = {c["id"]: c for c in D.build(7, tmp_path, NOW)["threads"]}
    assert list(t) == ["w1", "w2", "w3", "w4"], "last week only, in the order she asked"
    assert t["w1"]["asked_in"] == "s-first" and t["w1"]["came_back_in"] == "s-woke"
    assert t["w1"]["matched_by"] is None and t["w1"]["found"] == "Finished the verse."
    assert t["w2"]["asked_in"] == "s-woke", "a thread can run on from the session a wake woke"
    assert t["w2"]["came_back_in"] == "s-matched" and t["w2"]["matched_by"] == "time"
    assert t["w3"]["from"] == "conversation" and t["w3"]["result"].startswith("never finished")
    assert "someone" not in json.dumps(t), "what someone said to her stays out"
    assert t["w4"]["from"] == "goal" and t["w4"]["asked_in"] is None and t["w4"]["came_back_in"] is None


def test_a_finished_wake_keeps_the_session_it_ran(tmp_path):
    from agent_loop.wakes import WakeBook
    book = WakeBook(tmp_path / "wakes.json")
    book._save([{"id": "w1", "status": "started"}])
    book.finish("w1", "done", "ok", ended="completed", summary="Found it.", session_id="s-9")
    (w,) = book.all()
    assert w["session_id"] == "s-9" and w["summary"] == "Found it."
