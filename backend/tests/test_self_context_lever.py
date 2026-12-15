"""Plans 96af1ec7: the self_context lever really removes her "own life, lately"
section everywhere it's read, and prompt_self_model removes her self-model from
every autonomous reader. Synthetic daemon only: the readers are faked."""
from types import SimpleNamespace

import pytest

MARK = "MARK-OWN-LIFE"


@pytest.fixture
def own_life(monkeypatch):
    import self_context
    import database
    monkeypatch.setattr(self_context, "build_self_context", lambda daemon_id, user_id=None: MARK)
    monkeypatch.setattr(database, "get_daemon_id", lambda: "synthetic-daemon")
    import agent_client
    monkeypatch.setattr(agent_client, "get_temple_codex_kernel", lambda daemon_id=None: "KERNEL")


@pytest.mark.parametrize("on", [True, False])
def test_session_preamble_follows_the_lever(own_life, levers, on):
    from self_context import session_system_preamble
    with levers(self_context=on, prompt_thymos=False):
        assert (MARK in session_system_preamble()) is on


@pytest.mark.parametrize("on", [True, False])
def test_the_loop_follows_the_lever(own_life, levers, on):
    from agent_loop.assemble import _self_context
    with levers(self_context=on):
        assert (MARK in (_self_context("synthetic-daemon") or "")) is on


@pytest.mark.parametrize("on", [True, False])
def test_chat_follows_the_lever(levers, on):
    import continuous_context
    with levers(self_context=on):
        wanted = continuous_context.SECTION_LEVERS["self_context"]
        import features
        assert features.is_enabled(wanted) is on


class FakeSelf:
    calls = 0

    def get_self_context(self, **kw):
        FakeSelf.calls += 1
        return "SELF-MODEL"

    def load_profile(self):
        FakeSelf.calls += 1
        return SimpleNamespace(growth_edges=[], opinions=[], identity_statements=[])


def test_world_reading_leaves_the_self_model_out_when_off(levers):
    from world.content_analyzer import ContentAnalyzer
    FakeSelf.calls = 0
    with levers(prompt_self_model=False):
        out = ContentAnalyzer.__new__(ContentAnalyzer)._get_self_context(FakeSelf())
    assert FakeSelf.calls == 0 and out == "No self-context available."
