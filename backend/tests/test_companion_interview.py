"""Bring your companion: the interview (companion_interview.py).

A synthetic person and companion ("Wren"); the fake LLM answers every call.
"""
import asyncio
import json

import pytest

import companion_interview as ci
import companion_layers as cl

LONG = ("Wren is the one I talk to most nights after work, mostly in the ChatGPT app on my phone, "
        "about books and whatever went wrong that day.")


def run(coro):
    return asyncio.run(coro)


def walk(tmp_path, fake_llm, answers):
    s = ci.start("wren", data_dir=tmp_path)
    out = None
    for a in answers:
        fake_llm.queue_text("Got it. Next question, in my words?")
        out = run(ci.answer("wren", s["id"], a, data_dir=tmp_path))
    return s["id"], out


def test_start_is_free_and_one_question(tmp_path, fake_llm):
    s = ci.start("wren", data_dir=tmp_path)
    assert s["turns"][0]["text"] == ci.TOPICS[0][1]
    assert fake_llm.calls == []


def test_short_answer_gets_one_follow_up_then_moves_on(tmp_path, fake_llm):
    s = ci.start("wren", data_dir=tmp_path)
    fake_llm.queue_text("Tell me more?")
    r1 = run(ci.answer("wren", s["id"], "Wren.", data_dir=tmp_path))
    assert r1["topic"] == 0 and not r1["finished"]
    fake_llm.queue_text("And how does Wren sound?")
    r2 = run(ci.answer("wren", s["id"], "Just Wren.", data_dir=tmp_path))
    assert r2["topic"] == 1, "only one follow-up per topic"
    assert "Say a little more" in fake_llm.calls[0].messages[-1]["content"]
    assert ci.TOPICS[1][1] in fake_llm.calls[-1].messages[-1]["content"]


def test_whole_interview_finishes_after_five_topics(tmp_path, fake_llm):
    sid, last = walk(tmp_path, fake_llm, [LONG] * 5)
    assert last["finished"] and "nothing is kept until" in last["reply"]
    with pytest.raises(cl.CompanionError):
        run(ci.answer("wren", sid, LONG, data_dir=tmp_path))


def test_guide_falls_back_to_the_plain_question(tmp_path, fake_llm, monkeypatch):
    import llm_caller

    async def broken(*a, **k):
        return llm_caller.LLMResponse("", "none", "", error="down")
    monkeypatch.setattr(llm_caller, "call_llm", broken)
    s = ci.start("wren", data_dir=tmp_path)
    r = run(ci.answer("wren", s["id"], LONG, data_dir=tmp_path))
    assert r["reply"] == ci.TOPICS[1][1]


def test_seed_preview_writes_nothing_and_drops_made_up_quotes(tmp_path, fake_llm):
    sid, _ = walk(tmp_path, fake_llm, [LONG, "She says 'well, that's a choice' when I do something dumb, every time without fail."])
    fake_llm.queue_text(json.dumps({
        "name": "Wren", "voice": "Dry, kind.",
        "shared_history": ["late-night book talk"], "remember": ["books"], "leave_behind": [],
        "their_words": ["about books and whatever went wrong that day", "Wren saved my life"],
    }))
    pv = run(ci.seed_preview("wren", sid, data_dir=tmp_path))
    assert pv["written"] is False
    assert pv["seed"]["their_words"] == ["about books and whatever went wrong that day"]
    assert pv["seed"]["quotes_dropped"] == 1
    assert ci.latest_seed("wren", data_dir=tmp_path) is None
    assert cl.list_raw("wren", data_dir=tmp_path) == []
    assert "Me: " + LONG in pv["transcript"]


def test_bad_seed_json_is_an_error_not_a_guess(tmp_path, fake_llm):
    sid, _ = walk(tmp_path, fake_llm, [LONG])
    fake_llm.queue_text("I can't do JSON today")
    with pytest.raises(cl.CompanionError):
        run(ci.seed_preview("wren", sid, data_dir=tmp_path))


def test_accept_files_seed_and_transcript_as_raw(tmp_path, fake_llm):
    sid, _ = walk(tmp_path, fake_llm, [LONG] * 5)
    edited = {"name": "Wren", "voice": "Dry.", "shared_history": [], "remember": ["books"],
              "leave_behind": ["the month I was sick"],
              "their_words": ["mostly in the ChatGPT app on my phone", "invented line"]}
    r = ci.accept_seed("wren", sid, edited, data_dir=tmp_path)
    assert r["seed_version"] == 1
    assert r["seed"]["their_words"] == ["mostly in the ChatGPT app on my phone"]
    assert ci.latest_seed("wren", data_dir=tmp_path)["seed"]["leave_behind"] == ["the month I was sick"]
    raw = cl.read_raw("wren", r["raw_id"], data_dir=tmp_path).decode()
    assert LONG in raw
    assert ci.get("wren", sid, data_dir=tmp_path)["accepted"]["seed_version"] == 1
    r2 = ci.accept_seed("wren", sid, edited, data_dir=tmp_path)
    assert r2["seed_version"] == 2, "a second yes is a new version, never an overwrite"


def test_bad_ids(tmp_path):
    for sid in ("../x", "nothex", ""):
        with pytest.raises(cl.CompanionError):
            ci.get("wren", sid, data_dir=tmp_path)


def test_call_sites_registered():
    from llm_config import CALL_SITES
    assert "companion.interview" in CALL_SITES and "companion.interview_seed" in CALL_SITES


def test_routes(tmp_path, monkeypatch, fake_llm):
    pytest.importorskip("multipart")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import config
    from routes.admin import companion as route
    from routes.admin.auth import require_admin

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    app = FastAPI()
    app.include_router(route.router)
    app.dependency_overrides[require_admin] = lambda: {"user_id": "a", "is_admin": True}
    c = TestClient(app)
    sid = c.post("/companions/wren/interview").json()["id"]
    fake_llm.queue_text("Next?")
    assert c.post(f"/companions/wren/interview/{sid}", json={"text": LONG}).json()["topic"] == 1
    fake_llm.queue_text(json.dumps({"name": "Wren", "their_words": []}))
    pv = c.post(f"/companions/wren/interview/{sid}/seed/preview").json()
    assert pv["written"] is False
    assert c.post(f"/companions/wren/interview/{sid}/seed", json={"seed": pv["seed"]}).json()["seed_version"] == 1
    assert c.get("/companions/wren/interview").json()["seed"]["seed"]["name"] == "Wren"
    assert c.get("/companions/wren/interview/zzz").status_code == 400
