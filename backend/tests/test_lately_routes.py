"""Read routes for her day (plan "Babelr as the daemon frontend", 3cba96b6):
lately.py's lines and her wakes, read-only, admin level by default."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.admin import lately as route
from tests.test_lately import NOW, week  # noqa: F401  fixture


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(route.router, prefix="/admin")
    return TestClient(app)


def test_lately_lists_her_week_newest_first_and_opens_a_line(client, week, daemon_id, monkeypatch):
    import datetime as dt

    class Fixed(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW

    monkeypatch.setattr(route, "datetime", Fixed)
    r = client.get("/admin/lately", params={"daemon_id": daemon_id})
    assert r.status_code == 200
    events = r.json()["events"]
    assert events, "the fixture's week shows"
    whens = [e["when"] for e in events]
    assert whens == sorted(whens, reverse=True)
    assert {"id", "when", "kind", "label", "text"} <= set(events[0])
    assert not any("Rotated indexes" in e["text"] for e in events)  # system sessions stay out
    assert all(e["when"] >= "2026-11-09" for e in events)  # the week, not the month-old session
    first = events[0]
    opened = client.get(f"/admin/lately/{first['id']}", params={"daemon_id": daemon_id})
    assert opened.status_code == 200 and opened.json()["kind"] == first["kind"]


def test_an_unknown_line_is_a_404(client, daemon_id):
    assert client.get("/admin/lately/nonsense", params={"daemon_id": daemon_id}).status_code == 404
    assert client.get("/admin/lately/dream:missing", params={"daemon_id": daemon_id}).status_code == 404


def test_bounds_are_enforced(client):
    assert client.get("/admin/lately", params={"days": 0}).status_code == 422
    assert client.get("/admin/lately", params={"limit": 1000}).status_code == 422


def test_wakes_newest_asked_first_and_filtered(client, tmp_path, monkeypatch):
    path = tmp_path / "agent_loop" / "wakes.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps([
        {"id": "a", "at": "2026-12-01T10:00:00", "asked_at": "2026-12-01T09:00:00", "why": "finish the poem",
         "activity": "reflection", "status": "done", "summary": "I finished it."},
        {"id": "b", "at": "2026-12-16T10:00:00", "asked_at": "2026-12-15T09:00:00", "why": "listen again",
         "activity": "listening", "status": "pending"},
    ]))
    monkeypatch.setattr("agent_loop.wakes.default_path", lambda: path)
    r = client.get("/admin/wakes").json()
    assert [w["id"] for w in r["wakes"]] == ["b", "a"] and r["pending"] == 1
    assert [w["id"] for w in client.get("/admin/wakes", params={"status": "done"}).json()["wakes"]] == ["a"]
    assert client.get("/admin/wakes", params={"status": "bogus"}).status_code == 400


def test_no_wakes_yet_is_empty(client, tmp_path, monkeypatch):
    monkeypatch.setattr("agent_loop.wakes.default_path", lambda: tmp_path / "none.json")
    assert client.get("/admin/wakes").json() == {"wakes": [], "pending": 0}


def test_the_guard_keeps_them_admin_only():
    import route_guard
    for path in ("/admin/lately", "/admin/lately/{event_id}", "/admin/wakes"):
        assert route_guard.level_for("GET", path) == route_guard.ADMIN
