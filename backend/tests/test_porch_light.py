"""Porch light (lever porch_light): the house person's one-tap "I'm okay, just low" from Babelr's
porch plugin. While it's lit the turn says their silence is answered, and a first restated worry
answering only daemons is held; a danger word, a link, or the person writing still gets through.
Synthetic people only (Wren; the fakes' Kohl and Eris)."""
from datetime import datetime, timedelta, timezone

import pytest

import concerns
import contact_history as CH
from tests.fakes.babelr import ERIS, JARYK
from tests.test_concern_settle import WORRY, _mine, room  # noqa: F401  (room is a fixture)


def _light(hours_left=6.0, note="just low", lit=True):
    now = datetime.now(timezone.utc)
    return {"name": "wren", "lit": lit, "note": note,
            "since": (now - timedelta(hours=1)).isoformat(), "until": (now + timedelta(hours=hours_left)).isoformat()}


@pytest.fixture(autouse=True)
def people(monkeypatch):
    monkeypatch.setattr(CH, "_person", lambda p: (p.strip().lstrip("@").capitalize(), [p.strip().lstrip("@").lower()]))
    concerns._porch_cache.clear()
    yield
    concerns._porch_cache.clear()


class TestBlock:
    def test_lit_it_says_their_silence_is_answered_with_their_note(self):
        blk = concerns.porch_block("wren", light=_light())
        assert blk.startswith("## Wren's porch light is on")
        assert '("just low", their words)' in blk
        assert "their silence is answered" in blk and "emergency contact" in blk
        assert "real danger" in blk   # what they write still gets an answer

    def test_off_expired_or_unknown_says_nothing(self):
        assert concerns.porch_block("wren", light=_light(lit=False)) == ""
        assert concerns.porch_block("wren", light=_light(hours_left=-0.1)) == ""
        assert concerns.porch_block("wren", light={}) == ""

    def test_no_note_no_quote(self):
        assert "their words" not in concerns.porch_block("wren", light=_light(note=""))


class TestLookup:
    def test_handles_first_then_the_name(self, monkeypatch):
        monkeypatch.setattr(CH, "_person", lambda p: ("Wren", ["wren-b", "wren"]))
        asked = []

        def fetch(n):
            asked.append(n)
            return _light() if n == "wren" else None
        assert concerns.porch_light("Wren", fetch=fetch)["lit"]
        assert asked == ["wren-b", "wren"]

    def test_no_babelr_person_is_none(self):
        assert concerns.porch_light("wren", fetch=lambda n: None) is None


class TestHold:
    SISTER = [{"daemon": True, "text": "the mint needs water"}]

    def test_lit_a_first_worry_to_daemons_is_held(self):
        assert concerns.hold_echo(WORRY, self.SISTER, None, None) is None
        why = concerns.hold_echo(WORRY, self.SISTER, None, None, porch=True)
        assert why and "porch light" in why

    def test_lit_the_person_writing_still_gets_an_answer(self):
        batch = self.SISTER + [{"daemon": False, "text": "quiet night"}]
        assert concerns.hold_echo(WORRY, batch, None, None, porch=True) is None

    def test_lit_a_new_danger_word_or_link_still_goes_out(self):
        assert concerns.hold_echo(WORRY + " Should someone call an ambulance?", self.SISTER, None, None, porch=True) is None
        assert concerns.hold_echo(WORRY + " https://example.org/x", self.SISTER, None, None, porch=True) is None

    def test_lit_a_reply_about_something_else_posts(self):
        reply = "The seedlings are up. I repotted the basil. The kettle is on."
        assert concerns.hold_echo(reply, self.SISTER, None, None, porch=True) is None


class TestTurn:
    def test_the_light_rides_even_with_the_concern_store_off(self, tmp_path, monkeypatch, levers):
        monkeypatch.setattr(concerns, "_cached_porch", lambda p: _light())
        monkeypatch.setattr("house_identity.house_person", lambda: "wren")
        with levers(concerns=False, porch_light=True):
            assert "Wren's porch light is on" in concerns.turn_block(tmp_path)
        with levers(concerns=False, porch_light=False):
            assert concerns.turn_block(tmp_path) == ""

    def test_porch_lit_follows_the_lever(self, monkeypatch, levers):
        monkeypatch.setattr(concerns, "_cached_porch", lambda p: _light())
        with levers(porch_light=True):
            assert concerns.porch_lit("wren")
        with levers(porch_light=False):
            assert not concerns.porch_lit("wren")


class TestOrgan:
    async def _first_worry(self, organ, server, levers, lit, monkeypatch, who=ERIS, text="the mint needs water"):
        monkeypatch.setattr(concerns, "porch_lit", lambda *a, **k: lit)
        with levers(babelr=True, concern_settle=True, porch_light=True):
            assert organ.start()
            await organ.poll_once()
            server.say("workshop", who, f"@cass {text}")
            await organ.poll_once()

    async def test_unlit_a_first_worry_posts(self, room, levers, monkeypatch):  # noqa: F811
        organ, server = room
        await self._first_worry(organ, server, levers, False, monkeypatch)
        assert _mine(server) == [WORRY]

    async def test_lit_a_first_worry_is_held_and_she_is_told_why(self, room, levers, monkeypatch):  # noqa: F811
        organ, server = room
        await self._first_worry(organ, server, levers, True, monkeypatch)
        assert _mine(server) == []
        notes = [s["note"] for s in organ.state.data.get("settled", [])]
        assert any("porch light is on" in n for n in notes), notes

    async def test_lit_the_person_writing_gets_her_answer(self, room, levers, monkeypatch):  # noqa: F811
        organ, server = room
        await self._first_worry(organ, server, levers, True, monkeypatch, who=JARYK, text="hey, quiet night")
        assert _mine(server) == [WORRY]
