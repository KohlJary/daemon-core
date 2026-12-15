"""Dwarf Fortress connector, turn loop and writeback (dwarf_fortress/), against
fake_dfhack.py: a stand-in dfhack-run with a tiny invented world. No DF, no model,
no real daemon's data: the daemon here is synthetic and its memory is a fake."""
import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest

import features
from dwarf_fortress import DFHack, DFHackError, Game, play, remember
from dwarf_fortress import connector as C
from dwarf_fortress.memory import document, past_runs
from dwarf_fortress.session import Session, available, opening

FAKE = Path(C.__file__).parent / "fake_dfhack.py"


@pytest.fixture
def df(tmp_path, monkeypatch):
    state = tmp_path / "world.json"
    monkeypatch.setenv("FAKE_DF_STATE", str(state))
    d = DFHack([sys.executable, str(FAKE)])
    d.state = state
    return d


def calls(df):
    return json.loads(df.state.read_text())["calls"]


class FakeCollection:
    def __init__(self):
        self.added = []

    def add(self, documents, metadatas, ids):
        self.added.append((documents, metadatas, ids))


class FakeMemory:
    def __init__(self):
        self.collection = FakeCollection()


# -- connector ---------------------------------------------------------------

def test_observe_reads_screen_and_situation(df):
    scr = df.screen()
    assert scr.focus == ["dungeonmode/Default"]
    assert "@" in scr.lines[2]
    sit = df.situation()
    assert sit["me"]["name"] == "Ruth Tallowmere" and sit["nearby"][0]["name"] == "Pell Ashcombe"


def test_only_bundled_scripts_run(df):
    with pytest.raises(ValueError):
        df._run("adamantine")   # a df-lab cheat; not a connector script
    for script in C.SCRIPTS:
        assert (C.LUA_DIR / f"{script}.lua").exists()


def test_keys_are_validated_before_the_game_sees_them(df):
    with pytest.raises(ValueError):
        df.press(["A_MOVE_N; os.execute('x')"])
    with pytest.raises(ValueError):
        df.press(["a_move_n"])
    with pytest.raises(ValueError):
        df.press(["A_SHORT_WAIT"] * (C.MAX_KEYS + 1))
    with pytest.raises(ValueError):
        df.press(["NOT_A_REAL_KEY"])   # the game says it has no such key
    assert all(c[0] != "key" or c[1:] == ["NOT_A_REAL_KEY"] for c in calls(df))


def test_click_bounds_and_labels(df):
    with pytest.raises(ValueError):
        df.click(-1, 3)
    with pytest.raises(ValueError):
        df.click_text("x" * (C.MAX_LABEL + 1))
    assert df.click_text("Greet") is False    # not in a conversation, so not on screen
    assert df.click(3, 4) == "clicked 3,4"


def test_game_not_running_is_an_error_not_a_crash(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "w.json"))
    monkeypatch.setenv("FAKE_DF_DOWN", "1")
    d = DFHack([sys.executable, str(FAKE)])
    with pytest.raises(DFHackError):
        d.screen()
    game = Game(d)
    assert "error" in game.look()
    assert "error" in game.act({"action": "keys", "keys": ["A_MOVE_N"]})
    assert game.run["errors"]


def test_timeout_is_reported():
    def slow(*a, **k):
        raise subprocess.TimeoutExpired(cmd="dfhack-run", timeout=1)
    with pytest.raises(DFHackError, match="timed out"):
        DFHack(["dfhack-run"], runner=slow).screen()


def test_from_env(monkeypatch, tmp_path):
    monkeypatch.delenv(C.ENV_DFHACK_RUN, raising=False)
    assert DFHack.from_env() is None
    monkeypatch.setenv(C.ENV_DFHACK_RUN, str(tmp_path / "missing"))
    assert DFHack.from_env() is None
    exe = tmp_path / "dfhack-run"
    exe.write_text("")
    monkeypatch.setenv(C.ENV_DFHACK_RUN, str(exe))
    assert DFHack.from_env().command == [str(exe)]


# -- the turn loop --------------------------------------------------------------

def test_walk_talk_and_the_log_is_kept_once_each(df):
    game = Game(df, daemon_id="testdaemon")
    game.look()
    r = game.act({"action": "walk_to", "target": "Pell", "why": "say hello"})
    assert r["arrived"] and r["steps"] > 0
    assert game.act({"action": "keys", "keys": ["A_TALK"]}) == {"sent": "OK"}
    assert game.act({"action": "click_text", "label": "Greet"}) == {"clicked": "Greet"}
    game.look()
    game.look()
    msgs = game.run["df_messages"]
    assert msgs.count("The trader Pell Ashcombe: Well met. The road east is quiet today.") == 1
    assert msgs[0] == "You have arrived at the waystation."
    assert game.run["adventurer"] == "Ruth Tallowmere"
    assert game.run["actions"][0]["why"] == "say hello"


