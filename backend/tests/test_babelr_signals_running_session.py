"""A Babelr message that reaches her is signalled, so a running session hears it.

agent_loop/interrupt.py lets a running session end cleanly when a conversation
arrives. The websocket, Home Assistant, the relay and POST /chat raise that
signal; the Babelr wake never did, so a session only learned of a Babelr
message afterwards, from the messages table, once the turn was stored."""
from datetime import datetime, timedelta

import pytest

from agent_loop import interrupt
from tests.fakes.babelr import KOHL, ROBOKOHL
from tests.test_babelr_organ import babelr, make_organ  # noqa: F401  (fixtures)


@pytest.fixture(autouse=True)
def fresh_signal():
    interrupt.reset()
    yield
    interrupt.reset()


async def test_a_babelr_dm_signals_a_running_session(make_organ, babelr, levers):
    organ = make_organ(reply="Hi.")
    organ.start()
    await organ.poll_once()
    started = datetime.now() - timedelta(seconds=1)
    babelr.dm_from(KOHL, "are you there?")
    with levers(agent_loop=True, babelr_signals_session=True):
        await organ.poll_once()
        assert len(organ.wakes) == 1
        assert interrupt.conversation_since(started, None), "the DM should reach a running session"


async def test_a_channel_mention_signals_a_running_session(make_organ, babelr, levers):
    organ = make_organ(reply="Here.")
    organ.start()
    await organ.poll_once()
    started = datetime.now() - timedelta(seconds=1)
    babelr.say("general", KOHL, "@cass hello")
    with levers(agent_loop=True, babelr_signals_session=True):
        await organ.poll_once()
        assert len(organ.wakes) == 1
        assert interrupt.conversation_since(started, None)


async def test_channel_chatter_that_does_not_reach_her_signals_nothing(make_organ, babelr, levers):
    organ = make_organ(reply="Here.")
    organ.start()
    await organ.poll_once()
    started = datetime.now() - timedelta(seconds=1)
    babelr.say("general", ROBOKOHL, "anyone around?")
    with levers(agent_loop=True, babelr_signals_session=True):
        await organ.poll_once()
        assert organ.wakes == []
        assert interrupt.conversation_since(started, None) is None


async def test_with_agent_loop_off_nothing_is_signalled(make_organ, babelr, levers):
    organ = make_organ(reply="Hi.")
    organ.start()
    await organ.poll_once()
    started = datetime.now() - timedelta(seconds=1)
    babelr.dm_from(KOHL, "are you there?")
    with levers(agent_loop=False):
        await organ.poll_once()
    assert interrupt.conversation_since(started, None) is None


async def test_with_its_lever_off_a_babelr_dm_signals_nothing(make_organ, babelr, levers):
    organ = make_organ(reply="Hi.")
    organ.start()
    await organ.poll_once()
    started = datetime.now() - timedelta(seconds=1)
    babelr.dm_from(KOHL, "are you there?")
    with levers(agent_loop=True, babelr_signals_session=False):
        await organ.poll_once()
        assert len(organ.wakes) == 1
        assert interrupt.conversation_since(started, None) is None
