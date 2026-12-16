"""
Smoke: the visitor door (visitor_door.py) through the real app. A door token gets a
turn from the daemon's public self (the real prompt build, the fake model), stores
nothing in memory, and reaches no other route. Closed when the lever is off.
"""
from datetime import timedelta


def _door_auth():
    from auth import DOOR_USER_ID, ROLE_DOOR, create_access_token
    t = create_access_token(DOOR_USER_ID, roles=[ROLE_DOOR], expires_delta=timedelta(minutes=5))
    return {"Authorization": f"Bearer {t}"}


def test_closed_by_default(booted_app, fake_llm):
    r = booted_app.post("/visitor/turn", json={"message": "hi"}, headers=_door_auth())
    assert r.status_code == 200 and r.json()["ok"] is False
    assert fake_llm.calls == []


def test_a_visitor_turn_through_the_app(booted_app, fake_llm, levers):
    import main_sdk
    with levers(visitor_door=True):
        auth = _door_auth()
        assert booted_app.get("/visitor/status", headers=auth).json()["open"] is True
        before = main_sdk.memory.count()
        fake_llm.queue_text("Hello, visitor.")
        r = booted_app.post("/visitor/turn", json={"message": "who are you?"}, headers=auth)
        assert r.status_code == 200, r.text
        assert r.json()["reply"] == "Hello, visitor."
        call = fake_llm.calls[-1]
        assert "front door" in call.system_text and not call.tool_names
        assert main_sdk.memory.count() == before
        assert booted_app.post("/chat", json={"message": "hi"}, headers=auth).status_code == 403
        assert booted_app.get("/conversations", headers=auth).status_code == 403


def test_no_token_no_door(booted_app):
    assert booted_app.post("/visitor/turn", json={"message": "hi"}).status_code == 401