def test_walk_stops_when_stuck(df, monkeypatch):
    game = Game(df)
    monkeypatch.setattr(df, "path_to", lambda name: ["A_MOVE_W", "A_MOVE_W", "A_MOVE_W"])
    r = game.act({"action": "walk_to", "target": "Pell"})   # (2,2) -> (1,2) then the wall
    assert r["error"] == "Something's in the way." and r["steps"] == 1


def test_unknown_action_and_limits(df, monkeypatch):
    game = Game(df)
    assert "error" in game.act({"action": "lua", "code": "df.global.world = nil"})
    assert "error" in game.act({"action": "walk_to", "target": "Nobody"})
    assert "error" in game.act({"action": "click"})
    monkeypatch.setattr("dwarf_fortress.game.MAX_ACTIONS", len(game.run["actions"]))
    assert "limit" in game.act({"action": "wait"})["error"]


def test_play_with_any_decide(df):
    """play() is the loop a non-vessel daemon (or a script) drives."""
    plan = iter([
        {"action": "walk_to", "target": "Pell"},
        {"action": "keys", "keys": ["A_TALK"]},
        {"action": "click_text", "label": "Ask about the road", "note": "Pell looked tired."},
        {"action": "stop", "summary": "I asked a trader about the road east."},
    ])
    seen = []

    async def decide(obs, run):
        seen.append(obs["focus"])
        return next(plan)

    run = asyncio.run(play(Game(df), decide, max_turns=10))
    assert seen[-1] == ["dungeonmode/Conversation"]
    assert run["summary"] == "I asked a trader about the road east."
    assert [n["text"] for n in run["notes"]] == ["Pell looked tired."]
    assert "The trader Pell Ashcombe: Nobody has come from the east in a week." in run["df_messages"]
    assert run["ended"]


# -- writeback -------------------------------------------------------------------

def test_remember_writes_a_receipt_and_one_memory(df, tmp_path):
    game = Game(df, daemon_id="testdaemon")
    game.look()
    game.act({"action": "walk_to", "target": "Pell"})
    game.note("The waystation was quiet.")
    game.look()
    mem = FakeMemory()
    kept = remember(game.end("Met a trader."), mem, base=tmp_path)
    assert kept["remembered"]
    receipt = json.loads(Path(kept["receipt"]).read_text())
    assert receipt["notes"][0]["text"] == "The waystation was quiet."
    (docs, metas, ids), = mem.collection.added
    assert metas[0]["type"] == "dwarf_fortress" and metas[0]["daemon_id"] == "testdaemon"
    assert ids == [f"df_{receipt['run_id']}"]
    text = docs[0]
    assert text.startswith("I played Dwarf Fortress in adventure mode as Ruth Tallowmere")
    assert "How it went, in my words: Met a trader." in text
    assert "- The waystation was quiet." in text
    assert "> You have arrived at the waystation." in text
    assert past_runs(base=tmp_path)[0]["summary"] == "Met a trader."
    assert "as Ruth Tallowmere: Met a trader." in opening(tmp_path)


def test_nothing_happened_means_no_memory(tmp_path):
    run = {"run_id": "r1", "started": "now", "actions": [], "notes": []}
    mem = FakeMemory()
    assert remember(run, mem, base=tmp_path)["remembered"] is False
    assert mem.collection.added == []


def test_memory_quotes_only_what_was_written():
    run = {"adventurer": "A", "game_dates": ["250-1-1"], "actions": [{}], "summary": None,
           "notes": [], "df_messages": [f"m{i}" for i in range(30)]}
    text = document(run)
    assert "m29" in text and "m17" not in text and "in my words" not in text


# -- the session's gate and tools ----------------------------------------------------

def test_off_by_default_in_every_profile(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_DWARF_FORTRESS", raising=False)
    for profile in ("", "fresh", "full", "quiet", "test"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("dwarf_fortress") is False, profile
        assert available() is False


def test_session_tools_without_a_game(monkeypatch):
    monkeypatch.delenv(C.ENV_DFHACK_RUN, raising=False)
    s = Session()
    assert "isn't reachable" in s.look({})["error"]
    assert s.finish("x", FakeMemory()) == {"remembered": False}


def test_session_tools(df, tmp_path):
    s = Session(daemon_id="testdaemon", df=df, data_dir=tmp_path)
    assert set(s.tools()) == {"df_look", "df_act", "df_note"}
    assert "Ruth Tallowmere" in s.look({})["seen"]
    out = s.act({"action": "walk_to", "target": "Pell"})
    assert out["result"]["arrived"] and "FOCUS" in out["now"]
    assert s.note({"text": "Found the trader."}) == {"noted": True}
    mem = FakeMemory()
    assert s.finish("Walked to a trader.", mem)["remembered"]
