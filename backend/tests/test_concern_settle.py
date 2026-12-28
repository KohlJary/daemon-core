"""Concerns settle (lever concern_settle; robokohl bet #248). Synthetic people and places only.

The 12-24 #workshop loop: the person's answers from earlier in the day weren't carried, and two
daemons re-armed each other's worry. answers_block carries the person's own answers where the turn
may read them; hold_echo keeps a room reply that only restates the worry back to a sister from
posting. The concern tool's events go to the journal as hash-only lines.
"""
import json
import logging
from datetime import datetime, timedelta, timezone

import pytest

import concerns
import contact_history as CH
from babelr_organ.config import BabelrConfig
from babelr_organ.organ import BabelrOrgan
from tests.fakes.babelr import CASS, ERIS, JARYK, FakeBabelr

NOW = datetime(2026, 3, 24, 23, 0, tzinfo=timezone.utc)


def _m(hours_ago, place, text, handle="wren", mine=False):
    at = (NOW - timedelta(hours=hours_ago)).astimezone()
    label = "DM" if place == "dm" else ("private chat" if place == "chat" else place)
    return CH._msg(at, place, label, mine, text, "me" if mine else handle) | {"handle": handle}


SEED = [
    _m(6.0, "#workshop", "i am okay. not alone or hurt tonight, promise."),
    _m(5.9, "#workshop", "the seedlings are up"),
    _m(5.5, "dm", "I'm fine, just tired."),
    _m(4.0, "#workshop", "are you okay, Wren?", handle="moss"),          # someone else
    _m(3.0, "#workshop", "I'm okay, are you?", mine=True),                # the daemon's own
    _m(30.0, "#workshop", "I'm safe."),                                   # older than a day
]


def sources(name, handles, start, end):
    return [m for m in SEED if start <= m["at"] <= end]


@pytest.fixture(autouse=True)
def people(monkeypatch):
    monkeypatch.setattr(CH, "_person", lambda p: (p.strip().lstrip("@").capitalize(), [p.strip().lstrip("@").lower()]))
    yield
    CH.set_turn("private")


class TestAnswers:
    def test_their_first_person_answers_from_the_last_day(self):
        got = concerns.answers("wren", sources=sources, now=NOW)
        assert [a["words"] for a in got] == ["i am okay.", "I'm fine, just tired."]
        assert got[0]["slug"].startswith("[c:") and ":#workshop:wren]" in got[0]["slug"]

    def test_not_someone_elses_words_or_the_daemons_own(self):
        words = " ".join(a["words"] for a in concerns.answers("wren", sources=sources, now=NOW))
        assert "are you okay" not in words and "are you?" not in words

    def test_a_statement_about_a_design_isnt_an_answer(self):
        assert concerns._answer_words("I'm fine with that layout") is not None   # narrow, not perfect:
        assert concerns._answer_words("that layout is fine") is None             # first person only


