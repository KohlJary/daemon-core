"""One Babelr room being slow doesn't hold up the others.

The organ wakes rooms one after another inside poll_once, and doesn't poll
again until every wake is done. Kohl's DM sent while another person's turn
was slow waited behind it.

Lever babelr_rooms_in_parallel (off by default): each room's wake runs on its
own, and polling carries on. One room still gets one turn at a time, in order.
Off, rooms are answered one after another, as before."""
import asyncio

from tests.fakes.babelr import ERIS, KOHL
from tests.test_babelr_organ import babelr, make_organ  # noqa: F401  (fixtures)


def dm_texts(babelr, dm_id):
    return [m["text"] for m in babelr.dm_messages[dm_id] if m["author"]["id"] not in (KOHL["id"], ERIS["id"])]


async def until(cond, timeout=3):
    end = asyncio.get_running_loop().time() + timeout
    while not cond():
        if asyncio.get_running_loop().time() > end:
            raise AssertionError("timed out")
        await asyncio.sleep(0.01)


def slow_for(who, release, started):
    async def reply(events, context):
        if (events[-1].author_name or "").lstrip("@") == who:
            started.set()
            await release.wait()
        said = getattr(events[-1], "content", None) or getattr(events[-1], "text", "")
        return f"answer to {events[-1].author_name}: {said}"
    return reply


async def test_with_the_lever_on_a_slow_room_does_not_hold_up_another(make_organ, babelr, levers):
    release, started = asyncio.Event(), asyncio.Event()
    organ = make_organ()
    organ.set_wake_callback(slow_for("eris", release, started))
    organ.start()
    await organ.poll_once()
    eris_dm = babelr.dm_from(ERIS, "long question")
    with levers(babelr_rooms_in_parallel=True):
        await asyncio.wait_for(organ.poll_once(), 3)
        await until(started.is_set)
        kohl_dm = babelr.dm_from(KOHL, "you there?")
        await asyncio.wait_for(organ.poll_once(), 3)
        await until(lambda: dm_texts(babelr, kohl_dm) != [])
        assert dm_texts(babelr, eris_dm) == [], "Eris's turn is still running"
        release.set()
        await organ.finish_wakes()
    assert dm_texts(babelr, eris_dm) == ["answer to eris: long question"]
    assert dm_texts(babelr, kohl_dm) == ["answer to kohl: you there?"]


async def test_with_the_lever_on_one_room_keeps_one_turn_at_a_time_in_order(make_organ, babelr, levers):
    release, started = asyncio.Event(), asyncio.Event()
    calls = []
    inner = slow_for("kohl", release, started)

    async def reply(events, context):
        calls.append([e.content if hasattr(e, "content") else e.text for e in events])
        return await inner(events, context)

    organ = make_organ()
    organ.set_wake_callback(reply)
    organ.start()
    await organ.poll_once()
    kohl_dm = babelr.dm_from(KOHL, "first")
    with levers(babelr_rooms_in_parallel=True):
        await asyncio.wait_for(organ.poll_once(), 3)
        await until(started.is_set)
        babelr.dm_from(KOHL, "second", dm_id=kohl_dm)
        await asyncio.wait_for(organ.poll_once(), 3)
        await asyncio.sleep(0.05)
        assert len(calls) == 1, "the same room waits for its running turn"
        release.set()
        await organ.finish_wakes()
        await asyncio.wait_for(organ.poll_once(), 3)
        await organ.finish_wakes()
    assert len(calls) == 2
    assert dm_texts(babelr, kohl_dm) == ["answer to kohl: first", "answer to kohl: second"]


async def test_with_the_lever_off_rooms_are_answered_one_after_another(make_organ, babelr):
    release, started = asyncio.Event(), asyncio.Event()
    organ = make_organ()
    organ.set_wake_callback(slow_for("eris", release, started))
    organ.start()
    await organ.poll_once()
    eris_dm = babelr.dm_from(ERIS, "long question")
    first = asyncio.create_task(organ.poll_once())
    await until(started.is_set)
    assert not first.done(), "off: the poll waits for the wake"
    release.set()
    await asyncio.wait_for(first, 3)
    assert dm_texts(babelr, eris_dm) == ["answer to eris: long question"]


async def settle(organ):
    await organ.finish_wakes()
    await asyncio.sleep(0.01)


async def test_both_levers_on_a_failed_turn_is_rerun_at_most_once(make_organ, babelr, levers):
    calls = []

    async def reply(events, context):
        calls.append(1)
        raise RuntimeError("model unavailable")

    organ = make_organ()
    organ.set_wake_callback(reply)
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "you there?")
    with levers(babelr_rooms_in_parallel=True, babelr_retry_failed_turn=True):
        for _ in range(5):
            await asyncio.wait_for(organ.poll_once(), 3)
            await settle(organ)
        assert len(calls) == 2, "the original turn and one retry"
        assert dm_texts(babelr, dm_id) == []
        msg_id = babelr.dm_messages[dm_id][0]["id"]
        babelr.press_retry(msg_id)
        await asyncio.wait_for(organ.poll_once(), 3)
        await settle(organ)
    assert len(calls) == 3, "a person's Retry runs it again"


async def test_both_levers_on_a_held_message_whose_turn_fails_is_rerun_at_most_once(make_organ, babelr, levers):
    release, started = asyncio.Event(), asyncio.Event()
    calls = []

    async def reply(events, context):
        said = getattr(events[-1], "content", None) or getattr(events[-1], "text", "")
        if said == "first":
            started.set()
            await release.wait()
            return "answer to kohl: first"
        calls.append(said)
        raise RuntimeError("model unavailable")

    organ = make_organ()
    organ.set_wake_callback(reply)
    organ.start()
    await organ.poll_once()
    kohl_dm = babelr.dm_from(KOHL, "first")
    with levers(babelr_rooms_in_parallel=True, babelr_retry_failed_turn=True):
        await asyncio.wait_for(organ.poll_once(), 3)
        await until(started.is_set)
        babelr.dm_from(KOHL, "second", dm_id=kohl_dm)
        await asyncio.wait_for(organ.poll_once(), 3)
        await asyncio.sleep(0.05)
        assert calls == [], "held while the room's first turn runs"
        release.set()
        await settle(organ)
        for _ in range(5):
            await asyncio.wait_for(organ.poll_once(), 3)
            await settle(organ)
    assert calls == ["second", "second"], "the held message's turn and one retry"
