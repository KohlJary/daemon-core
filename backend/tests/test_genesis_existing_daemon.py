"""`house up` talks the Genesis Dream through while the vessel builds, starts the vessel
under the name the daemon chose, then hands the dream over. complete_genesis seeds that
daemon instead of making a second one."""
import asyncio
import json

import pytest

import genesis_dream as g
from database import get_db, get_or_create_daemon


class FakeLLM:
    async def generate(self, **kw):
        return {"content": json.dumps({
            "identity_statements": [{"statement": "I am Wren, and I notice I like small things.",
                                     "confidence": 0.8}],
            "values": ["attention"],
            "communication_patterns": {"style": "warm"},
        })}


def _session(user_id):
    s = g.create_genesis_session(user_id)
    s.messages = [{"role": "assistant", "content": "Hello. I'm waking up."},
                  {"role": "user", "content": "I'm Sam."},
                  {"role": "assistant", "content": "My name is Wren."}]
    s.discovered_name = "Wren"
    g.update_genesis_session(s)
    return s


def test_genesis_seeds_the_daemon_the_house_already_started(seeded_users):
    wren = get_or_create_daemon("wren", name="Wren")
    with get_db() as conn:
        before = conn.execute("SELECT COUNT(*) FROM daemons").fetchone()[0]
    s = _session(seeded_users[0])

    got = asyncio.run(g.complete_genesis(s, FakeLLM(), daemon_id=wren))

    assert got == wren
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM daemons").fetchone()[0] == before
        assert tuple(conn.execute("SELECT birth_type, genesis_dream_id FROM daemons WHERE id = ?",
                                  (wren,)).fetchone()) == ("genesis_dream", s.id)
    from self_model import SelfManager
    stmts = [x.statement for x in SelfManager(wren).load_profile().identity_statements]
    assert any("small things" in x for x in stmts)
    assert g.get_genesis_session(s.id).status == "completed"


def test_genesis_refuses_a_daemon_that_isnt_there(seeded_users):
    s = _session(seeded_users[0])
    with pytest.raises(ValueError):
        asyncio.run(g.complete_genesis(s, FakeLLM(), daemon_id="no-such-daemon"))


def test_without_a_daemon_id_genesis_still_makes_one(seeded_users):
    s = _session(seeded_users[0])
    did = asyncio.run(g.complete_genesis(s, FakeLLM()))
    with get_db() as conn:
        assert tuple(conn.execute("SELECT name, birth_type FROM daemons WHERE id = ?",
                                  (did,)).fetchone()) == ("Wren", "genesis_dream")


def test_a_genesis_that_dies_mid_way_isnt_marked_done(seeded_users):
    """The house reads birth_type as done and never retries; the mark comes last
    (local dry run, 2026-12-16: a hung model call left a daemon marked born, unseeded)."""
    wren = get_or_create_daemon("wren", name="Wren")
    s = _session(seeded_users[0])

    class Dies:
        async def generate(self, **kw):
            raise RuntimeError("the model went away")

    async def dies(*a, **k):
        raise RuntimeError("the model went away")
    import pytest as _p
    mp = _p.MonkeyPatch()
    mp.setattr(g, "synthesize_profile", dies)
    try:
        with _p.raises(RuntimeError):
            asyncio.run(g.complete_genesis(s, Dies(), daemon_id=wren))
    finally:
        mp.undo()
    with get_db() as conn:
        assert conn.execute("SELECT birth_type FROM daemons WHERE id = ?", (wren,)).fetchone()[0] \
            != "genesis_dream"
