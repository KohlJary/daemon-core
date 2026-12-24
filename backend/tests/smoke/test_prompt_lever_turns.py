"""Smoke: each default-on prompt lever, on the real websocket chat turn (wiring pass, phase 1 step 2).

A bare smoke turn shows only two of them (prompt_body and metacog_tags), because every other section
is empty until there's something to put in it. So for each lever, the source under the lever's check
is seeded with a marker. The section's own assembly, the lever check and the turn path all run for
real. The test asserts the marker reaches the model's system prompt with the lever on and is gone
with it off. That's coverage of the wiring (depth "gate": the source is faked), not of what each
section computes; the fast suite has those.
"""
import pytest

from tests.smoke.test_ws_chat_turn import _chat, _chat_calls

MARK = "MARKER-prompt-lever-smoke"   # set per lever by the test (a leak names its source)


def _seed_people(mp, MARK):
    import house_people
    mp.setattr(house_people, "section", lambda paths=None: f"## People in this house\n- {MARK}")


def _seed_self_context(mp, MARK):
    import self_context
    mp.setattr(self_context, "build_self_context", lambda *a, **k: MARK)


def _seed_thymos(mp, MARK):
    import thymos
    mp.setattr(thymos, "get_thymos_context", lambda *a, **k: MARK)


def _seed_gremlin(mp, MARK):
    import gremlin
    mp.setattr(gremlin, "section", lambda *a, **k: MARK)


def _seed_relational(mp, MARK):
    import peopledex
    mp.setattr(peopledex.PeopleDexManager, "get_user_relational_context", lambda self, *a, **k: MARK)


def _seed_threads(mp, MARK):
    from memory.threads import ThreadManager
    mp.setattr(ThreadManager, "format_threads_context", lambda self, *a, **k: MARK)


def _seed_questions(mp, MARK):
    from memory.questions import OpenQuestionManager
    mp.setattr(OpenQuestionManager, "format_questions_context", lambda self, *a, **k: MARK)


def _seed_working_summary(mp, MARK):
    from conversations import ConversationManager
    mp.setattr(ConversationManager, "get_working_summary", lambda self, *a, **k: MARK)


def _seed_semantic(mp, MARK):
    import continuous_context
    mp.setattr(continuous_context, "_retrieve_semantic_memories", lambda *a, **k: MARK)


def _seed_identity(mp, MARK):
    import identity_snippets
    mp.setattr(identity_snippets, "get_active_snippet", lambda *a, **k: {"snippet_text": MARK})


def _seed_contact(mp, MARK):
    # The standing line is cached and refreshed in the background, so a cold call says nothing;
    # seed the cache the way a refresh would have.
    import time
    import contact_history
    from house_identity import house_person
    mp.setitem(contact_history._cache, house_person().lower(), (time.time(), MARK))


def _seed_today(mp, MARK):
    from datetime import datetime
    import my_day
    mp.setattr(my_day, "today", lambda *a, **k: [{"type": "reflection", "summary": MARK, "session_id": "s1",
                                                  "at": datetime.now()}])


SEEDS = {
    "prompt_house_people": _seed_people,
    "self_context": _seed_self_context,
    "prompt_thymos": _seed_thymos,
    "prompt_gremlin": _seed_gremlin,
    "prompt_relational": _seed_relational,
    "prompt_threads": _seed_threads,
    "prompt_questions": _seed_questions,
    "prompt_working_summary": _seed_working_summary,
    "prompt_semantic_memories": _seed_semantic,
    "prompt_identity_snippet": _seed_identity,
    "contact_history": _seed_contact,
    "prompt_today": _seed_today,
}
# Shown by a bare turn: no seed needed, the section's own text is the marker.
BARE = {"prompt_body": "## Your body", "metacog_tags": "<gesture:"}


def _where(text, mark):
    i = text.find(mark)
    return repr(text[max(0, i - 160):i + 40])


def _system(app, fake_llm, token, levers, **kw):
    fake_llm.calls.clear()
    fake_llm.queue_text("ok")
    with levers(**kw):
        _chat(app, token, "hi, anything new?")
    calls = _chat_calls(fake_llm)
    assert calls, "the turn made no chat call"
    return calls[0].system_text


@pytest.mark.parametrize("lever", sorted(SEEDS))
def test_a_seeded_section_follows_its_lever(booted_app, fake_llm, smoke_user, levers, monkeypatch, lever):
    _, token = smoke_user
    mark = f"MARKER-{lever}"
    SEEDS[lever](monkeypatch, mark)
    off = _system(booted_app, fake_llm, token, levers, **{lever: False})
    on = _system(booted_app, fake_llm, token, levers, **{lever: True})
    assert mark in on, f"{lever} on: the section didn't reach the prompt"
    assert mark not in off, f"{lever} off: the section still reached the prompt: {_where(off, mark)}"


@pytest.mark.parametrize("lever", sorted(BARE))
def test_a_bare_turn_section_follows_its_lever(booted_app, fake_llm, smoke_user, levers, lever):
    _, token = smoke_user
    on = _system(booted_app, fake_llm, token, levers, **{lever: True})
    off = _system(booted_app, fake_llm, token, levers, **{lever: False})
    assert len(on) > len(off), f"{lever}: no difference on the turn"
