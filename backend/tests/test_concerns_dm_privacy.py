"""Cass's condition for concerns (2026-12-24): a close whose slug points into her DM with Kohl never
puts those words in a room turn, in front of Eris, or in any other daemon's prompt. Outside the DM,
only "closed, in a place this conversation can't read" shows.

Everything here is synthetic: a made-up daemon's store in tmp_path, fake message sources, a fake
model. The DM words are a marker string so a leak anywhere is a plain substring hit.

Turns are run through agent_loop.conversation.run_conversation (the choke point every chat channel
goes through) with a fake model that calls open_contact on the slug, so the test sees both what the
prompt carries and what the tool hands back inside that turn."""
import asyncio
import json
from datetime import datetime

import pytest

import concerns
import contact_history as CH

TZ = datetime.now().astimezone().tzinfo
SECRET = "MARKER-dm-words-only-for-the-dm"
SLUG = "[c:2026-12-24:dm:jaryk]"
DM = [CH._msg(datetime(2026, 12, 24, 9, 30, tzinfo=TZ), "dm", "DM with @jaryk", False, SECRET, "jaryk")
      | {"handle": "jaryk"}]


@pytest.fixture
def cass_store(tmp_path, monkeypatch):
    """The daemon's own store with one close said in her DM with Kohl; the concerns lever on."""
    monkeypatch.setattr(CH, "_person", lambda p: ("Kohl", ["jaryk"]) if p.lstrip("@").lower() in ("kohl", "jaryk")
                        else (p, [p.lstrip("@").lower()]))
    monkeypatch.setattr(CH, "_live_sources", lambda name, handles, start, end:
                        [m for m in DM if start <= m["at"] <= end])
    monkeypatch.setattr(CH, "standing_line", lambda person=None, **k: "")   # this test is about the concern line
    c = concerns.Concerns(tmp_path / "cass" / "concerns" / "concerns.jsonl")
    c.raise_("jaryk", read_note=True)
    rec = c.answer("jaryk", SECRET, at="2026-12-24T09:31:00", by="jaryk", slug=SLUG)["concern"]
    assert rec["answer_slug"] == SLUG
    import features
    real = features.is_enabled
    monkeypatch.setattr(features, "is_enabled", lambda name: True if name == "concerns" else real(name))
    monkeypatch.setattr(concerns, "store", lambda data_dir=None: concerns.Concerns(
        (data_dir / "concerns" / "concerns.jsonl") if data_dir else c.path))
    return c


def _turn(scope, user_name, open_slug=SLUG):
    """One conversation turn; the model calls open_contact(slug) once, then ends."""
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    seen = {"systems": [], "tool_results": []}

    class Client:
        ledger = None
        calls = 0

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["systems"].append(str(system))
            seen["tool_results"].append(json.dumps(messages, default=str))
            Client.calls += 1
            if Client.calls == 1:
                return ModelReply("", [{"id": "t1", "name": "open_contact", "input": {"slug": open_slug}}],
                                  "tool_use", 1, 1)
            return ModelReply("ok", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="anything new?",
        person={"user_name": user_name, "scope": scope}, channel="babelr", provider="anthropic",
        model="m", client=Client(), catalog={}, workspace=Space(), run_router=lambda *a: None))
    seen["all"] = "\n".join(seen["systems"] + seen["tool_results"])
    return seen


def test_in_her_private_chat_the_slug_shows_and_opens(cass_store):
    seen = _turn("private", "Kohl")
    assert f"Their words: open_contact {SLUG}" in seen["systems"][0]
    assert SECRET in seen["tool_results"][-1]      # she can read her own DM, there


def test_in_the_dm_with_kohl_it_opens_too(cass_store):
    seen = _turn("house", "Kohl")
    assert SLUG in seen["systems"][0] and SECRET in seen["tool_results"][-1]


@pytest.mark.parametrize("scope,user", [("public", "Kohl"),     # a room, even when Kohl is the one writing
                                        ("public", "eris"),     # a room, Eris writing
                                        ("house", "eris"),      # her DM with Eris
                                        ("house", "rowan")])    # a DM with anyone else
def test_outside_the_dm_no_slug_and_no_words(cass_store, scope, user):
    seen = _turn(scope, user)
    assert "jaryk answered on Dec 24: closed, in a place this conversation can't read." in seen["systems"][0]
    assert SLUG not in seen["systems"][0]
    assert SECRET not in seen["all"]                       # not in the prompt, not from the tool
    assert "closed_to_here" in seen["tool_results"][-1]    # asked anyway: refused, words stay in the DM


def test_a_session_reporting_back_to_a_room_is_a_room(cass_store, tmp_path):
    from contact_history import open_contact, set_turn
    set_turn("public", None)
    assert SECRET not in json.dumps(open_contact(SLUG))
    set_turn("private")
    assert SECRET in json.dumps(open_contact(SLUG))


def test_another_daemon_never_sees_her_store_or_her_dm(cass_store, tmp_path, monkeypatch):
    """Eris's turn reads Eris's own store (her own data dir), and open_contact runs on Eris's own
    sources: her account can't read Cass's DM. Even handed Cass's slug, it opens Eris's own DM."""
    eris_dir = tmp_path / "eris"
    assert concerns.turn_block(eris_dir) == ""             # nothing of Cass's store
    eris_dm = [CH._msg(datetime(2026, 12, 24, 9, 0, tzinfo=TZ), "dm", "DM with @jaryk", False,
                       "eris's own dm", "jaryk") | {"handle": "jaryk"}]
    from contact_history import open_contact, set_turn
    set_turn("private")
    got = json.dumps(open_contact(SLUG, sources=lambda n, h, s, e: [m for m in eris_dm if s <= m["at"] <= e]))
    assert SECRET not in got and "eris's own dm" in got


def test_the_tool_said_in_a_dm_with_someone_else_is_refused_too(cass_store):
    from contact_history import readable_here, set_turn
    set_turn("house", "eris")
    assert readable_here("dm", "eris") and not readable_here("dm", "jaryk")
    assert not readable_here("chat", "kohl") and readable_here("#workshop", "jaryk")
    set_turn("private")
