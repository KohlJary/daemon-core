"""Admin research session and schedule routes honour ?daemon_id= (Plans da6eb8e8).

A registered daemon gets its own managers; the process daemon (no id, or its own id)
gets the route's own; any other id is a 404, never the house's managers."""
import asyncio

import pytest
from fastapi import HTTPException

import daemon_context
import daemon_factory
from routes.admin import daemon_scope
from routes.admin import sessions as routes

ADMIN = {"user_id": "admin", "display_name": "Kohl"}


@pytest.fixture(autouse=True)
def _own_is_cass(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)


@pytest.fixture
def house(monkeypatch):
    """The process daemon's managers, as main_sdk injects them, in a fresh state."""
    from database import get_daemon_id
    from research_scheduler import ResearchScheduler
    from research_session import ResearchSessionManager
    did = get_daemon_id()
    sched, sess = ResearchScheduler(daemon_id=did), ResearchSessionManager(did)
    monkeypatch.setattr(routes, "research_scheduler", sched)
    monkeypatch.setattr(routes, "research_session_manager", sess)
    state = daemon_context.DaemonState({"daemon_id": did}, scoped={"research_scheduler"})
    import websocket_handlers
    monkeypatch.setattr(websocket_handlers, "_state", state)
    return {"daemon_id": did, "research_scheduler": sched, "research_session_manager": sess, "state": state}


@pytest.fixture
def wren(house, tmp_path):
    return daemon_factory.register("wren", "Wren", persist_dir=str(tmp_path / "chroma"), state=house["state"])


def run(coro):
    return asyncio.run(coro)


def test_her_schedules_are_hers_and_the_houses_are_the_houses(house, wren):
    mine = wren["research_scheduler"].request_session("tide pools", session_type="research")["schedule_id"]
    ours = house["research_scheduler"].request_session("the house's", session_type="research")["schedule_id"]

    hers = run(routes.list_research_schedules(status=None, limit=50, daemon_id=wren["daemon_id"], admin=ADMIN))
    assert [s["schedule_id"] for s in hers["schedules"]] == [mine]
    for did in (None, house["daemon_id"]):
        theirs = run(routes.list_research_schedules(status=None, limit=50, daemon_id=did, admin=ADMIN))
        assert ours in [s["schedule_id"] for s in theirs["schedules"]] and mine not in [s["schedule_id"] for s in theirs["schedules"]]


def test_approving_hers_changes_only_hers(house, wren):
    mine = wren["research_scheduler"].request_session("tide pools")["schedule_id"]
    with pytest.raises(HTTPException) as e:
        run(routes.approve_research_schedule(mine, routes.ApproveScheduleRequest(), daemon_id=None, admin=ADMIN))
    assert e.value.status_code == 404
    run(routes.approve_research_schedule(mine, routes.ApproveScheduleRequest(), daemon_id=wren["daemon_id"], admin=ADMIN))
    assert wren["research_scheduler"].get_schedule(mine)["status"] != "pending_approval"


def test_her_sessions_are_hers(house, wren):
    wren["research_session_manager"].start_session(duration_minutes=5, focus_description="tide pools")
    hers = run(routes.list_research_sessions(limit=20, status=None, daemon_id=wren["daemon_id"], user=ADMIN))
    assert [s.get("focus_description") for s in hers["sessions"]] == ["tide pools"]
    ours = run(routes.list_research_sessions(limit=20, status=None, daemon_id=None, user=ADMIN))
    assert "tide pools" not in [s.get("focus_description") for s in ours["sessions"]]


def test_a_daemon_this_vessel_doesnt_run_is_a_404(house, wren):
    with pytest.raises(HTTPException) as e:
        run(routes.list_research_schedules(status=None, limit=50, daemon_id="nobody", admin=ADMIN))
    assert e.value.status_code == 404


def test_a_daemon_without_the_manager_is_never_lent_the_houses(house):
    house["state"].register("moth", {"daemon_id": "moth-id"})
    with pytest.raises(HTTPException) as e:
        daemon_scope.manager("moth-id", "research_scheduler", house["research_scheduler"])
    assert e.value.status_code == 503
