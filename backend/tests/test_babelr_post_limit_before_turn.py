"""The post limit is checked before her turn, so no reply is made and then dropped.

The organ's post limit (5 posts a place a minute by default) was checked only
when the reply was posted. In a channel loop between two daemons, the 6th reply
was generated, paid for, and then refused as "Rate limited". Now a place whose
limit is spent doesn't wake her; what arrived is recorded as heard."""
import time

import pytest

from tests.fakes.babelr import ERIS, KOHL
from tests.test_babelr_organ import babelr, make_organ  # noqa: F401  (fixtures)


def _channel_posts(babelr, channel="general"):
    cid = next(c for c, ch in babelr.channels.items() if ch["name"] == channel)
    return [m for m in babelr.channel_messages[cid]]


async def test_a_spent_post_limit_does_not_wake_her(make_organ, babelr):
    organ = make_organ(reply="Here is my answer.", rate_limit_messages=2)
    organ.start()
    await organ.poll_once()  # baseline the channels
    assert organ.post("general", "first")["success"]
    assert organ.post("general", "second")["success"]
    babelr.say("general", KOHL, "@cass are you there?")
    await organ.poll_once()
    assert organ.wakes == [], "the limit was spent, so no turn should have been made"


async def test_what_arrived_while_the_limit_was_spent_waits_and_is_answered_later(make_organ, babelr):
    organ = make_organ(reply="Here is my answer.", rate_limit_messages=1, rate_limit_window=2)
    organ.start()
    await organ.poll_once()  # baseline the channels
    organ.post("general", "first")
    babelr.say("general", KOHL, "@cass a question while the limit is spent")
    await organ.poll_once()
    assert organ.wakes == []
    await organ.poll_once()
    assert organ.wakes == [], "still inside the window"
    time.sleep(2.1)
    await organ.poll_once()
    assert len(organ.wakes) == 1
    assert organ.wakes[0][0][-1].text == "@cass a question while the limit is spent"
    assert any(m["content"] == "Here is my answer." for row in _channel_posts(babelr)
               for m in [row["message"]])


async def test_under_the_limit_she_still_answers(make_organ, babelr):
    organ = make_organ(reply="Here is my answer.", rate_limit_messages=2)
    organ.start()
    await organ.poll_once()  # baseline the channels
    organ.post("general", "first")
    babelr.say("general", KOHL, "@cass are you there?")
    await organ.poll_once()
    assert len(organ.wakes) == 1


async def test_checking_before_the_turn_does_not_spend_a_post(make_organ, babelr):
    organ = make_organ(reply=lambda events, context: None, rate_limit_messages=2)
    organ.start()
    await organ.poll_once()  # baseline the channels
    for _ in range(3):  # turns that post nothing must not use up the limit
        babelr.say("general", KOHL, "@cass just listening?")
        await organ.poll_once()
    assert organ.post("general", "one")["success"]
    assert organ.post("general", "two")["success"]
    assert organ.post("general", "three")["error"] == "Rate limited"
