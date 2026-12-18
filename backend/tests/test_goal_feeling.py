"""Thymos meets goals both ways (plan "Goals that drive", 0ecf3912): synthetic goals and a synthetic runner."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import features
from thymos import goal_feeling as G
from thymos.config import get_config

NOW = datetime(2026, 12, 18, 12, 0)


@pytest.fixture
def lever(monkeypatch):
    state = {"on": True}
    monkeypatch.setattr(G, "enabled", lambda: state["on"])
    return state


def _goal(gid, days_idle, *, gtype="work", status="active"):
    at = (NOW - timedelta(days=days_idle)).isoformat()
    return SimpleNamespace(id=gid, title=f"goal {gid}", goal_type=gtype, status=status,
                           progress=[{"kind": "progress", "timestamp": at}],
                           started_at=None, approved_at=None, created_at=at)


def test_off_in_every_profile(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_GOALS_FELT", raising=False)
    for profile in ("", "fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("goals_felt") is False


def test_config_has_the_three_events_and_no_anxiety():
    cfg = get_config()
    for name in G.EVENTS:
        assert cfg.get_event(name) is not None
    assert get_config().resolve_events("goal.completed", {}) == ["goal.completed"]
    stalled = cfg.get_event("goal.stalled")
    assert "anxiety" not in stalled.affect_deltas and not stalled.need_deltas
    assert get_config().resolve_events("goal.abandoned", {}) == []   # letting go isn't felt


def test_held_back_with_the_lever_off(lever):
    lever["on"] = False
    assert G.filter_resolved(["goal.completed"], {"goal_type": "work"}) == []
    assert G.filter_resolved(["message.received"], {}) == ["message.received"]
    lever["on"] = True
    assert G.filter_resolved(["goal.completed"], {"goal_type": "work"}) == ["goal.completed"]
    assert G.filter_resolved(["goal.completed"], {"goal_type": "need_driven"}) == []


async def test_a_stall_is_felt_once_and_again_only_after_it_moves(tmp_path, lever):
    felt = []

    async def feel(name, data):
        felt.append((name, data["goal_id"], data["days"]))

    goals = [_goal("a", 5), _goal("b", 1), _goal("c", 9, gtype="need_driven"), _goal("d", 9, status="completed")]
    assert await G.check_stalls("syn", feel, goals=goals, data_dir=tmp_path, now=NOW) == 1
    assert felt == [("goal.stalled", "a", 5)]
    # Still stalled the next day: not felt again (it never piles up).
    assert await G.check_stalls("syn", feel, goals=goals, data_dir=tmp_path, now=NOW + timedelta(days=1)) == 0
    goals[0].progress.append({"kind": "progress", "timestamp": (NOW + timedelta(days=1)).isoformat()})
    # It moved, then stalled anew: felt once more (and b, quiet since, has stalled by now too).
    assert await G.check_stalls("syn", feel, goals=goals, data_dir=tmp_path, now=NOW + timedelta(days=5)) == 2
    assert sorted(f[1] for f in felt[1:]) == ["a", "b"]
    assert json.loads((tmp_path / "goals_felt" / "stalls.json").read_text())["a"].startswith("2026-12-19")


async def test_no_stall_check_with_the_lever_off(tmp_path, lever):
    lever["on"] = False

    async def feel(*_):
        raise AssertionError("felt with the lever off")

    assert await G.check_stalls("syn", feel, goals=[_goal("a", 9)], data_dir=tmp_path, now=NOW) == 0
    assert not (tmp_path / "goals_felt").exists()


@pytest.fixture
def runner(monkeypatch):
    from thymos import persistence
    from thymos import shadow_runner as sr
    monkeypatch.setattr(persistence, "load_thymos_state", lambda *a, **k: None)
    monkeypatch.setattr(persistence, "save_thymos_state", lambda *a, **k: None)
    monkeypatch.setattr(persistence, "save_thymos_snapshot", lambda *a, **k: None)
    return sr.ThymosRunner(daemon_id="synthetic", auto_care_enabled=False)


async def test_the_runner_applies_a_finished_goal_only_with_the_lever(runner, lever):
    lever["on"] = False
    await runner.process_event("goal.completed", {"goal_id": "x", "goal_type": "work"})
    assert runner._event_log[-1]["resolved_as"] == []
    lever["on"] = True
    await runner.process_event("goal.completed", {"goal_id": "x", "goal_type": "work"})
    assert runner._event_log[-1]["resolved_as"] == ["goal.completed"]
    assert runner._event_log[-1]["need_delta"].get("competence_signal") == pytest.approx(0.15)
    await runner.process_event("goal.completed", {"goal_id": "y", "goal_type": "need_driven"})
    assert runner._event_log[-1]["resolved_as"] == []


async def test_the_tick_feels_stalls_at_most_every_few_hours(runner, lever, monkeypatch):
    calls = []

    async def fake(daemon_id, feel, **kw):
        calls.append(daemon_id)
        return 0
    monkeypatch.setattr(G, "check_stalls", fake)
    await runner._check_goal_stalls()
    await runner._check_goal_stalls()
    assert calls == ["synthetic"]
    lever["on"] = False
    runner._goal_stalls_checked_at = None
    await runner._check_goal_stalls()
    assert calls == ["synthetic"]


def test_progress_is_emitted_only_with_the_lever(lever, monkeypatch):
    from unified_goals import UnifiedGoalManager
    m = UnifiedGoalManager.__new__(UnifiedGoalManager)
    emitted = []
    goal = SimpleNamespace(progress=[], title="t", goal_type="work")
    monkeypatch.setattr(m, "get_goal", lambda gid: goal, raising=False)
    monkeypatch.setattr(m, "update_goal", lambda gid, **kw: goal, raising=False)
    monkeypatch.setattr(m, "_emit_goal_event", lambda e, d: emitted.append((e, d["kind"])), raising=False)
    m.add_progress("g", {"kind": "next_step", "step": "x"})      # adding a step isn't progress
    m.add_progress("g", {"kind": "next_step_done", "step": "x"})
    lever["on"] = False
    m.add_progress("g", {"kind": "progress", "note": "y"})
    assert emitted == [("goal.progressed", "next_step_done")]
