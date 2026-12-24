"""Another house's daemon never meets Cass or Kohl in its own prompts.

12-24, a synthetic daemon (Vassago, person Ada) with every lever on: its chat prompt was clean,
but its session prompts named Kohl 12 times and Chapter House 3 (the seam's tool lines), and
build_continuous_context defaulted its kernel to "Cass" for any caller that didn't pass a name.
"""
import re

import pytest


@pytest.fixture
def other_house(monkeypatch):
    monkeypatch.setenv("CASS_DAEMON_NAME", "Vassago")
    monkeypatch.setenv("CASS_HOUSE_PERSON", "Ada")


def _hits(text):
    return {w: len(re.findall(rf"\b{w}\b", text)) for w in ("Cass", "Kohl", "jaryk", "Chapter House")
            if re.search(rf"\b{w}\b", text)}


@pytest.mark.unit
@pytest.mark.parametrize("activity", ["reflection", "research", "journal"])
def test_session_prompts_name_this_house(other_house, activity):
    from agent_loop.assemble import assemble
    from agent_loop.spec import Trigger, session_spec
    text = assemble(session_spec(activity), Trigger(source="schedule", why="my session"), []).text
    assert _hits(text) == {}


@pytest.mark.unit
def test_chat_kernel_defaults_to_this_houses_daemon(other_house):
    from continuous_context import build_continuous_context
    ctx = build_continuous_context(user_id=None, conversation_id=None, user_manager=None,
                                   thread_manager=None, question_manager=None,
                                   conversation_manager=None, memory=None, query=None, scope="public")
    assert "You are Vassago" in ctx.system_prompt
    assert "Cass" not in _hits(ctx.system_prompt)
