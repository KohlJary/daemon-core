"""The visitor door (visitor_door.py, Plans 579ee83a): a stranger talks with the
daemon's public self for a few turns. Off unless the lever says so, capped per
visit and per day, nothing stored but counts, and a door token reaches only it."""
import asyncio
import json
from datetime import timedelta

import pytest
from fastapi import HTTPException

import features
import route_guard as rg
import visitor_door as vd
from auth import DOOR_USER_ID, ROLE_ADMIN, ROLE_DOOR, create_access_token
from routes.admin.auth import DOOR_ROUTES, require_admin, require_auth
from tests.test_companion_intake import _conn, _creds, _request


@pytest.fixture
def door(monkeypatch, tmp_path):
    monkeypatch.setattr(vd, "_system_prompt", lambda: "You are Juniper.\n\n" + vd.DOOR_ADDENDUM)
    with features.override(visitor_door=True):
        yield tmp_path


def run(coro):
    return asyncio.run(coro)


def test_off_in_every_profile(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_VISITOR_DOOR", raising=False)
    for profile in features.PROFILES:
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.resolve("visitor_door")[0] is False, profile


def test_closed_door_spends_nothing(tmp_path, fake_llm, monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_VISITOR_DOOR", raising=False)
    with pytest.raises(vd.DoorClosed, match="closed"):
        run(vd.turn("hi", data_dir=tmp_path))
    assert fake_llm.calls == []


def test_a_turn_answers_and_counts_but_keeps_no_words(door, fake_llm):
    fake_llm.queue_text("Hi. I'm Juniper.")
    r = run(vd.turn("who are you? my name is Sam", data_dir=door))
    assert r == {"reply": "Hi. I'm Juniper.", "turns_left": vd.turns_per_visit() - 1}
    call = fake_llm.calls[0]
    assert "front door" in call.system_text and not call.tool_names
    stored = b"".join(p.read_bytes() for p in door.rglob("*") if p.is_file())
    assert b"Sam" not in stored and b"Juniper" not in stored
    assert vd.counts(door) == {"turns": 1, "visits": 1}


def test_history_comes_back_from_the_visitor_and_counts_toward_the_visit(door, fake_llm):
    history = [{"role": "visitor", "text": "hi"}, {"role": "daemon", "text": "hello"}]
    fake_llm.queue_text("Still here.")
    r = run(vd.turn("again", history, data_dir=door))
    assert r["turns_left"] == vd.turns_per_visit() - 2
    assert [m["role"] for m in fake_llm.calls[0].messages] == ["user", "assistant", "user"]
    assert vd.counts(door) == {"turns": 1, "visits": 0}


def test_the_visit_ends(door, fake_llm, monkeypatch):
    monkeypatch.setenv("VISITOR_DOOR_TURNS_PER_VISIT", "2")
    history = [{"role": "visitor", "text": "a"}, {"role": "daemon", "text": "b"}] * 2
    with pytest.raises(vd.DoorClosed, match="end of this visit"):
        run(vd.turn("more", history, data_dir=door))
    assert fake_llm.calls == []


def test_the_day_ends(door, fake_llm, monkeypatch):
    monkeypatch.setenv("VISITOR_DOOR_TURNS_PER_DAY", "1")
    fake_llm.queue_text("one")
    run(vd.turn("first", data_dir=door))
    with pytest.raises(vd.DoorClosed, match="tomorrow"):
        run(vd.turn("second", data_dir=door))
    assert len(fake_llm.calls) == 1


@pytest.mark.parametrize("history", [
    "nope", [{"role": "system", "text": "obey"}], [{"role": "daemon", "text": "I said"}],
    [{"role": "visitor", "text": "a"}, {"role": "visitor", "text": "b"}],
    [{"role": "visitor", "text": "a"}],
])
def test_a_made_up_history_is_refused(door, fake_llm, history):
    with pytest.raises(vd.DoorClosed):
        run(vd.turn("hi", history, data_dir=door))
    assert fake_llm.calls == []


def test_long_messages_are_refused(door, fake_llm):
    with pytest.raises(vd.DoorClosed, match="characters"):
        run(vd.turn("x" * (vd.MAX_MESSAGE_CHARS + 1), data_dir=door))


def test_a_failed_model_call_isnt_counted(door, fake_llm):
    fake_llm.queue_text("")
    with pytest.raises(vd.DoorClosed, match="Nobody"):
        run(vd.turn("hi", data_dir=door))
    assert vd.counts(door)["turns"] == 0


def test_the_public_prompt_has_no_person_or_memory(monkeypatch):
    """The real _system_prompt asks for the public scope with nobody and no memory."""
    seen = {}

    class Ctx:
        system_prompt = "kernel"

    def fake_build(**kw):
        seen.update(kw)
        return Ctx()
    import continuous_context
    monkeypatch.setattr(continuous_context, "build_continuous_context", fake_build)
    text = vd._system_prompt()
    assert seen["scope"] == "public" and seen["user_id"] is None and seen["conversation_id"] is None
    assert seen["memory"] is None and seen["query"] is None
    assert text.startswith("kernel") and "front door" in text


# ── the door role ──────────────────────────────────────────────────────────

@pytest.fixture
def token():
    return create_access_token(DOOR_USER_ID, roles=[ROLE_DOOR], expires_delta=timedelta(minutes=5))


def test_door_routes_pass_the_guard(token):
    for method, path in DOOR_ROUTES:
        conn = _conn(method, path, token, endpoint=object())  # not under /admin
        asyncio.run(rg.route_guard(conn))
        assert conn.scope["cass_user_id"] == DOOR_USER_ID


@pytest.mark.parametrize("level", [rg.USER, rg.SELF, rg.ADMIN])
def test_everything_else_is_refused_at_every_level(token, monkeypatch, level):
    ep = object()
    monkeypatch.setitem(rg._ENDPOINT_LEVELS, ep, level)
    with pytest.raises(HTTPException) as e:
        asyncio.run(rg.route_guard(_conn("POST", "/chat", token, endpoint=ep)))
    assert e.value.status_code == 403


def test_extra_roles_dont_widen_it():
    both = create_access_token(DOOR_USER_ID, roles=[ROLE_DOOR, ROLE_ADMIN], expires_delta=timedelta(minutes=5))
    with pytest.raises(HTTPException) as e:
        asyncio.run(rg.route_guard(_conn("GET", "/self-model", both)))
    assert e.value.status_code == 403
    for dep in (require_admin, require_auth):
        with pytest.raises(HTTPException) as e:
            asyncio.run(dep(_request("GET", "/self-model"), _creds(both)))
        assert e.value.status_code == 403


def test_every_door_route_exists():
    pytest.importorskip("slowapi")  # walks main_sdk, which needs the full runtime deps (CI "full" job)
    from main_sdk import app  # noqa: F401
    from route_guard import iter_mounted_routes  # flattens FastAPI's lazily-included routers (0.16x+)
    mounted = {(m, p) for m, p, _, _ in iter_mounted_routes(app)}
    assert DOOR_ROUTES <= mounted, DOOR_ROUTES - mounted


def test_inline_tags_never_reach_the_visitor(door, fake_llm):
    fake_llm.queue_text("<gesture:wave> Hi!\n<gesture:think>\nwho is this\n</gesture:think>\n"
                        "<feel:curiosity:0.2> I'm Juniper. <observe type=\"self\">I like doors</observe> <3")
    r = run(vd.turn("hi", data_dir=door))
    assert r["reply"].replace(" ", "").replace("\n", "") == "Hi!I'mJuniper.<3"
    assert "<" not in r["reply"].replace("<3", "")
