"""Five drives, one decision (plan "Goals that drive", 9b858d94): synthetic inputs only."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import features
from scheduling import drives as D
from scheduling import templates as T
from scheduling.day_phase import DayPhase
from scheduling.day_turn import SET_DAY_PLAN_DEF, DayPlanTool, set_day_plan_def
from scheduling.decision_engine import DecisionContext, SchedulingDecisionEngine
from scheduling.work_unit import WorkUnit
from thymos.models import Need
from tests.test_day_plan_moves import NOW, PLANS, _WS

NOW_N = NOW.replace(tzinfo=None) if getattr(NOW, "tzinfo", None) else NOW


def _goal(title, *, urgency="when_convenient", priority="P2", gtype="work", days_idle=0, step=None):
    at = (NOW_N - timedelta(days=days_idle)).isoformat()
    progress = [{"kind": "next_step", "step": step, "timestamp": at}] if step else [{"kind": "note", "timestamp": at}]
    return SimpleNamespace(title=title, urgency=urgency, priority=priority, goal_type=gtype,
                           progress=progress, started_at=at, updated_at=at, created_at=at)


def _hear(tmp_path, **kw):
    base = dict(data_dir=tmp_path, now=NOW_N, goals=[], needs=[], commitments=[], queued=[],
                last_done={}, growth_edges=0)
    base.update(kw)
    return D.hear("synthetic", **base)


def test_off_in_every_profile(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_FIVE_DRIVES", raising=False)
    for profile in ("", "fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("five_drives") is False


def test_five_drives_in_order_each_with_a_claim(tmp_path):
    heard = _hear(tmp_path)
    assert [d.name for d in heard] == list(D.DRIVES)
    assert all(d.claim for d in heard)
    assert heard[0].heard == 0 and heard[1].heard == 0 and heard[2].heard == 0


def test_goals_stalled_and_urgent_are_louder_and_need_driven_ones_are_the_needs_claim():
    quiet = D.hear_goals([_goal("tidy notes")], NOW_N)
    loud = D.hear_goals([_goal("finish the album", urgency="soon", days_idle=6, step="mix track 3")], NOW_N)
    assert loud.loudness > quiet.loudness
    assert "finish the album" in loud.claim and "mix track 3" in loud.claim and "6 days" in loud.claim
    only_needs = D.hear_goals([_goal("rest", gtype="need_driven", urgency="blocking")], NOW_N)
    assert only_needs.loudness == 0 and "no goals" in only_needs.claim


def test_needs_read_only_most_depleted_first():
    needs = [Need("creative_expression", current=0.2, threshold=0.3, preferred_low=0.5),
             Need("social_connection", current=0.45, preferred_low=0.5),
             Need("autonomy", current=0.9)]
    before = [n.current for n in needs]
    d = D.hear_needs(needs)
    assert d.claim.startswith("creative expression is low") and "threshold" in d.claim
    assert "social connection" in d.claim and "autonomy" not in d.claim
    assert "writing_session" in d.serves and "social" in d.serves
    assert [n.current for n in needs] == before   # nothing written
    assert D.hear_needs([Need("autonomy", current=0.9)]).loudness == 0


def test_schedule_hears_commitments_and_the_queue():
    d = D.hear_schedule([{"what": "send Wren the mix", "for_whom": "Wren", "state": "overdue"}],
                        [{"name": "Music", "template_id": "music"}])
    assert d.loudness == 0.9 and "overdue" in d.claim and "Wren" in d.claim and d.serves == ["music"]
    assert D.hear_schedule([{"what": "x", "state": "open"}], []).loudness == 0


def test_expression_and_reflection_grow_with_time_away():
    recent = {"painting": (NOW_N - timedelta(hours=2)).isoformat(),
              "daily_journal": (NOW_N - timedelta(hours=2)).isoformat()}
    old = {"painting": (NOW_N - timedelta(days=4)).isoformat(),
           "daily_journal": (NOW_N - timedelta(days=4)).isoformat()}
    assert D.hear_expression(old, NOW_N).loudness > D.hear_expression(recent, NOW_N).loudness
    assert D.hear_reflection(old, 0, NOW_N).loudness > D.hear_reflection(recent, 0, NOW_N).loudness
    assert D.hear_reflection(recent, 4, NOW_N).loudness > D.hear_reflection(recent, 0, NOW_N).loudness
    assert "4 growth edge" in D.hear_reflection(recent, 4, NOW_N).claim


def test_her_gain_scales_how_loud_never_what_it_claims_and_is_logged(tmp_path):
    old = {"painting": (NOW_N - timedelta(days=1)).isoformat()}
    before = next(d for d in _hear(tmp_path, last_done=old) if d.name == "expression")
    assert D.set_gain({"drive": "expression", "gain": 0.5, "why": "too much play lately"}, tmp_path)["success"]
    after = next(d for d in _hear(tmp_path, last_done=old) if d.name == "expression")
    assert after.claim == before.claim and after.heard == pytest.approx(before.heard * 0.5, abs=0.002)
    log = [json.loads(x) for x in (tmp_path / "drives" / "gains.jsonl").read_text().splitlines()]
    assert log == [{"at": log[0]["at"], "drive": "expression", "from": 1.0, "to": 0.5,
                    "why": "too much play lately"}]
    assert "my gain 0.5" in D.text(_hear(tmp_path, last_done=old))


def test_bad_gains_are_refused_and_nothing_changes(tmp_path):
    assert "one of" in D.set_gain({"drive": "money", "gain": 1}, tmp_path)["error"]
    assert "0.0 to 2.0" in D.set_gain({"drive": "goals", "gain": 3}, tmp_path)["error"]
    assert "number" in D.set_gain({"drive": "goals", "gain": "loud"}, tmp_path)["error"]
    assert D.read_gains(tmp_path) == {d: 1.0 for d in D.DRIVES}


def test_a_source_that_fails_leaves_its_drive_quiet_and_says_so(tmp_path, monkeypatch):
    def boom(_):
        raise RuntimeError("db gone")
    monkeypatch.setattr(D, "_read_goals", boom)
    monkeypatch.setattr(D, "_read_needs", boom)
    heard = D.hear("synthetic", data_dir=tmp_path, now=NOW_N, commitments=[], last_done={}, growth_edges=0)
    assert heard[0].claim == "couldn't read my goals" and heard[1].claim == "couldn't read my needs"
    assert heard[0].heard == heard[1].heard == 0


# --- her planning turn -----------------------------------------------------------------

def _tool(tmp_path, drives, *ids):
    menu = [T.WORK_TEMPLATES[i].instantiate() for i in ids]
    return DayPlanTool(menu, [DayPhase.MORNING, DayPhase.AFTERNOON, DayPhase.NIGHT], _WS(),
                       plans=PLANS, now=NOW, data_dir=tmp_path, drives=drives)


def test_set_day_plan_offers_drive_only_with_the_lever():
    item = lambda d: d["input_schema"]["properties"]["plan"]["additionalProperties"]["items"]["properties"]
    assert set_day_plan_def() is SET_DAY_PLAN_DEF and "drive" not in item(SET_DAY_PLAN_DEF)
    assert item(set_day_plan_def(drives=True))["drive"]["enum"] == list(D.DRIVES)
    assert "free" not in item(set_day_plan_def(drives=True))
    assert {"free", "drive"} <= set(item(set_day_plan_def(True, True)))


def test_she_names_the_drive_and_the_decision_is_kept_with_what_each_said(tmp_path):
    old = {"painting": (NOW_N - timedelta(days=3)).isoformat()}
    heard = _hear(tmp_path, last_done=old, needs=[Need("creative_expression", current=0.2)])
    tool = _tool(tmp_path, heard, "writing_session", "growth_edge_work", "painting")
    out = tool({"plan": {"morning": [{"template_id": "writing_session", "drive": "needs",
                                      "motivation": "I've been starved of making"}],
                         "afternoon": [{"template_id": "growth_edge_work", "drive": "reflection"},
                                       {"template_id": "painting"}]}})
    assert out.startswith("Plan set: 3")
    rows = [json.loads(x) for x in (tmp_path / "drives" / "decisions.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["where"] == "day_plan"
    assert [h["name"] for h in rows[0]["heard"]] == list(D.DRIVES)
    chosen = {c["template_id"]: c for c in rows[0]["chosen"]}
    assert chosen["writing_session"] == {"template_id": "writing_session", "drive": "needs",
                                         "named_by": "her", "why": "I've been starved of making"}
    # Not named: the loudest drive it serves (painting answers expression and needs; needs is louder).
    assert chosen["painting"]["named_by"] == "menu" and chosen["painting"]["drive"] in ("needs", "expression")
    units = tool.work_units(T.WORK_TEMPLATES)
    assert [u.drive for u in units[DayPhase.MORNING]] == ["needs"]
    assert units[DayPhase.MORNING][0].to_dict()["drive"] == "needs"


def test_an_unknown_drive_sets_nothing(tmp_path):
    tool = _tool(tmp_path, _hear(tmp_path), "writing_session")
    out = tool({"plan": {"morning": [{"template_id": "writing_session", "drive": "money"}]}})
    assert "drive is one of" in out["error"] and tool.chosen is None
    assert not (tmp_path / "drives" / "decisions.jsonl").exists()


def test_without_the_lever_the_plan_carries_no_drive_and_logs_nothing(tmp_path):
    tool = _tool(tmp_path, None, "writing_session")
    tool({"plan": {"morning": [{"template_id": "writing_session", "drive": "needs"}]}})
    assert "drive" not in tool.chosen["morning"][0]
    assert tool.work_units(T.WORK_TEMPLATES)[DayPhase.MORNING][0].drive is None
    assert not (tmp_path / "drives").exists()


def test_work_unit_keeps_its_drive_through_the_queue():
    u = T.WORK_TEMPLATES["painting"].instantiate()
    u.drive = "expression"
    assert WorkUnit.from_dict(u.to_dict()).drive == "expression"


# --- the decision engine ---------------------------------------------------------------

def test_engine_scoring_hears_the_drives_only_when_they_speak(tmp_path):
    engine = SchedulingDecisionEngine("d")
    menu = [T.WORK_TEMPLATES[i].instantiate() for i in ("writing_session", "reflection_block")]
    plain = DecisionContext(current_time=NOW_N)
    assert all("drives" not in s.factors for s in engine._score_candidates(menu, plain))
    loud_needs = _hear(tmp_path, needs=[Need("creative_expression", current=0.05)])
    ctx = DecisionContext(current_time=NOW_N, drives=loud_needs)
    scored = {s.work_unit.template_id: s for s in engine._score_candidates(menu, ctx)}
    assert scored["writing_session"].factors["drives"] > scored["reflection_block"].factors["drives"]


def test_engine_choice_names_its_drive_and_is_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "_dir", lambda _=None: tmp_path / "drives")
    engine = SchedulingDecisionEngine("d")
    engine._heard = _hear(tmp_path)
    from scheduling.work_unit import ScoredCandidate
    cands = [ScoredCandidate(work_unit=T.WORK_TEMPLATES[i].instantiate(), score=0.5, factors={})
             for i in ("painting", "daily_journal")]
    unit = engine._parse_decision(json.dumps({"chosen_option": "daily_journal", "drive": "reflection",
                                              "motivation": "I need to write it down"}), cands)
    assert unit.drive == "reflection"
    row = json.loads((tmp_path / "drives" / "decisions.jsonl").read_text().splitlines()[-1])
    assert row["where"] == "decide_next_work" and row["winner"] == "reflection"
    assert row["chosen"][0]["why"] == "I need to write it down"
