"""Her goals in conversation (goals_block.conversation_text, Plans 1721de56): hers to bring up
when it fits, never a status report; private and house only; behind goals_in_conversation."""
import pytest

import features
import goals_block as gb
from tests.test_goals_block import PLANS, _goal


def _text(**kw):
    return gb.conversation_text("d", plans=lambda: PLANS, goals=lambda d: [_goal()], **kw)


def test_off_without_its_lever():
    with features.override(goals_in_conversation=False):
        assert _text() == ""


def test_never_in_a_public_conversation():
    with features.override(goals_in_conversation=True):
        assert _text(scope="public") == ""
        assert _text(scope="house").startswith(gb.CONVERSATION_HEAD)


def test_loop_chat_gets_her_own_goals_and_the_invitation_not_her_plans_twice():
    with features.override(goals_in_conversation=True):
        text = _text()
    assert "never as a status report" in text and "babelr_plans" in text and "create_working_question" in text
    assert "Goals I set myself (my plans are above):" in text
    assert "**Why the swifts leave early**" in text and "Next: Read the second paper" in text
    assert "Ears and studio" not in text   # the loop's chat already shows her plans


def test_the_older_chat_path_gets_her_plans_too():
    with features.override(goals_in_conversation=True):
        text = _text(with_plans=True)
    assert "**Ears and studio**" in text and "Done when: I finish one song" in text
    assert "**Why the swifts leave early**" in text


def test_nothing_of_hers_still_says_what_it_means_to_take_one_on():
    with features.override(goals_in_conversation=True):
        text = gb.conversation_text("d", plans=lambda: [], goals=lambda d: [])
    assert "take it on" in text and "Goals I set myself" not in text


def test_budgeted_whole_goals_only():
    many = [_goal(id=f"g{i}", title=f"Goal number {i} " + "x" * 150) for i in range(12)]
    with features.override(goals_in_conversation=True):
        text = gb.conversation_text("d", goals=lambda d: many, max_chars=900)
    assert len(text) < 1100 and "more (babelr_plans, or review_goals)" in text


def test_a_failed_read_never_breaks_the_conversation():
    def broken(*a):
        raise RuntimeError("db down")
    with features.override(goals_in_conversation=True):
        text = gb.conversation_text("d", with_plans=True, plans=broken, goals=broken)
    assert text.startswith(gb.CONVERSATION_HEAD)


@pytest.mark.unit
def test_in_the_older_chat_context_private_only(daemon_id, monkeypatch):
    monkeypatch.setattr(gb, "_read_plans", lambda: PLANS)
    monkeypatch.setattr(gb, "_read_goals", lambda d: [_goal()])
    from continuous_context import build_continuous_context

    def build(scope):
        return build_continuous_context(user_id=None, conversation_id=None, user_manager=None,
                                        thread_manager=None, question_manager=None,
                                        conversation_manager=None, daemon_id=daemon_id, scope=scope)
    with features.override(goals_in_conversation=True):
        private, public = build("private"), build("public")
    assert gb.CONVERSATION_HEAD in private.system_prompt and "Ears and studio" in private.system_prompt
    assert gb.CONVERSATION_HEAD not in public.system_prompt
    with features.override(goals_in_conversation=False):
        assert gb.CONVERSATION_HEAD not in build("private").system_prompt


def _loop_system(person, monkeypatch):
    import asyncio
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    monkeypatch.setattr(gb, "_read_goals", lambda d: [_goal()])
    seen = {}

    class Client:
        ledger = None

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["system"] = system
            return ModelReply("hi", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="hello", person=person,
        channel="discord", provider="anthropic", model="m", client=Client(), catalog={},
        workspace=Space(), run_router=lambda *a: None, working_toward=""))
    return str(seen["system"])


def test_the_loops_chat_carries_it_privately_with_the_lever(monkeypatch):
    with features.override(goals_in_conversation=True):
        assert gb.CONVERSATION_HEAD in _loop_system({"user_name": "Kohl", "daemon_id": "d"}, monkeypatch)
        assert gb.CONVERSATION_HEAD not in _loop_system({"user_name": "a stranger", "daemon_id": "d",
                                                         "scope": "public"}, monkeypatch)
    with features.override(goals_in_conversation=False):
        assert gb.CONVERSATION_HEAD not in _loop_system({"user_name": "Kohl", "daemon_id": "d"}, monkeypatch)
