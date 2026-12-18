"""The nightly job lets tonight's dream change the self-model, behind the dream_integration lever.

Before this, dream.integrate_insights was a follow_up_actions entry no code read; only the
Dreams page button ran it. Off by default, so Cass and members keep what they have.
"""
import asyncio

import pytest

from scheduler.actions import journal_handlers
from scheduler.actions import ActionResult


def _run(monkeypatch, levers, on):
    calls = []

    async def fake_integrate(context):
        calls.append(context)
        return ActionResult(success=True, message="integrated d1", cost_usd=0.05,
                            data={"dream_id": "d1", "integrated": True})

    async def fake_dream(**kwargs):
        return "d1"

    monkeypatch.setattr(journal_handlers, "integrate_dream_action", fake_integrate)
    from scheduler.handlers import daily_journal_handler
    with levers(dream_integration=on, reach_out=False):
        result = asyncio.run(daily_journal_handler(
            generate_nightly_dream_func=fake_dream, self_manager=object(), data_dir="/nonexistent"))
    return result, calls


@pytest.mark.unit
def test_off_by_default_nothing_integrates(monkeypatch, levers, test_db):
    import features
    assert features.LEVERS["dream_integration"].default is False
    result, calls = _run(monkeypatch, levers, on=False)
    assert result.success and result.data["dream_generated"]
    assert calls == []
    assert "dream_integrated" not in result.data


@pytest.mark.unit
def test_on_integrates_tonights_dream(monkeypatch, levers, test_db):
    result, calls = _run(monkeypatch, levers, on=True)
    assert len(calls) == 1
    assert calls[0]["managers"]["self_manager"] is not None
    assert result.data["dream_integrated"] is True
