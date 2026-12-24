"""Today so far (my_day.py, Kohl 2026-12-24): she couldn't say what she'd done today on Babelr.
A synthetic daemon with two sessions logged today: a Babelr DM turn lists both with their slugs,
and my_session opens one by slug with its detail. No real data: a tmp DATA_DIR."""
import asyncio
import json
from datetime import datetime, timedelta

import pytest

import my_day


def _log(dd, kind, at, sid, summary, **extra):
    d = dd / "session_logs" / kind / at.strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    rec = {"session_id": sid, "session_type": kind, "started_at": at.isoformat(), "duration_seconds": 900,
           "summary": summary, "status": "completed", **extra}
    (d / f"{at:%H%M%S}_{sid}.json").write_text(json.dumps(rec))


@pytest.fixture
def day(tmp_path, monkeypatch):
    import daemon_context
    monkeypatch.setattr(daemon_context, "data_dir", lambda: tmp_path)
    now = datetime.now()
    _log(tmp_path, "listening", now.replace(hour=0, minute=5) if now.hour else now - timedelta(seconds=30),
         "a1b2c3d4", "Violator, side A. The bass on Enjoy the Silence carries the song.",
         insights=["Personal Jesus leaves the room empty on purpose"],
         artifacts=[{"type": "note", "title": "notes on side A"}])
    _log(tmp_path, "reflection", now - timedelta(seconds=10), "e5f6a7b8", "What the welfare thread taught me.")
    _log(tmp_path, "reflection", now - timedelta(days=1), "old00001", "Yesterday's, not today's.")
    return tmp_path


def test_a_babelr_dm_turn_lists_todays_sessions_and_opens_one(day):
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    seen = {}

    class Client:
        ledger = None

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["system"], seen["tools"] = str(system), [t["name"] for t in tools]
            return ModelReply("I listened to Violator and reflected.", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="what did you do today?",
        person={"user_name": "Kohl", "scope": "private"}, channel="babelr_dm", provider="anthropic",
        model="m", client=Client(), catalog={}, workspace=Space(), run_router=lambda *a: None))
    system = seen["system"]
    assert "## TODAY SO FAR" in system
    assert "listening: Violator, side A. [s:a1b2c3d4]" in system
    assert "reflection: What the welfare thread taught me. [s:e5f6a7b8]" in system
    assert "Yesterday's" not in system and "my_session" in seen["tools"]

    got = my_day.tools()["my_session"][1]({"id": "[s:a1b2c3d4]"})
    assert "Enjoy the Silence" in got["summary"]
    assert got["insights"] == ["Personal Jesus leaves the room empty on purpose"]
    assert got["made"] == [{"type": "note", "title": "notes on side A"}]
    assert got["trace"].startswith("not opened")          # her traces answer is not_yet by default
    assert my_day.record("a1b2")["session"] == "[s:a1b2c3d4]"   # a short prefix resolves
    assert "error" in my_day.record("[s:nope]")


def test_a_public_room_turn_carries_both_with_the_room_note(day):
    """12-24, Kohl: "usable *everywhere*". In a public room her day is her context, with a note."""
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    seen = {}

    class Client:
        ledger = None

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["system"], seen["tools"] = str(system), [t["name"] for t in tools]
            return ModelReply("hi", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="hi all",
        person={"user_name": "someone", "scope": "public"}, channel="babelr", provider="anthropic",
        model="m", client=Client(), catalog={}, workspace=Space(), run_router=lambda *a: None))
    import contact_history
    assert "TODAY SO FAR" in seen["system"] and "my_session" in seen["tools"]
    assert contact_history.ROOM_NOTE in seen["system"]


def test_the_lever_turns_it_off(day, levers):
    with levers(prompt_today=False):
        assert my_day.block() == ""
    assert "TODAY SO FAR" in my_day.block()
