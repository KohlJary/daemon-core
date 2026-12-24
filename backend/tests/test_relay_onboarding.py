"""The mobile onboarding demo through the relay (12-24, outside audit): the relay path
answered "Unknown message type: onboarding_demo", so onboarding only worked over a direct
WebSocket. It now gets the same reply, for the relay's authenticated user only."""
import asyncio

import pytest


@pytest.mark.unit
def test_relay_routes_onboarding_demo_with_the_relays_user(monkeypatch):
    pytest.importorskip("slowapi")  # imports main_sdk, which needs the full runtime deps (CI "full" job)
    import main_sdk
    import websocket_handlers
    seen = {}

    async def reply(user_id, profile, message):
        seen.update(user_id=user_id, profile=profile, message=message)
        return {"type": "response", "text": "hi"}

    monkeypatch.setattr(websocket_handlers, "onboarding_demo_reply", reply)
    out = asyncio.run(main_sdk.process_relay_chat_message(
        "client-1", "relay-user", {"type": "onboarding_demo", "user_id": "someone-else",
                                   "profile": {"relationship": "friend"}, "message": None}))
    assert out == {"type": "response", "text": "hi"}
    assert seen["user_id"] == "relay-user"          # never the payload's user_id
    assert seen["profile"] == {"relationship": "friend"}


@pytest.mark.unit
def test_relay_refuses_onboarding_without_a_user(monkeypatch):
    pytest.importorskip("slowapi")  # imports main_sdk, which needs the full runtime deps (CI "full" job)
    import main_sdk
    out = asyncio.run(main_sdk.process_relay_chat_message("client-1", "", {"type": "onboarding_demo"}))
    assert out["type"] == "error"
