"""She's told when a reply of hers didn't go through (plan "Next level means
Kohl only shows up to decide", 2674dd68). Babelr marks the message failed, with
Retry, and the person sees that; she found out hours later from context. Now the
organ's note reaches her next wakes, in every room, until it's a day old."""
import json

from tests.fakes.babelr import KOHL, ROBOKOHL
from tests.test_babelr_organ import _write_terms, babelr, make_organ  # noqa: F401  fixtures


async def test_a_reply_that_didnt_post_is_shown_at_her_next_wake_elsewhere(make_organ, babelr):
    organ = make_organ(reply=lambda e, c: "x" * 25000 if "novel" in e[-1].text else "ok")
    organ.start()
    await organ.poll_once()
    babelr.say("general", KOHL, "@cass write a novel")
    await organ.poll_once()
    assert babelr.agents[-1].sent == []  # too long: refused, marked failed
    babelr.dm_from(KOHL, "did that go up?")
    await organ.poll_once()
    context = organ.wakes[-1][1]
    assert len(context["undelivered"]) == 1
    line = context["undelivered"][0]
    assert "#general" in line and "@kohl" in line and "didn't post" in line and "characters" in line
    assert 'it began "xxxx' in line and "nothing of yours reached them" in line
    assert "Replies of yours that didn't go through lately" in context["prompt"]


async def test_a_failed_turn_is_shown_and_a_retry_that_finishes_says_so(make_organ, babelr):
    calls = []

    def reply(events, context):
        calls.append(context)
        if len(calls) == 1:
            raise RuntimeError("Rate limited (429)")
        return "Here now."

    organ = make_organ(reply=reply)
    organ.start()
    await organ.poll_once()
    dm_id = babelr.dm_from(KOHL, "you there?")
    await organ.poll_once()
    msg_id = babelr.dm_messages[dm_id][0]["id"]
    babelr.press_retry(msg_id)
    await organ.poll_once()
    # The retry's own turn already hears that the first one didn't run.
    assert "your turn didn't run" in calls[1]["undelivered"][0]
    babelr.say("general", KOHL, "@cass hi")
    await organ.poll_once()
    line = calls[2]["undelivered"][0]
    assert "Retried at" in line and "that turn finished" in line
    assert "nothing of yours reached them" not in line


async def test_nothing_is_shown_when_everything_landed(make_organ, babelr):
    organ = make_organ(reply="fine")
    organ.start()
    await organ.poll_once()
    babelr.dm_from(KOHL, "a")
    await organ.poll_once()
    babelr.dm_from(KOHL, "b")
    await organ.poll_once()
    assert organ.wakes[-1][1]["undelivered"] == []
    assert "didn't go through" not in organ.wakes[-1][1]["prompt"]


async def test_an_unremembered_dm_keeps_no_words_of_hers(make_organ, babelr):
    organ = make_organ(reply="y" * 25000)
    _write_terms(organ.config, {"unremembered": ["@RoboKohl"]})
    organ.start()
    await organ.poll_once()
    babelr.dm_from(ROBOKOHL, "tell me everything")
    await organ.poll_once()
    kept = organ.state.data["undelivered"]
    assert len(kept) == 1 and kept[0]["wrote"] and "start" not in kept[0]
    assert "yyyy" not in json.dumps(organ.state.data)


async def test_old_notes_age_out(make_organ, babelr):
    organ = make_organ(reply="ok")
    organ.start()
    organ.state.data["undelivered"] = [{"at": "2020-01-01T00:00:00+00:00", "place_label": "#general",
                                        "with": "kohl", "message_id": "m", "why": "x", "wrote": False}]
    assert organ._undelivered_lines() == []
