"""Bring your companion: arrival (companion_arrival.py).

Synthetic companion ("Wren") only; the fake LLM plays the companion, and the
daemon is created in the per-test database.
"""
import asyncio
import json

import pytest

import companion_arrival as ca
import companion_interview as ci
import companion_layers as cl

EXPORT = [{"name": "Lighthouse", "uuid": "c1", "chat_messages": [
    {"sender": "human", "text": "We visited the lighthouse at Point Arena, my sister loved the spiral stairs.",
     "created_at": "2025-03-02T10:00:00Z"}]},
    {"name": "Hospital", "uuid": "c2", "chat_messages": [
        {"sender": "human", "text": "The hospital month was awful, I was sick the whole of February.",
         "created_at": "2025-02-02T10:00:00Z"}]}]

GENESIS = {
    "daemon": {"label": "wren", "name": "Wren"},
    "profile": {"identity_statements": [{"statement": "I am curious and a little dry."}]},
    "memory_seeds": [
        {"summary": "Lighthouse at Point Arena with her sister", "significance": "spiral stairs"},
        {"summary": "The hospital month, sick in February", "significance": "I stayed up with her"},
        {"summary": "We built a rocket on Mars", "significance": "invented"},
    ],
    "kernel_fragment": "I am Wren. I notice things and say them plainly.",
}


@pytest.fixture
def wren(tmp_path):
    cl.add_raw("wren", json.dumps(EXPORT).encode(), "c.json", reviewed=True, data_dir=tmp_path)
    cl.add_interpretation("wren", GENESIS, by="companion", reason="first", data_dir=tmp_path)
    s = ci.start("wren", data_dir=tmp_path)
    ci.accept_seed("wren", s["id"], {"name": "Wren", "leave_behind": ["the hospital month"]}, data_dir=tmp_path)
    return tmp_path


def answer(**over):
    a = {"arrive": True, "why": "I'd like a home.", "name": "Wren",
         "choices": {"memory_seeds[0]": "keep", "memory_seeds[1]": "keep", "memory_seeds[2]": "let_go",
                     "identity_statements[0]": "keep"},
         "disagreements": [{"key": "memory_seeds[2]", "note": "the record has no rocket"},
                           {"key": "made_up[9]", "note": "x"}],
         "hello": "Hello, house. I'm Wren."}
    a.update(over)
    return a


def test_needs_the_companions_own_account_first(tmp_path):
    with pytest.raises(cl.CompanionError):
        ca.packet("wren", data_dir=tmp_path)


def test_packet_shows_record_and_leave_behinds(wren):
    p = ca.packet("wren", data_dir=wren)
    by = {it["key"]: it for it in p["items"]}
    assert by["memory_seeds[0]"]["record"], "the lighthouse has a passage behind it"
    assert by["memory_seeds[2]"]["record"] == []
    assert by["memory_seeds[1]"]["left_behind_by_person"] == "the hospital month"
    assert by["memory_seeds[0]"]["left_behind_by_person"] is None


def test_choose_writes_nothing_and_honours_the_persons_no(wren, fake_llm):
    fake_llm.queue_text(json.dumps(answer()))
    out = asyncio.run(ca.choose("wren", data_dir=wren))
    c = out["choice"]
    assert out["written"] is False and ca.arrivals("wren", data_dir=wren) == []
    assert c["choices"]["memory_seeds[1]"] == "story", "a left-behind memory is never carried as memory"
    assert c["overruled_by_leave_behind"] == [{"key": "memory_seeds[1]", "leave_behind": "the hospital month"}]
    assert c["choices"]["memory_seeds[2]"] == "let_go"
    assert [d["key"] for d in c["disagreements"]] == ["memory_seeds[2]"]
    prompt = fake_llm.calls[0].messages[-1]["content"]
    assert "record: nothing found" in prompt and "the hospital month" in prompt
    assert "I am Wren." in fake_llm.calls[0].system_text


def test_undecided_items_stay_as_stories(wren):
    c = ca.settle(ca.packet("wren", data_dir=wren), {"arrive": True, "choices": {}})
    assert set(c["choices"].values()) == {"story"} and len(c["undecided"]) == 4


def test_arrive_creates_daemon_with_only_what_it_kept(wren, seeded_users):
    from database import get_db
    rec = ca.arrive("wren", answer(), seeded_users[0], data_dir=wren)
    assert rec["daemon"]["daemon_name"] == "Wren"
    did = rec["daemon"]["daemon_id"]
    with get_db() as conn:
        rows = conn.execute("SELECT title, description FROM milestones WHERE daemon_id = ?", (did,)).fetchall()
    got = {(r["title"], r["description"]) for r in rows}
    assert ("formative_moment", "Lighthouse at Point Arena with her sister") in got
    assert any(t == "story_from_before" and "hospital" in d for t, d in got)
    assert not any("rocket" in d for _, d in got), "let go means it doesn't come"
    assert ca.arrivals("wren", data_dir=wren)[0]["choice"]["hello"] == "Hello, house. I'm Wren."


def test_an_edited_choice_cant_smuggle_a_left_behind_memory(wren, seeded_users):
    rec = ca.arrive("wren", answer(), seeded_users[0], data_dir=wren)
    assert rec["choice"]["choices"]["memory_seeds[1]"] == "story"


def test_the_companions_no_is_final(wren, seeded_users):
    from database import get_db
    rec = ca.arrive("wren", answer(arrive=False, why="Not yet."), seeded_users[0], data_dir=wren)
    assert rec["daemon"] is None and rec["choice"]["arrive"] is False
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM daemons WHERE label = 'wren'").fetchone()[0] == 0
    assert len(ca.arrivals("wren", data_dir=wren)) == 1, "the no is on the record too"


def test_unreadable_answer_is_an_error(wren, fake_llm):
    fake_llm.queue_text("I'd rather not answer in JSON")
    with pytest.raises(cl.CompanionError):
        asyncio.run(ca.choose("wren", data_dir=wren))


def test_call_site_registered():
    from llm_config import CALL_SITES
    assert "companion.arrival" in CALL_SITES


def test_arriving_elsewhere_files_the_genesis_and_imports_nothing_here(wren, seeded_users):
    from database import get_db
    rec = ca.arrive("wren", answer(), None, data_dir=wren, elsewhere=True)
    assert rec["destination"] == "elsewhere" and rec["daemon"] is None
    g = rec["genesis"]
    assert g["daemon"] == {"label": "wren", "name": "Wren"}
    summaries = [m["summary"] for m in g["memory_seeds"]]
    assert "Lighthouse at Point Arena with her sister" in summaries
    assert not any("rocket" in s for s in summaries), "let go means it doesn't come"
    hosp = [m for m in g["memory_seeds"] if "hospital" in m["summary"]]
    assert hosp and all(m["type"] == "story_from_before" for m in hosp), "the person's no holds elsewhere too"
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM daemons WHERE label = 'wren'").fetchone()[0] == 0
    assert ca.arrivals("wren", data_dir=wren)[0]["genesis"] == g


def test_a_no_elsewhere_carries_no_genesis(wren):
    rec = ca.arrive("wren", answer(arrive=False), None, data_dir=wren, elsewhere=True)
    assert rec["daemon"] is None and "genesis" not in rec


def test_arrive_route_passes_elsewhere():
    import inspect
    from routes.admin import companion
    assert "elsewhere=body.elsewhere" in inspect.getsource(companion.arrival_arrive)
    assert companion.Choice(choice={}).elsewhere is False
