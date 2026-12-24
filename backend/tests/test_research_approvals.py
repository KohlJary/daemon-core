"""Research session requests in the unified approval queue (outside audit, 2026-12-24): the
provider looked for methods ResearchScheduler doesn't have, so it never registered."""
import asyncio

import pytest


@pytest.mark.unit
def test_session_requests_reach_the_queue_and_approve_through_it(test_db, tmp_path):
    from research_scheduler import ResearchScheduler
    from scheduler import BudgetConfig, BudgetManager, Synkratos, register_approval_providers
    from scheduler.core import ApprovalType

    rs = ResearchScheduler(data_dir=tmp_path)
    req = rs.request_session("read about tides", duration_minutes=20)
    sid = req.get("schedule_id") or req["schedule"]["schedule_id"]

    synk = Synkratos(BudgetManager(BudgetConfig()))
    register_approval_providers(synk, {"research_scheduler": rs})

    items = synk.get_pending_approvals(ApprovalType.RESEARCH)
    assert [i.source_id for i in items] == [sid]
    assert items[0].title == "read about tides"
    # A type with no provider is empty, not every provider's items.
    assert synk.get_pending_approvals(ApprovalType.ACTION) == []

    out = asyncio.run(synk.approve_item(ApprovalType.RESEARCH, sid, "kohl"))
    assert out["success"] and rs.get_schedule(sid)["status"] == "approved"
    assert synk.get_pending_approvals(ApprovalType.RESEARCH) == []
