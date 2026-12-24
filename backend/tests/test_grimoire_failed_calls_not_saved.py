"""A failed or refused spell model call is not saved as her own data.

Grimoire GENERATE and REFLECT used to return the text "[Error generating: ...]"
or "[Error reflecting: ...]" when the call failed, was refused by STOP or the
hourly limit, or had no model. Spells passed that text on, and the audit
(2026-12-24) found it stored as her observations, her journal and an outreach
draft, and used as the style of a music piece.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest

import grimoire.agent as agent_mod
from grimoire.agent import GrimoireAgentClient
from grimoire.context import (
    AgentInterface,
    RuntimeServices,
    SchedulerInterface,
    StorageInterface,
    ThymosInterface,
)
from grimoire.parser import Parser
from grimoire.runtime import Spellcaster

SPELLS = Path(__file__).resolve().parent.parent / "spells"
LIMIT_REFUSAL = "autonomy: spell:research_synthesis reached 2 calls this hour; llm grimoire.generate not done"


def _client(monkeypatch, *, success=True, content="", error=None, raises=None):
    async def fake_call_llm(**kw):
        if raises is not None:
            raise raises
        return SimpleNamespace(success=success, content=content, error=error)

    monkeypatch.setattr(agent_mod, "call_llm", fake_call_llm)
    client = GrimoireAgentClient.__new__(GrimoireAgentClient)
    client.daemon_id = "test"
    return client


class TestAgentFailureIsNotText:
    @pytest.mark.parametrize("error", ["ProviderHTTPError: Ollama HTTP 500", LIMIT_REFUSAL])
    async def test_failed_generate_returns_nothing(self, monkeypatch, error):
        client = _client(monkeypatch, success=False, error=error)
        assert await client.generate("name a topic", {}) == ""

    async def test_generate_exception_returns_nothing(self, monkeypatch):
        client = _client(monkeypatch, raises=RuntimeError("boom"))
        assert await client.generate("name a topic", {}) == ""

    async def test_failed_reflect_returns_nothing(self, monkeypatch):
        client = _client(monkeypatch, success=False, error=LIMIT_REFUSAL)
        assert await client.reflect("how did it go", {}, "OBSERVATION") == ""

    async def test_reflect_exception_returns_nothing(self, monkeypatch):
        client = _client(monkeypatch, raises=RuntimeError("boom"))
        assert await client.reflect("how did it go", {}, "JOURNAL") == ""

    async def test_successful_calls_still_return_their_text(self, monkeypatch):
        client = _client(monkeypatch, success=True, content="  tidal locking  ")
        assert await client.generate("name a topic", {}) == "tidal locking"
        assert await client.reflect("how did it go", {}) == "tidal locking"


async def _run_spell(name, *, agent, answers=None, rates=None, affects=None):
    """Cast a real spell file with a scripted agent; collect tasks, saves and deltas."""
    answers = list(answers or [])
    rates = list(rates or [])
    tasks, observations, journals, deltas = [], [], [], []

    async def ask(question, context):
        return answers.pop(0) if answers else (False, "")

    async def choose(prompt, options, context):
        return (options[0][0] if options else ""), ""

    async def rate(prompt, context):
        return (rates.pop(0) if rates else 0.5), "because"

    async def generate(prompt, context):
        return await agent.generate(prompt, context)

    async def reflect(prompt, context, save_as):
        return await agent.reflect(prompt, context, save_as)

    async def execute_task(action, params, await_completion):
        tasks.append((action, dict(params)))
        return {"success": True, "data": {}}

    async def emit_event(event_type, data):
        return None

    async def save_observation(text, category, source_type):
        observations.append((category, text))
        return "obs"

    async def save_journal(date, content):
        journals.append(content)
        return "journal"

    thymos = ThymosInterface(
        get_affect=lambda name: (affects or {}).get(name, 0.5),
        get_need=lambda name: 0.3,
        get_all_affects=lambda: {},
        get_all_needs=lambda: {},
        apply_affect_delta=lambda d: deltas.append(("affect", dict(d))),
        apply_need_delta=lambda d: deltas.append(("need", dict(d))),
        execute_care_action=_noop_async,
        reset_affects=lambda: None,
        reset_needs=lambda: None,
        reset_affect=lambda name: None,
        reset_need=lambda name: None,
        get_care_action_for_need=lambda need: None,
    )
    services = RuntimeServices(
        thymos=thymos,
        scheduler=SchedulerInterface(execute_task=execute_task, emit_event=emit_event),
        agent=AgentInterface(ask=ask, choose=choose, rate=rate, generate=generate, reflect=reflect),
        storage=StorageInterface(save_observation=save_observation, save_journal=save_journal),
    )
    spell = Parser((SPELLS / name).read_text()).parse()
    result = await Spellcaster(services).cast(spell, shadow_mode=False, trace=True)
    return SimpleNamespace(result=result, tasks=tasks, observations=observations,
                           journals=journals, deltas=deltas)


async def _noop_async(*a, **k):
    return None


def _texts(run):
    out = [t for _, t in run.observations] + list(run.journals)
    for _, params in run.tasks:
        out += [str(v) for v in params.values()]
    return out


class _FailingAgent:
    async def generate(self, prompt, context):
        return await GrimoireAgentClient.generate(self, prompt, context)

    async def reflect(self, prompt, context, save_as=None):
        return await GrimoireAgentClient.reflect(self, prompt, context, save_as)


def _failing_agent(monkeypatch):
    async def fake_call_llm(**kw):
        return SimpleNamespace(success=False, content="", error=LIMIT_REFUSAL)

    monkeypatch.setattr(agent_mod, "call_llm", fake_call_llm)
    agent = _FailingAgent()
    agent.daemon_id = "test"
    return agent


class TestSpellsKeepNothingFromAFailedCall:
    async def test_research_synthesis_low_value_session(self, monkeypatch):
        run = await _run_spell("research_synthesis.spell", agent=_failing_agent(monkeypatch),
                               rates=[0.2])
        assert not any("Error" in t for t in _texts(run)), _texts(run)
        # The focus task gets nothing, which it rejects, so the previous focus stays.
        focus = [params for action, params in run.tasks if action == "self.set_research_focus"]
        assert all(not p.get("topic") for p in focus), focus
        assert run.observations == [] and run.journals == []

    async def test_research_synthesis_high_value_session(self, monkeypatch):
        run = await _run_spell("research_synthesis.spell", agent=_failing_agent(monkeypatch),
                               rates=[0.9])
        assert not any("Error" in t for t in _texts(run)), _texts(run)
        for action, params in run.tasks:
            if action in ("self.add_observation", "wiki.create_note", "self.set_research_focus"):
                assert not (params.get("content") or params.get("title") or params.get("topic")), params

    async def test_value_reflection_journal(self, monkeypatch):
        run = await _run_spell("value_reflection.spell", agent=_failing_agent(monkeypatch))
        assert run.journals == []
        # The spell still runs to the end, so its deltas are the same as before.
        assert run.result["status"] == "success"
        assert ("need", {"value_coherence": 0.25}) in run.deltas

    async def test_social_care_outreach_draft(self, monkeypatch):
        run = await _run_spell("social_care.spell", agent=_failing_agent(monkeypatch))
        assert not any("Error" in t for t in _texts(run)), _texts(run)
        for action, params in run.tasks:
            if action == "outreach.draft":
                assert not params.get("content"), params

    async def test_creative_care_music_style(self, monkeypatch):
        import random
        monkeypatch.setattr(random, "random", lambda: 0.0)  # take the music branch
        run = await _run_spell("creative_care.spell", agent=_failing_agent(monkeypatch),
                               affects={"playfulness": 0.8})
        assert [t for t in run.tasks if t[0] == "creative.compose_music"], run.tasks
        for action, params in run.tasks:
            if action == "creative.compose_music":
                assert not params.get("prompt"), params
