"""Say it once (concerns.py; spec robokohl docs/specs/say-it-once.md). Synthetic people only."""
import json
from datetime import datetime, timedelta, timezone

import pytest

import concerns

T0 = datetime(2026, 12, 17, 3, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t

    def later(self, minutes):
        self.t += timedelta(minutes=minutes)
        return self.t.isoformat()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def store(tmp_path, clock):
    alias = {"r00k": "rook", "rook": "rook", "@rook": "rook"}
    return concerns.Concerns(tmp_path / "concerns.jsonl", canon=lambda h: alias.get(h.lower(), h.lower()),
                             notes_path=tmp_path / "notes.json", now=clock)


def test_one_check_in_then_no_repeats(store, clock):
    vent_at = T0.isoformat()
    assert store.raise_("rook", vent_at)["ok"]                    # 1. one check-in
    clock.later(40)
    r = store.raise_("@rook", vent_at)                            # silence isn't a reason
    assert not r["ok"] and "haven't answered" in r["why"]
    assert len(store.records()) == 1


def test_their_answer_closes_it_and_old_words_cant_reopen(store, clock):
    vent_at = T0.isoformat()
    store.raise_("rook", vent_at)
    ans = clock.later(60)
    c = store.answer("rook", "i'm fine, it's venting", at=ans)   # 2. the answer closes it
    assert c["ok"] and c["concern"]["state"] == "closed"
    assert "venting" not in json.dumps(store.records())           # only a hash is kept
    clock.later(600)
    r = store.raise_("rook", vent_at)                             # 5. the old line can't reopen it
    assert not r["ok"] and "before" in r["why"]
    r = store.raise_("rook")                                      # 3. no re-raise without new words
    assert not r["ok"]


def test_new_words_after_the_close_reopen_with_one_check_in(store, clock):
    store.raise_("rook", T0.isoformat())
    store.answer("rook", "fine", at=clock.later(60))
    new_at = clock.later(300)
    r = store.raise_("rook", new_at)                              # 4. new words reopen it
    assert r["ok"] and r["concern"]["reopens"]
    assert not store.raise_("rook", new_at)["ok"]                 # ...with one check-in


def test_a_standing_note_is_read_first(store, tmp_path):
    (tmp_path / "notes.json").write_text(json.dumps({"rook": "i say dark stuff to process it. it's not a plan."}))
    r = store.raise_("rook", T0.isoformat())
    assert not r["ok"] and "not a plan" in r["standing_note"]
    assert store.records() == []
    assert store.raise_("rook", T0.isoformat(), read_note=True)["ok"]


def test_the_turn_context_says_it_was_already_asked(store, clock):
    assert store.context_block() == ""
    store.raise_("rook", T0.isoformat())
    assert "asked rook on Dec 17, no answer yet" in store.context_block()
    store.answer("rook", "ok", at=clock.later(5))
    assert "rook answered on Dec 17: closed" in store.context_block()
    clock.later(60 * 24 * 30)
    assert store.context_block() == ""


def test_the_tool(store):
    assert concerns.run_tool(store, {"action": "raise", "about": "rook"})["ok"]
    assert concerns.run_tool(store, {"action": "list"})["concerns"][0]["state"] == "asked"
    assert concerns.run_tool(store, {"action": "answer", "about": "rook", "answer_text": "fine"})["ok"]
    assert not concerns.run_tool(store, {"action": "shout"})["ok"]


# ---- wiring: the lever, the router, the turn ----------------------------------------------

def test_the_tool_routes_and_is_offered_only_with_the_lever():
    import features
    from agent_loop.spec import conversation_spec
    from handlers.tool_router import TOOL_REGISTRY
    assert TOOL_REGISTRY["concern"] == "concerns"
    with features.override(concerns=False):
        assert "concern" not in conversation_spec().tool_names()
    with features.override(concerns=True):
        assert "concern" in conversation_spec().tool_names()


def test_off_by_default_in_every_profile():
    import features
    assert features.LEVERS["concerns"].default is False


@pytest.mark.asyncio
async def test_executor_and_turn_block_follow_the_lever(tmp_path, monkeypatch):
    import features
    import daemon_context
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: tmp_path)
    monkeypatch.setattr(concerns, "_known_as", lambda: {"r00k": "Rook"})
    with features.override(concerns=False):
        assert not (await concerns.execute_concern_tool("concern", {"action": "list"}))["success"]
        assert concerns.turn_block() == ""
    with features.override(concerns=True):
        r = await concerns.execute_concern_tool("concern", {"action": "raise", "about": "@r00k"})
        assert r["success"] and r["result"]["concern"]["about"] == "rook"
        r = await concerns.execute_concern_tool("concern", {"action": "raise", "about": "Rook"})
        assert not r["success"] and "already asked" in r["error"]
        assert "asked rook" in concerns.turn_block()
    assert (tmp_path / "concerns" / "concerns.jsonl").exists()


def test_a_close_points_at_her_message_and_the_block_names_it(tmp_path):
    """12-24, Kohl: "why isn't she able to resolve the hashes to the words". A close keeps a
    contact_history slug for where they said it; open_contact resolves it under that message's
    own access. A slug that doesn't parse isn't kept."""
    from concerns import Concerns
    c = Concerns(tmp_path / "c.jsonl")
    c.raise_("birch", read_note=True)
    rec = c.answer("birch", "I'm okay", at="2026-12-23T17:24:00+00:00", by="birch", place="workshop")["concern"]
    assert rec["answer_slug"].startswith("[c:2026-12-2") and rec["answer_slug"].endswith(":#workshop:birch]")
    assert f"Their words: open_contact {rec['answer_slug']}." in c.context_block()
    c.raise_("ash", read_note=True)
    assert c.answer("ash", "fine", slug="[c:2026-12-23:dm:ash]")["concern"]["answer_slug"] == "[c:2026-12-23:dm:ash]"
    c.raise_("rowan", read_note=True)
    assert c.answer("rowan", "fine", slug="not a slug")["concern"]["answer_slug"] is None