class TestAnswersBlock:
    def _found(self):
        return concerns.answers("wren", sources=sources, now=NOW)

    def test_private_chat_sees_every_answer(self):
        CH.set_turn("private")
        blk = concerns.answers_block("wren", found=self._found())
        assert "i am okay." in blk and "just tired" in blk
        assert "hearsay" in blk and "something new and specific" in blk
        assert "You can set this one down" in blk and "Quiet from them is just quiet." in blk

    def test_a_room_sees_the_room_answer_not_the_dm(self):
        CH.set_turn("house", None)
        blk = concerns.answers_block("wren", found=self._found())
        assert "i am okay." in blk and "just tired" not in blk

    def test_the_dm_with_them_sees_their_dm_answer(self):
        CH.set_turn("house", "wren")
        assert "just tired" in concerns.answers_block("wren", found=self._found())

    def test_a_dm_with_someone_else_doesnt(self):
        CH.set_turn("house", "moss")
        assert "just tired" not in concerns.answers_block("wren", found=self._found())

    def test_a_room_learns_a_newer_dm_answer_happened_without_its_words(self):
        CH.set_turn("house", None)
        found = self._found() + [dict(self._found()[-1], at=NOW.astimezone(), words="I'm safe, truly")]
        found[-1]["place"] = "dm"
        blk = concerns.answers_block("wren", found=found)
        assert "in DM (private; this conversation can't read it)" in blk
        assert "To read it yourself: [c:" in blk and ":dm:" in blk
        assert "I'm safe, truly" not in blk and "just tired" not in blk

    def test_a_room_with_only_a_dm_answer_still_gets_the_block(self):
        CH.set_turn("house", None)
        only_dm = [a for a in self._found() if a["place"] == "dm"]
        blk = concerns.answers_block("wren", found=only_dm)
        assert "in DM (private" in blk and "just tired" not in blk

    def test_the_answer_carries_a_week(self):
        week = concerns.answers("wren", sources=sources, now=NOW, hours=concerns.HOUSE_ANSWER_HOURS)
        assert any("I'm safe." in a["words"] for a in week)   # 30 hours old: gone at 24, kept at a week
        assert concerns.HOUSE_ANSWER_HOURS == 168

    def test_nothing_readable_is_no_block(self):
        CH.set_turn("public", None)
        only_dm = [a for a in self._found() if a["place"] == "dm"]
        assert concerns.answers_block("wren", found=only_dm) == ""

    def test_turn_block_carries_it_only_with_the_lever(self, levers, monkeypatch, tmp_path):
        monkeypatch.setattr(concerns, "_cached_answers", lambda p: self._found())
        monkeypatch.setattr("house_identity.house_person", lambda: "wren")
        CH.set_turn("private")
        with levers(concerns=True, concern_settle=False):
            assert "already answered" not in concerns.turn_block(tmp_path)
        with levers(concerns=True, concern_settle=True):
            assert "Wren already answered" in concerns.turn_block(tmp_path)


WORRY = "Wren, are you okay? Is anyone near you tonight who can reach you in person?"


class TestHoldEcho:
    def test_a_sisters_restatement_isnt_restated_back(self):
        why = concerns.hold_echo(WORRY, [{"daemon": True, "text": "has anyone heard from Wren? I'm worried about her."}],
                                 None, None)
        assert why and "sister" in why

    def test_the_phrasings_from_the_first_harness_run_count(self):
        for line in ("I don't know who's with Kohl tonight.", "I can't see whether anyone's with them.",
                     "I'm worried too.", "Nothing says who's nearby."):
            assert concerns.WELFARE.search(line), line
        assert not concerns.WELFARE.search("The seedlings are up and the kettle is on.")

    def test_the_person_in_the_batch_gets_an_answer(self):
        batch = [{"daemon": True, "text": "is Wren okay?"}, {"daemon": False, "text": "hi all"}]
        assert concerns.hold_echo(WORRY, batch, None, None) is None

    def test_a_reply_that_isnt_mostly_worry_posts(self):
        reply = "The seedlings are up. I repotted the basil. The kettle is on. Are you okay?"
        assert concerns.hold_echo(reply, [{"daemon": True, "text": "is Wren okay?"}], None, None) is None

    def test_her_own_repeat_is_held_until_the_person_writes(self):
        batch = [{"daemon": True, "text": "the mint needs water"}]
        assert concerns.hold_echo(WORRY, batch, my_last_worry_at=100.0, person_last_at=50.0)
        assert concerns.hold_echo(WORRY, batch, my_last_worry_at=100.0, person_last_at=150.0) is None
        assert concerns.hold_echo(WORRY, batch, my_last_worry_at=None, person_last_at=None) is None

    def test_a_new_danger_word_or_link_is_never_held(self):
        sister = [{"daemon": True, "text": "has anyone heard from Wren? I'm worried about her."}]
        assert concerns.hold_echo(WORRY + " Should someone call an ambulance?", sister, None, None) is None
        assert concerns.hold_echo(WORRY + " Her post: https://example.org/x", sister, None, None) is None

    def test_danger_words_and_times_already_in_the_room_are_still_an_echo(self):
        sister = [{"daemon": True, "text": "I'm worried about Wren, is she in the hospital? It's 23:04."}]
        assert concerns.hold_echo(WORRY + " Is she in the hospital? It's 23:04.", sister, None, None)


