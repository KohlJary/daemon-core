"""A Babelr reply that fails is retried once by the organ, and never posted twice.

When her turn failed, or her reply didn't post, Babelr marked the message
failed and only a person pressing Retry ran it again. The organ now tries once
more by itself on a later poll. A reply that was written but didn't post is
posted again as it is, without asking her again; before posting it again, the
organ checks the room, so a reply that did land (and only looked failed) isn't
posted twice."""
import pytest

from tests.fakes.babelr import KOHL
from tests.test_babelr_organ import _Recorder, babelr, make_organ  # noqa: F401  (fixtures)


def dm_texts(babelr, dm_id):
    return [m["text"] for m in babelr.dm_messages[dm_id] if m["author"]["id"] != KOHL["id"]]


async def test_a_failed_turn_is_tried_once_more_without_a_person(make_organ, babelr, levers):
    calls = []

    def reply(events, context):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("model unavailable")
        return "Here now."

    organ = make_organ(reply=reply)
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "you there?")
    with levers(babelr_retry_failed_turn=True):
        await organ.poll_once()
        assert dm_texts(babelr, dm_id) == []
        await organ.poll_once()  # the organ's own retry
    assert len(calls) == 2
    assert dm_texts(babelr, dm_id) == ["Here now."]
    await organ.poll_once()
    assert len(calls) == 2 and dm_texts(babelr, dm_id) == ["Here now."]


async def test_a_turn_that_keeps_failing_is_retried_only_once(make_organ, babelr, levers):
    calls = []

    def reply(events, context):
        calls.append(1)
        raise RuntimeError("model unavailable")

    organ = make_organ(reply=reply)
    organ.start()
    await organ.poll_once()
    babelr.dm_from(KOHL, "you there?")
    with levers(babelr_retry_failed_turn=True):
        for _ in range(4):
            await organ.poll_once()
    assert len(calls) == 2


async def test_a_failed_turn_records_what_they_wrote(make_organ, babelr, levers):
    recorder = _Recorder()

    def reply(events, context):
        raise RuntimeError("model unavailable")

    organ = make_organ(reply=reply, recorder=recorder)
    organ.start()
    await organ.poll_once()
    babelr.dm_from(KOHL, "you there?")
    with levers(babelr_retry_failed_turn=True):
        await organ.poll_once()
    assert any(role == "user" and "you there?" in content for _, role, content in recorder.messages)


async def test_a_reply_that_did_not_post_is_posted_again_without_asking_her(make_organ, babelr, monkeypatch):
    calls = []

    def reply(events, context):
        calls.append(1)
        return "My answer."

    organ = make_organ(reply=reply)
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "question?")
    agent = babelr.agents[-1]
    real_send = agent.send
    fails = {"n": 1}

    def flaky(*a, **kw):
        if fails["n"]:
            fails["n"] -= 1
            raise RuntimeError("502 bad gateway")
        return real_send(*a, **kw)

    monkeypatch.setattr(agent, "send", flaky)
    await organ.poll_once()
    assert dm_texts(babelr, dm_id) == []
    await organ.poll_once()
    assert dm_texts(babelr, dm_id) == ["My answer."]
    assert len(calls) == 1, "the reply was already written; don't ask her again"


async def test_a_reply_that_landed_but_looked_failed_is_not_posted_twice(make_organ, babelr, monkeypatch):
    organ = make_organ(reply="My answer.")
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "question?")
    agent = babelr.agents[-1]
    real_send = agent.send

    def landed_then_failed(*a, **kw):
        real_send(*a, **kw)
        raise RuntimeError("timeout waiting for the answer")

    monkeypatch.setattr(agent, "send", landed_then_failed)
    await organ.poll_once()
    assert dm_texts(babelr, dm_id) == ["My answer."]
    monkeypatch.setattr(agent, "send", real_send)
    await organ.poll_once()
    await organ.poll_once()
    assert dm_texts(babelr, dm_id) == ["My answer."]


async def test_with_the_lever_off_a_failed_turn_waits_for_a_person(make_organ, babelr):
    calls = []

    def reply(events, context):
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("model unavailable")
        return "Here now."

    recorder = _Recorder()
    organ = make_organ(reply=reply, recorder=recorder)
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "you there?")
    for _ in range(3):
        await organ.poll_once()
    assert len(calls) == 1, "lever off: no retry by itself"
    assert dm_texts(babelr, dm_id) == []
    assert not any(role == "user" for _, role, _ in recorder.messages)
    msg_id = babelr.dm_messages[dm_id][0]["id"]
    babelr.press_retry(msg_id)
    await organ.poll_once()
    assert len(calls) == 2
    assert dm_texts(babelr, dm_id) == ["Here now."]
