"""The "Right now" line (lever prompt_running_session, off by default): when one of her own
sessions is running, a private turn's prompt says so, with the session type and start time
only. Made-up sessions in memory; no real data."""
import asyncio
from datetime import datetime, timedelta

import pytest

from agent_loop import felt
import contact_history


@pytest.fixture
def running(monkeypatch):
    monkeypatch.setattr(felt, "_RUNNING", {})
    monkeypatch.setattr(felt, "_OWNER", {})
    monkeypatch.setattr(felt, "_TYPES", {}, raising=False)
    monkeypatch.setattr(felt, "_bus", lambda daemon_id: None)  # the bus write isn't what's tested
    monkeypatch.setattr(felt, "_daemon_key", lambda d: d, raising=False)
    return felt


def me():
    from database import get_daemon_id
    return get_daemon_id()


def start(session_id, kind, daemon=None, minutes_ago=0, allowed=30, focus=None):
    daemon = me() if daemon is None else daemon
    felt.session_started(daemon, kind, session_id, focus, allowed)
    began, mins = felt._RUNNING[session_id]
    felt._RUNNING[session_id] = (began - timedelta(minutes=minutes_ago), mins)


def turn(scope):
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    seen = {}

    class Client:
        ledger = None

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["system"] = str(system)
            return ModelReply("hi", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="hello",
        person={"user_name": "Kohl", "scope": scope}, channel="babelr_dm", provider="anthropic",
        model="m", client=Client(), catalog={}, workspace=Space(), run_router=lambda *a: None))
    return seen["system"]


def at(minutes_ago=0):
    return (datetime.now() - timedelta(minutes=minutes_ago)).strftime("%H:%M")


def test_private_turn_says_what_is_running(running, levers):
    start("aaaa1111", "listening", focus="Violator with Kohl")
    with levers(prompt_running_session=True):
        system = turn("private")
    assert f"Right now: a listening session, started {at()}." in system
    assert "Violator" not in system and "Kohl" not in system.split("Right now:")[1].split("\n")[0]


def test_lever_off_changes_nothing(running, levers):
    with levers(prompt_running_session=False):
        before = turn("private")
        start("aaaa1111", "listening")
        after = turn("private")
    assert "Right now:" not in after
    assert before == after


def test_house_and_public_turns_do_not_get_it(running, levers):
    start("aaaa1111", "listening")
    with levers(prompt_running_session=True):
        assert "Right now:" not in turn("house")
        assert "Right now:" not in turn("public")


def test_nothing_when_no_session_runs(running, levers):
    with levers(prompt_running_session=True):
        assert "Right now:" not in turn("private")
        assert contact_history.standing_blocks("private") is not None


def test_gone_after_the_session_ends(running, levers):
    start("aaaa1111", "listening")
    felt.session_ended("cass", "listening", "aaaa1111", "completed", None, 5, 1, 0)
    with levers(prompt_running_session=True):
        assert "Right now:" not in turn("private")


def test_gone_after_expiry(running, levers):
    start("aaaa1111", "listening", minutes_ago=200, allowed=30)
    with levers(prompt_running_session=True):
        assert "Right now:" not in turn("private")


def test_another_daemons_session_is_not_hers(running, levers, monkeypatch):
    start("bbbb2222", "research", daemon="another-daemon")
    with levers(prompt_running_session=True):
        assert "Right now:" not in turn("private")
    start("aaaa1111", "reflection")
    with levers(prompt_running_session=True):
        system = turn("private")
    line = system.split("Right now:")[1].split("\n")[0]
    assert "reflection session" in line and "research" not in line


def test_more_than_one_running_session(running, levers):
    start("aaaa1111", "listening", minutes_ago=20)
    start("bbbb2222", "art_study", minutes_ago=5)
    with levers(prompt_running_session=True):
        system = turn("private")
    assert (f"Right now: a listening session, started {at(20)}; "
            f"an art study session, started {at(5)}.") in system


def test_running_still_returns_ids(running):
    start("aaaa1111", "listening")
    assert felt.running() == ["aaaa1111"]


def test_lever_is_off_by_default(monkeypatch):
    import features
    for profile in ("fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        monkeypatch.delenv("CASS_FEATURE_PROMPT_RUNNING_SESSION", raising=False)
        assert features.resolve("prompt_running_session")[0] is False
