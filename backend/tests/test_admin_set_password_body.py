"""#44: /admin/auth/set-password takes the password in the body, never the query string."""
import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.admin import auth


class FakeUsers:
    def __init__(self):
        self.calls = []

    def set_admin_password(self, user_id, password):
        self.calls.append((user_id, password))
        return user_id == "u1"


@pytest.fixture
def setup(monkeypatch):
    users = FakeUsers()
    monkeypatch.setattr(auth, "_users", users)
    app = FastAPI()
    app.include_router(auth.router, prefix="/admin")
    app.dependency_overrides[auth.require_admin] = lambda: {"user_id": "admin"}
    return TestClient(app), users


def test_query_string_password_is_refused(setup):
    client, users = setup
    r = client.post("/admin/auth/set-password?user_id=u1&password=hunter2")
    assert r.status_code == 422
    assert users.calls == []


def test_body_password_works(setup):
    client, users = setup
    r = client.post("/admin/auth/set-password", json={"user_id": "u1", "password": "hunter2"})
    assert r.status_code == 200 and r.json() == {"success": True}
    assert users.calls == [("u1", "hunter2")]


def test_unknown_user_is_404(setup):
    client, _ = setup
    r = client.post("/admin/auth/set-password", json={"user_id": "nobody", "password": "x"})
    assert r.status_code == 404
