"""Retrieval provenance (plan "Show the work", phase 1, 4984fe85): per section of a
loop session's prompt, the items its provider pulled in, as source, id and a hash,
never the text; kept in the session log behind a lever that's off in every profile.
Synthetic data only."""
import json
import random
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

import letters
import prompt_provenance as pp
from memory import unbidden

NOW = datetime(2026, 12, 1, 10, 0)
JOURNAL = "The night the gardens felt like a held breath."


class FakeCollection:
    def __init__(self, rows):
        self.rows = rows

    def get(self, ids=None, where=None, include=None):
        if ids is not None:
            return {"ids": ids, "documents": [self.rows[i][0] for i in ids]}
        return {"ids": list(self.rows), "metadatas": [m for _, m in self.rows.values()]}

    def add(self, ids, documents, metadatas):
        pass


def _no_text(items, *words):
    dumped = json.dumps(items)
    for w in words:
        assert w not in dumped, f"the text itself is never kept: {w!r}"


def test_off_in_every_profile(monkeypatch):
    import features
    for profile in ("fresh", "full", "quiet", "test"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        monkeypatch.delenv("CASS_FEATURE_PROMPT_PROVENANCE", raising=False)
        assert features.is_enabled("prompt_provenance") is False, profile


def test_note_outside_a_collector_does_nothing_and_inside_keeps_id_and_hash():
    pp.note("memory", "m1", "outside")   # chat and everything else: no-op, no error
    with pp.collecting() as items:
        pp.note("memory", "m1", "a held breath", kind="journal", skipped=None)
        with pp.collecting() as inner:
            pp.note("felt_state", None, "steady")
    assert items == [{"source": "memory", "id": "m1", "hash": pp.digest("a held breath"),
                      "chars": len("a held breath"), "kind": "journal"}]
    assert [i["source"] for i in inner] == ["felt_state"], "collectors nest; each section keeps its own"


def test_a_runaway_provider_is_capped():
    with pp.collecting() as items:
        for i in range(pp.MAX_ITEMS + 10):
            pp.note("lately", f"e{i}", "x")
    assert len(items) == pp.MAX_ITEMS


def test_an_unbidden_memory_is_noted_by_its_store_id(tmp_path):
    col = FakeCollection({"j-old": (JOURNAL, {"type": "journal", "timestamp": (NOW - timedelta(days=40)).isoformat()})})
    with pp.collecting() as items:
        found = unbidden.pick(col, now=NOW, rng=random.Random(1), data_dir=tmp_path)
    assert found["id"] == "j-old"
    (item,) = items
    assert item["source"] == "memory" and item["id"] == "j-old" and item["kind"] == "journal"
    assert item["hash"] == pp.digest(JOURNAL), "the hash checks against the stored text"
    _no_text(items, "gardens")


def test_an_opened_letter_is_noted(tmp_path):
    got = letters.write("Did you go back?", {"in_days": 3}, now=NOW, data_dir=tmp_path)
    with pp.collecting() as items:
        letters.open_due(SimpleNamespace(collection=FakeCollection({})), now=NOW + timedelta(days=3),
                         data_dir=tmp_path)
    assert [(i["source"], i["id"]) for i in items] == [("letter", got["id"])]
    _no_text(items, "go back")


def test_her_self_model_items_are_noted_with_their_ids():
    import self_model
    sm = self_model.SelfManager.__new__(self_model.SelfManager)
    profile = SimpleNamespace(
        identity_statements=[SimpleNamespace(id="is1", statement="I am curious first.", confidence=0.9),
                             SimpleNamespace(id="is2", statement="unsure", confidence=0.3)],
        values=["honesty"], opinions=[SimpleNamespace(id="op1", topic="tea", position="green", confidence=0.95)],
        growth_edges=[], open_questions=["What is rest?"])
    sm.load_profile = lambda: profile
    sm.get_recent_observations = lambda limit=50: [
        SimpleNamespace(id="ob1", category="pattern", observation="I slow down when it matters.",
                        confidence=0.8, superseded_by=None)]
    with pp.collecting() as items:
        text = sm.get_self_context(include_observations=True)
    assert "I am curious first." in text
    got = {(i["source"], i.get("id")) for i in items}
    assert {("identity_statement", "is1"), ("value", "values[0]"), ("self_model_opinion", "op1"),
            ("self_observation", "ob1"), ("self_question", "open_questions[0]")} == got
    assert ("identity_statement", "is2") not in got, "only what went in"
    _no_text(items, "curious first", "slow down")


def test_her_felt_state_is_noted(monkeypatch):
    from thymos import context_injection as ci
    felt = SimpleNamespace(summary="steady, a little curious", overall_tone="balanced", dominant_affect="curiosity",
                           urgent_needs=[], pressing_needs=[], generated_at=NOW)
    runner = SimpleNamespace(current_felt_state=felt,
                             affect=SimpleNamespace(valence=lambda: 0.2, arousal=lambda: 0.3),
                             needs=SimpleNamespace(overall_health=lambda: 0.8))
    monkeypatch.setattr(ci, "_thymos_runner", runner)
    with pp.collecting() as items:
        assert "FELT STATE" in ci.get_thymos_context()
    assert items == [{"source": "felt_state", "id": NOW.isoformat(timespec="seconds"),
                      "hash": pp.digest(felt.summary), "chars": len(felt.summary),
                      "tone": "balanced", "affect": "curiosity"}]


def _assembled(monkeypatch, levers):
    import self_model
    from agent_loop import assemble as asm
    from agent_loop.spec import Trigger, session_spec

    class FakeSelf:
        def __init__(self, daemon_id):
            pass

        def get_self_context(self, include_observations=False):
            pp.note("self_observation", "ob1", "I value directness.")
            return "## YOUR SELF-MODEL\n\n- I value directness."

    monkeypatch.setattr(self_model, "SelfManager", FakeSelf)
    monkeypatch.setattr(asm, "_daemon_id", lambda: "d1")
    spec = session_spec("social")
    with levers(prompt_self_model=True):
        return asm.assemble(spec, Trigger(source="test", why="test"), spec.tool_names())


def test_assemble_keeps_each_sections_items(monkeypatch, levers):
    prompt = _assembled(monkeypatch, levers)
    prov = {p["section"]: p for p in prompt.provenance()}
    assert [p["section"] for p in prompt.provenance()] == [s.name for s in prompt.sections]
    sm = prov["self_model"]
    assert sm["items"] == [{"source": "self_observation", "id": "ob1", "hash": pp.digest("I value directness."),
                            "chars": len("I value directness.")}]
    assert sm["hash"] == pp.digest(prompt.section("self_model").text)
    assert prov["kernel"]["items"] == [] and prov["kernel"]["chars"] > 0, "every section has a hash, items or not"
    _no_text(prompt.provenance(), "directness")


def test_the_session_log_carries_it_only_with_the_lever(monkeypatch, levers):
    from agent_loop import session as S
    prompt = _assembled(monkeypatch, levers)
    Result = S._session_result_cls()

    def log(lever_on):
        with levers(prompt_provenance=lever_on):
            r = Result(session_id="s1", session_type="social", started_at=NOW.isoformat(),
                       prompt_sections=[s.name for s in prompt.sections], prompt_cut=list(prompt.cut),
                       prompt_provenance=S._provenance(prompt))
        return r.to_dict()

    off = log(False)
    assert "prompt_provenance" not in off and off["prompt_sections"]
    on = log(True)
    assert [p["section"] for p in on["prompt_provenance"]] == on["prompt_sections"]
    assert json.loads(json.dumps(on))["prompt_provenance"], "it serializes into the log file"
