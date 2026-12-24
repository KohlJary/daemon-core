"""Games run on their own daily allowance, not the curiosity share (2026-12-24)."""
from datetime import datetime

from agent_loop import wakes as WK
from scheduler.budget import BudgetConfig, BudgetManager, TaskCategory
from scheduling import templates as T
from scheduling.decision_engine import DecisionContext, SchedulingDecisionEngine


def _spent_curiosity():
    b = BudgetManager(BudgetConfig(daily_budget_usd=2.0))
    b.record_spend(TaskCategory.CURIOSITY, 0.01)
    return b


def test_one_cent_of_curiosity_no_longer_takes_the_game_off_her_menu(monkeypatch, tmp_path):
    monkeypatch.setattr(WK, "default_path", lambda: tmp_path / "wakes.json")
    budget = _spent_curiosity()
    monkeypatch.setattr(WK, "_the_budget", lambda b=None: budget)
    monkeypatch.setattr(T.WORK_TEMPLATES["dwarf_fortress"], "available", lambda: True)
    engine = SchedulingDecisionEngine("d")
    ctx = DecisionContext(current_time=datetime(2026, 12, 24, 9))
    ctx.budget_by_category = {"reflection": 1.0, "research": 1.0, "growth": 1.0, "curiosity": 0.29}
    ids = {c.template_id for c in engine._get_viable_candidates(ctx)}
    assert "dwarf_fortress" in ids
    assert not any("Dwarf Fortress" in u for u in engine._unavailable)
    # Another curiosity session with the same estimate is still held to the share.
    held = [u for u in engine._unavailable if "curiosity has $0.29" in u]
    assert held


def test_once_used_it_is_named_unavailable_with_the_reason(monkeypatch, tmp_path):
    monkeypatch.setattr(WK, "default_path", lambda: tmp_path / "wakes.json")
    budget = _spent_curiosity()
    monkeypatch.setattr(WK, "_the_budget", lambda b=None: budget)
    monkeypatch.setattr(T.WORK_TEMPLATES["dwarf_fortress"], "available", lambda: True)
    assert WK.use_allowance("dwarf_fortress") is None
    engine = SchedulingDecisionEngine("d")
    ctx = DecisionContext(current_time=datetime.now())
    ctx.budget_by_category = {"curiosity": 1.0}
    ids = {c.template_id for c in engine._get_viable_candidates(ctx)}
    assert "dwarf_fortress" not in ids
    assert any(u.startswith("Dwarf Fortress (today's dwarf_fortress allowance") for u in engine._unavailable)


def test_the_days_hard_cap_still_holds(monkeypatch, tmp_path):
    monkeypatch.setattr(WK, "default_path", lambda: tmp_path / "wakes.json")
    budget = BudgetManager(BudgetConfig(daily_budget_usd=0.5))
    budget.record_spend(TaskCategory.RESEARCH, 0.45)
    refused = WK.use_allowance("dwarf_fortress", budget=budget)
    assert refused and "whole budget" in refused


def test_a_share_set_in_dollars(monkeypatch):
    """Kohl, 2026-12-24: curiosity and reflection to $5 a day. The day's total still caps it."""
    from scheduler.budget import share_usd_from_env
    env = {"BUDGET_SHARE_USD_CURIOSITY": "5", "BUDGET_SHARE_USD_REFLECTION": "5.0",
           "BUDGET_SHARE_USD_GROWTH": "lots"}
    shares = share_usd_from_env(env)
    assert shares == {TaskCategory.CURIOSITY: 5.0, TaskCategory.REFLECTION: 5.0}
    b = BudgetManager(BudgetConfig(daily_budget_usd=2.0, share_usd=shares))
    assert b.get_category_budget(TaskCategory.CURIOSITY) == 5.0
    assert b.get_category_budget(TaskCategory.RESEARCH) == 0.6     # still 30% of $2
    b.record_spend(TaskCategory.CURIOSITY, 0.25)
    assert b.can_spend(TaskCategory.CURIOSITY, 0.40)               # art_study's $0.40 fits now
    assert not b.can_spend(TaskCategory.CURIOSITY, 1.80)           # the day's $2 total holds
    assert WK.starved_templates(b) == [t for t in WK.starved_templates(b) if "curiosity" not in t
                                       and "reflection" not in t]


def test_unset_shares_stay_fractions(monkeypatch):
    for c in ("CURIOSITY", "REFLECTION"):
        monkeypatch.delenv(f"BUDGET_SHARE_USD_{c}", raising=False)
    b = BudgetManager(BudgetConfig(daily_budget_usd=2.0))
    assert round(b.get_category_budget(TaskCategory.CURIOSITY), 2) == 0.30
