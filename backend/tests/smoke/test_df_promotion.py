"""
Smoke: one Dwarf Fortress promotion (lever df_promotion) with the fake LLM and fake_dfhack.py.

An adventurer talks to the fake world's trader through the connector, the trader is promoted
for one visit (record from the fake DF, two lines answered on the fake local model, one
emotion judged and written back through add_thought.lua), and the trader's own line in the game
changes. The trader and the world are invented (fake_dfhack.py); no daemon is involved.
"""
import json
import sys
from pathlib import Path

import config
from dwarf_fortress import DFHack, Game
from dwarf_fortress import connector as C
from dwarf_fortress import promote as P


def test_df_promotion_visit_writes_one_emotion_back(fake_llm, levers, monkeypatch, tmp_path):
    state = tmp_path / "world.json"
    monkeypatch.setenv("FAKE_DF_STATE", str(state))
    monkeypatch.setattr(config, "OLLAMA_ENABLED", True)
    cmd = [sys.executable, str(Path(C.__file__).parent / "fake_dfhack.py")]
    game = Game(DFHack(cmd), daemon_id="synthetic-test-daemon")
    game.look()
    game.act({"action": "walk_to", "target": "Pell"})
    game.act({"action": "keys", "keys": ["A_TALK"]})
    game.act({"action": "click_text", "label": "Ask how listener is feeling"})

    fake_llm.queue_text("Tam is my brother. The Ash League holds him.")
    fake_llm.queue_text("If you see him, tell him the waystation is still here.")
    fake_llm.queue_json({"emotion": "HOPE", "strength": 60, "why": "an offer of help"})
    fake_llm.queue_text("Ruth said she would ask after Tam.")
    with levers(df_promotion=True):
        out = P.visit(P.Promoter(cmd), 41, ["Who is Tam?", "I could look for him."], base=tmp_path)
    game.act({"action": "click_text", "label": "Ask how listener is feeling"})
    game.look()

    assert len(out["turns"]) == 2 and all(t["unsupported"] == [] for t in out["turns"])
    assert out["written"] == {"written": True, "unit_id": 41, "emotion": "HOPE", "because": "Talked",
                              "strength": 60, "year": 250}
    assert {c.source for c in fake_llm.calls} == {"ollama"}          # local only, nothing paid
    calls = [c[0] for c in json.loads(state.read_text())["calls"]]
    assert set(calls) <= C.SCRIPTS | P.SCRIPTS and calls.count("add_thought") == 1
    assert (tmp_path / "dwarf_fortress" / "promoted" / "41.json").exists()
    assert [m for m in game.run["df_messages"] if m.startswith("The trader")][-2:] == [
        "The trader Pell Ashcombe: Everything's alright.",
        "The trader Pell Ashcombe: I talked to somebody.  I am hopeful."]
