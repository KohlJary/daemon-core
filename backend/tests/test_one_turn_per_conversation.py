"""One turn at a time per conversation.

Nothing stopped two turns on the same conversation from running at once: a
POST /chat turn and a Babelr turn on a linked person's continuous conversation
could overlap, and each read the history before the other had written it."""
import asyncio

import chat_turn


def run(coro):
    return asyncio.run(coro)


def test_two_turns_on_one_conversation_do_not_overlap(monkeypatch):
    active = []
    overlaps = []

    async def fake(**kw):
        active.append(kw["conversation_id"])
        await asyncio.sleep(0.05)
        if active.count(kw["conversation_id"]) > 1:
            overlaps.append(kw["conversation_id"])
        active.remove(kw["conversation_id"])
        return kw["user_message"]

    monkeypatch.setattr(chat_turn, "_run_chat_turn", fake)

    async def both():
        return await asyncio.gather(
            chat_turn.run_chat_turn(conversation_id="c1", user_message="a"),
            chat_turn.run_chat_turn(conversation_id="c1", user_message="b"),
        )

    assert sorted(run(both())) == ["a", "b"]
    assert overlaps == []


def test_turns_on_different_conversations_still_run_together(monkeypatch):
    started = []
    release = None

    async def fake(**kw):
        started.append(kw["conversation_id"])
        await release.wait()
        return kw["conversation_id"]

    monkeypatch.setattr(chat_turn, "_run_chat_turn", fake)

    async def both():
        nonlocal release
        release = asyncio.Event()
        t = asyncio.gather(
            chat_turn.run_chat_turn(conversation_id="c1", user_message="a"),
            chat_turn.run_chat_turn(conversation_id="c2", user_message="b"),
        )
        await asyncio.sleep(0.05)
        assert sorted(started) == ["c1", "c2"], "different conversations shouldn't wait for each other"
        release.set()
        return await t

    assert sorted(run(both())) == ["c1", "c2"]


def test_a_failed_turn_releases_the_conversation(monkeypatch):
    calls = []

    async def fake(**kw):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("boom")
        return "ok"

    monkeypatch.setattr(chat_turn, "_run_chat_turn", fake)

    async def twice():
        try:
            await chat_turn.run_chat_turn(conversation_id="c1", user_message="a")
        except RuntimeError:
            pass
        return await asyncio.wait_for(
            chat_turn.run_chat_turn(conversation_id="c1", user_message="b"), 2)

    assert run(twice()) == "ok"


def test_turns_with_no_conversation_are_not_held_behind_each_other(monkeypatch):
    started = []

    async def fake(**kw):
        started.append(1)
        await release.wait()

    monkeypatch.setattr(chat_turn, "_run_chat_turn", fake)

    async def both():
        global release
        release = asyncio.Event()
        t = asyncio.gather(
            chat_turn.run_chat_turn(conversation_id=None, user_message="a"),
            chat_turn.run_chat_turn(conversation_id=None, user_message="b"),
        )
        await asyncio.sleep(0.05)
        assert len(started) == 2
        release.set()
        await t

    run(both())
