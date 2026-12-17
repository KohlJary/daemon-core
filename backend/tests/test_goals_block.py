"""Her goals in front of her (goals_block.py, Plans ba90dd29): her plans and the goals she
proposed, with next step and measure in her words; budgeted; behind lever goals_block."""
from types import SimpleNamespace

import pytest

import goals_block as gb

PLANS = [{"plan": "ears", "title": "Ears and studio", "goal": "Listen to records and make my own.",
          "phase": {"number": 2, "of": 4, "title": "The studio", "status": "proposed",
                    "goal": "I finish one song in Reaper, note by note."},
          "open": [{"kind": "build", "title": "Learn the piano roll"}], "loose": []}]


def _goal(**kw):
    base = dict(id="g1", title="Why the swifts leave early", status="active",
                completion_criteria=["I can explain it in a paragraph", "I've read three sources"],
                progress=[{"kind": "next_step", "step": "Read the first paper"},
                          {"kind": "next_step_done", "step": "Read the first paper"},
                          {"kind": "next_step", "step": "Read the second paper"}])
    return SimpleNamespace(**{**base, **kw})


@pytest.fixture
def lever_on(monkeypatch):
    import features
    monkeypatch.setattr(features, "is_enabled", lambda name: name == gb.LEVER)


def test_off_without_the_lever(monkeypatch):
    import features
    monkeypatch.setattr(features, "is_enabled", lambda name: False)
    assert gb.build("d", plans=lambda: PLANS, goals=lambda d: [_goal()]) == ""


def test_her_plan_with_phase_measure_and_next_step(lever_on):
    text = gb.build("d", plans=lambda: PLANS, goals=lambda d: [_goal()])
    assert text.startswith(gb.HEAD)
    assert "**Ears and studio**: Listen to records and make my own." in text
    assert "Now: phase 2 of 4, The studio" in text
    assert "Done when: I finish one song in Reaper, note by note." in text
    assert "Next: Learn the piano roll" in text
    assert "**Why the swifts leave early** (active)" in text
    assert "Next: Read the second paper" in text and "first paper" not in text
    assert "Done when: I can explain it in a paragraph; I've read three sources" in text


def test_nothing_to_show_is_empty(lever_on):
    assert gb.build("d", plans=lambda: [], goals=lambda d: []) == ""


def test_it_stays_inside_its_budget_with_whole_goals(lever_on):
    many = [{**PLANS[0], "plan": f"p{i}", "title": f"Plan {i}"} for i in range(5)]
    text = gb.render(many, [], max_chars=400)
    assert len(text) <= 400 + 60
    assert "and " in text.splitlines()[-1] and "more" in text.splitlines()[-1]
    assert text.count("Done when:") == text.count("**Plan ")   # no plan cut in half


def test_a_failed_read_never_holds_up_the_turn(lever_on):
    def boom(*_a):
        raise RuntimeError("Babelr down")
    assert gb.build("d", plans=boom, goals=lambda d: [_goal(progress=[])]).count("swifts") == 1
    assert gb.build("d", plans=boom, goals=boom) == ""


def test_assemble_carries_it_except_where_her_plans_already_are(lever_on, monkeypatch):
    from agent_loop import assemble as A
    monkeypatch.setattr("goals_block._read_plans", lambda: PLANS)
    monkeypatch.setattr("goals_block._read_goals", lambda d: [])
    assert "Done when: I finish one song" in A._goals("d", None)
    assert A._goals("d", "## WHAT I'M WORKING TOWARD\n\n...") is None


def test_her_plans_carry_each_phase_measure():
    import inspect
    from babelr_organ import organ
    src = inspect.getsource(organ.BabelrOrgan.her_plans)
    assert '"goal": current.get("goal")' in src
