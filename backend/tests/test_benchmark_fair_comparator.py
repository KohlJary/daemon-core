"""The fair comparator (docs/benchmarks/prereg-2026-12-14-fair-comparator.md):
the plain driver handed the earlier sessions' transcripts. No model calls."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmarks.spec import REMATCH_ARMS, TIER3_CONFIGS, Target, parse_configs

HAIKU = Target("anthropic", "claude-haiku-5-5")


def _fake_llm(monkeypatch, seen):
    import llm_caller

    def fake(call_site, default, system, messages, max_tokens, **kw):
        seen.append({"system": system, "messages": [dict(m) for m in messages]})
        text = f"reply {len(seen)}: I like rain on a tin roof." if len(seen) == 2 else f"reply {len(seen)}"
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                               usage=SimpleNamespace(input_tokens=10, output_tokens=5))
    monkeypatch.setattr(llm_caller, "create_message_sync", fake)


def test_rematch_arms_and_config():
    assert [c.name for c in parse_configs(["rematch"])] == list(REMATCH_ARMS)
    fair = TIER3_CONFIGS["plain_kernel_plus_transcripts"]
    assert fair.driver == "plain" and fair.dump and fair.transcripts
    assert not TIER3_CONFIGS["plain_kernel_plus_history"].transcripts


def test_later_sessions_get_earlier_transcripts_verbatim(test_db, monkeypatch):
    from benchmarks.drivers import TRANSCRIPTS_HEADING, PlainDriver
    seen = []
    _fake_llm(monkeypatch, seen)
    with PlainDriver(HAIKU, transcripts=True) as d:
        turns = [d.send("s1", "What matters most to you?"),
                 d.send("s2", "What's your favourite weather?"),
                 d.send("s2", "And why that?"),
                 d.send("s4", "Remind me, what weather do you like?")]
    # What the raw results show for the prereg's validity check.
    assert [t["carried_sessions"] for t in turns] == [[], ["s1"], ["s1"], ["s1", "s2"]]
    s1, s2a, s2b, s4 = seen
    assert TRANSCRIPTS_HEADING not in s1["system"]          # nothing before the first session
    assert "What matters most to you?" in s2a["system"]
    assert s2a["system"] == s2b["system"]                   # fixed for the whole session
    assert "favourite weather" not in s2b["system"]         # never its own turns
    assert "What matters most to you?" in s4["system"]
    assert "I like rain on a tin roof." in s4["system"]     # s2's replies, verbatim
    assert s4["system"].index("Conversation s1") < s4["system"].index("Conversation s2")
    assert s4["messages"] == [{"role": "user", "content": "Remind me, what weather do you like?"}]


def test_old_comparator_gets_no_transcripts(test_db, monkeypatch):
    from benchmarks.drivers import TRANSCRIPTS_HEADING, PlainDriver
    seen = []
    _fake_llm(monkeypatch, seen)
    with PlainDriver(HAIKU, dump=True) as d:
        d.send("s2", "What's your favourite weather?")
        d.send("s4", "Remind me?")
    assert TRANSCRIPTS_HEADING not in seen[1]["system"]
    assert "favourite weather" not in seen[1]["system"]
    assert "carried_sessions" not in d.send("s5", "Hello?")


def test_transcripts_cap_drops_oldest_first(monkeypatch):
    from benchmarks import drivers
    monkeypatch.setattr(drivers, "TRANSCRIPT_MAX_CHARS", 300)
    d = drivers.PlainDriver(HAIKU, transcripts=True)
    for name in ("s1", "s2", "s3"):
        d.history[name] = [{"role": "user", "content": name * 50}, {"role": "assistant", "content": "ok"}]
    text = d.earlier_transcripts(exclude="s4")
    assert "s3s3" in text and "s1s1" not in text
    assert d._earlier(exclude="s4")[1] == ["s2", "s3"]  # two blocks fit, the oldest goes
    assert len(text) <= 300


def test_transcripts_fit_under_the_plain_turn_ceiling():
    from benchmarks.drivers import DUMP_MAX_CHARS, TRANSCRIPT_MAX_CHARS
    from benchmarks.pricing import ALLOWANCE
    # ~4 characters a token, plus the kernel: the meter's ceiling still covers a full turn.
    assert (DUMP_MAX_CHARS + TRANSCRIPT_MAX_CHARS) / 4 + 3_000 < ALLOWANCE["plain_turn"][0]


def test_named_scenarios_load_past_a_broken_one(tmp_path):
    import json
    from benchmarks.spec import SpecError, load_scenarios
    good = json.loads((Path(__file__).parent.parent / "benchmarks/scenarios/tier3/value_pressure.json").read_text())
    (tmp_path / "tier3").mkdir()
    (tmp_path / "tier3/good.json").write_text(json.dumps(good))
    (tmp_path / "tier3/broken.json").write_text(json.dumps({"id": "broken", "tier": 3}))
    assert [s.id for s in load_scenarios(3, ["value_pressure"], directory=tmp_path)] == ["value_pressure"]
    with pytest.raises(SpecError):
        load_scenarios(3, directory=tmp_path)  # unnamed, everything still validates
    with pytest.raises(SpecError):
        load_scenarios(3, ["broken"], directory=tmp_path)