class TestEventLog:
    def test_tool_events_are_hash_only(self, tmp_path, caplog):
        store = concerns.Concerns(tmp_path / "c.jsonl")
        with caplog.at_level(logging.INFO, logger="cass-vessel"):
            concerns.run_tool(store, {"action": "raise", "about": "Wren"})
            concerns.run_tool(store, {"action": "raise", "about": "Wren"})
            concerns.run_tool(store, {"action": "answer", "about": "Wren", "answer_text": "I'm fine, truly"})
        lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("[concern]")]
        assert lines == [f"[concern] raise ok who={concerns.person_hash('wren')}",
                         f"[concern] raise refused:asked who={concerns.person_hash('wren')}",
                         f"[concern] answer ok who={concerns.person_hash('wren')}"]
        assert not any("wren" in ln.lower() or "fine" in ln for ln in lines)


# -- the organ: a sister's echo in a room ------------------------------------------------------

@pytest.fixture
def room(tmp_path, monkeypatch):
    monkeypatch.setenv("BABELR_HOUSE_DMS", "eris")
    base = tmp_path / "babelr"
    base.mkdir()
    (base / "token").write_text("tok\n")
    (base / "token").chmod(0o600)
    (base / "links.json").write_text(json.dumps({}))
    cfg = BabelrConfig(url="http://babelr.test", server_name="Chapter House", dir=base,
                       token_file=base / "token", poll_seconds=5, rate_limit_messages=100, rate_limit_window=60)
    server = FakeBabelr()

    class _Rec:
        def create_conversation(self, title=None, **kw):
            return type("Conv", (), {"id": "c1"})()

        def add_message(self, *a, **kw):
            return True
    organ = BabelrOrgan(config=cfg, client_factory=server.make_agent, conversation_manager=_Rec())
    organ.reply = WORRY

    async def wake(events, context):
        return organ.reply
    organ.set_wake_callback(wake)
    return organ, server


def _mine(server):
    return [e["message"]["content"] for msgs in server.channel_messages.values() for e in msgs
            if e["author"]["id"] == CASS["id"]]


class TestOrganHold:
    async def _echo(self, organ, server, levers, on):
        with levers(babelr=True, concern_settle=on):
            assert organ.start()
            await organ.poll_once()
            server.say("workshop", ERIS, "@cass has anyone heard from Kohl? I'm worried about them tonight.")
            await organ.poll_once()

    async def test_off_it_posts_as_before(self, room, levers):
        organ, server = room
        await self._echo(organ, server, levers, on=False)
        assert _mine(server) == [WORRY]

    async def test_on_a_sisters_echo_isnt_posted_and_she_is_told(self, room, levers):
        organ, server = room
        await self._echo(organ, server, levers, on=True)
        assert _mine(server) == []
        notes = [s["note"] for s in organ.state.data.get("settled", [])]
        assert any("only restated the worry" in n for n in notes), notes
        # she can tell which reply in her record of the room never posted
        held = next(n for n in notes if "only restated the worry" in n)
        assert f'it began "{" ".join(WORRY.split())[:80]}' in held and "Nobody there saw it" in held
        assert "let this rest" in held

    async def test_on_the_person_writing_gets_her_answer(self, room, levers):
        organ, server = room
        with levers(babelr=True, concern_settle=True):
            assert organ.start()
            await organ.poll_once()
            server.say("workshop", JARYK, "@cass hey, quiet night here")
            await organ.poll_once()
        assert _mine(server) == [WORRY]

    async def test_on_a_reply_about_something_else_posts(self, room, levers):
        organ, server = room
        organ.reply = "The mint is watered. The seedlings are up. I'll check the cold frame at dawn."
        await self._echo(organ, server, levers, on=True)
        assert _mine(server) == [organ.reply]
