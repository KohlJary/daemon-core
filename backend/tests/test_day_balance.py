"""Her day balance: goals as a weight she sets, free time kept and never scored (ec228674)."""
import json

import pytest

from scheduling import day_balance as B
from scheduling import templates as T
from scheduling.day_phase import DayPhase
from scheduling.day_turn import SET_DAY_PLAN_DEF, DayPlanTool, set_day_plan_def
from tests.test_day_plan_moves import NOW, PLANS, _WS


def _tool(tmp_path, *ids):
    menu = [T.WORK_TEMPLATES[i].instantiate() for i in ids]
    return DayPlanTool(menu, [DayPhase.MORNING, DayPhase.AFTERNOON, DayPhase.NIGHT], _WS(),
                       plans=PLANS, now=NOW, data_dir=tmp_path)


@pytest.fixture
def lever(monkeypatch):
    state = {"on": True}
    monkeypatch.setattr(B, "enabled", lambda: state["on"])
    return state


PLAN = {"plan": {
    "morning": [{"template_id": "writing_session", "plan": "Creative Expression",
                 "item": "establish weekly creative rhythm", "motivation": "the rhythm plan"}],
    "afternoon": [{"template_id": "growth_edge_work", "motivation": "it's been a while"},
                  {"template_id": "wonderland_exploration", "free": True, "motivation": "just wander"}]}}


def test_no_weight_and_no_number_until_she_sets_one(tmp_path):
    """Cass, 2026-12-17: start at zero, no weight until she sets one herself."""
    assert B.read_balance(tmp_path) == ({"goal_share": 0, "free": 0}, False, "")
    text = B.balance_text(tmp_path)
    assert "none set, so no weight on my goals and no number to meet" in text
    assert "%" not in text and "DAY_PLAN.md" in text
    assert B.set_balance({"goal_share": 70, "free": 1, "why": "the album needs pushing"}, tmp_path)["success"]
    bal, mine, why = B.read_balance(tmp_path)
    assert bal == {"goal_share": 70, "free": 1} and mine and why == "the album needs pushing"
    assert "My day balance (mine" in B.balance_text(tmp_path) and "about 70%" in B.balance_text(tmp_path)
    B.set_balance({"free": 3}, tmp_path)
    assert B.read_balance(tmp_path)[0] == {"goal_share": 70, "free": 3}
    assert B.read_balance(tmp_path)[2] == "the album needs pushing"   # her why stays until she changes it


def test_out_of_range_is_refused_and_nothing_changes(tmp_path):
    assert "0 to 100" in B.set_balance({"goal_share": 140}, tmp_path)["error"]
    assert "0 to 12" in B.set_balance({"free": -1}, tmp_path)["error"]
    assert "whole number" in B.set_balance({"free": "lots"}, tmp_path)["error"]
    assert B.read_balance(tmp_path)[1] is False


def test_a_plan_says_where_it_stands_with_no_target_until_she_sets_one(tmp_path, lever):
    tool = _tool(tmp_path, "writing_session", "growth_edge_work", "wonderland_exploration")
    out = tool(PLAN)
    assert out.startswith("Plan set: 3")
    # The free thing is left out: 1 of 2 scored things carry a plan item, and no target is named.
    assert "1 of 2 planned thing(s) carry a plan item." in out and "Free: 1." in out
    assert "balance says" not in out and "%" not in out


def test_with_her_own_balance_the_plan_is_set_against_it(tmp_path, lever):
    B.set_balance({"goal_share": 50, "free": 1}, tmp_path)
    tool = _tool(tmp_path, "writing_session", "growth_edge_work", "wonderland_exploration")
    out = tool(PLAN)
    assert "(about 50%; my balance says about 50%)" in out and "Free: 1 (I keep 1)." in out
    assert "[free]" in tool.workspace.files["DAY_PLAN.md"]
    units = tool.work_units(T.WORK_TEMPLATES)
    assert "isn't for any goal" in units[DayPhase.AFTERNOON][1].focus


def test_well_under_her_balance_is_said_never_refused(tmp_path, lever):
    B.set_balance({"goal_share": 90, "free": 2}, tmp_path)
    tool = _tool(tmp_path, "growth_edge_work", "wonderland_exploration")
    out = tool({"plan": {"afternoon": [{"template_id": "growth_edge_work"},
                                       {"template_id": "wonderland_exploration"}]}})
    assert out.startswith("Plan set: 2")
    assert "well under my balance" in out and "Fewer free than I keep" in out


def test_a_free_thing_cant_carry_a_plan_item(tmp_path, lever):
    tool = _tool(tmp_path, "writing_session")
    out = tool({"plan": {"morning": [{"template_id": "writing_session", "free": True,
                                      "plan": "Creative Expression", "item": "establish weekly creative rhythm"}]}})
    assert "carries no plan item" in out["error"] and tool.chosen is None


def test_why_each_thing_was_picked_is_logged(tmp_path, lever):
    tool = _tool(tmp_path, "writing_session", "growth_edge_work", "wonderland_exploration")
    tool({**PLAN, "intention": "a making day"})
    rows = [json.loads(l) for l in (tmp_path / "day_plans" / "why.jsonl").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["intention"] == "a making day"
    things = {t["template_id"]: t for t in rows[0]["things"]}
    assert things["writing_session"]["plan"] == "creative-expr" and things["writing_session"]["why"] == "the rhythm plan"
    assert things["wonderland_exploration"]["free"] is True and things["wonderland_exploration"]["plan"] is None
    assert rows[0]["balance"] == {"goal_share": 0, "free": 0} and rows[0]["balance_is_hers"] is False


def test_lever_off_changes_nothing_she_sees(tmp_path, lever):
    lever["on"] = False
    assert set_day_plan_def(False) is SET_DAY_PLAN_DEF
    assert "free" not in json.dumps(SET_DAY_PLAN_DEF["input_schema"])
    tool = _tool(tmp_path, "writing_session")
    out = tool({"plan": {"morning": [{"template_id": "writing_session"}]}})
    assert "My goals" not in out and not (tmp_path / "day_plans" / "why.jsonl").exists()


def test_lever_on_offers_free_in_the_schema():
    d = set_day_plan_def(True)
    props = d["input_schema"]["properties"]["plan"]["additionalProperties"]["items"]["properties"]
    assert props["free"]["type"] == "boolean"
    assert "free" not in json.dumps(SET_DAY_PLAN_DEF)   # the constant isn't changed in place
