"""A loading screen is waited through inside the tool, not handed to the daemon to puzzle over
(Eris, 2026-12-24: the load took a while and she spent turns on it)."""
import sys
from pathlib import Path

import pytest

from dwarf_fortress.connector import DFHack
from dwarf_fortress.session import LOADING_LINE, Session, loading, opening

FAKE = Path(__file__).resolve().parents[1] / "dwarf_fortress" / "fake_dfhack.py"


@pytest.fixture(autouse=True)
def fake_world(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "world.json"))


LOADING = {"focus": ["loadgame"], "screen": " 0 Loading world, please wait..."}
PLAYING = {"focus": ["dungeonmode/Default"], "screen": " 0 You stand in the road."}


def _session(tmp_path, frames):
    slept = []
    s = Session(daemon_id="test", df=DFHack([sys.executable, str(FAKE)]), data_dir=tmp_path,
                sleep=slept.append)
    seq = iter(frames)
    s.game.look = lambda: next(seq)
    return s, slept


def test_loading_screens_are_recognised_and_play_is_not():
    assert loading(LOADING)
    assert loading({"focus": ["new_region"], "screen": ""})
    assert loading({"focus": ["title/Default"], "screen": " 3 Saving..."})
    assert not loading(PLAYING)
    assert not loading({"focus": ["dungeonmode/Default"], "screen": " 2 You hear loading of crossbows"})
    assert not loading({"focus": ["title/Default"], "screen": " 4 Continue Playing  Start New Game"})


def test_look_waits_through_loading_without_a_turn(tmp_path):
    s, slept = _session(tmp_path, [LOADING, LOADING, LOADING, PLAYING])
    out = s.look({})
    assert "You stand in the road" in out["seen"]
    assert len(slept) == 3
    assert "waited 15s" in out["waited"]


def test_act_waits_too_and_play_needs_no_wait(tmp_path):
    s, slept = _session(tmp_path, [PLAYING])
    s.game.act = lambda a: {"ok": True}
    out = s.act({"action": "keys", "keys": ["A_MOVE_N"]})
    assert slept == [] and "waited" not in out


def test_a_long_load_gives_up_and_says_so(tmp_path, monkeypatch):
    import dwarf_fortress.session as sess
    monkeypatch.setattr(sess, "LOAD_WAIT_S", 6.0)
    s, slept = _session(tmp_path, [LOADING] * 10)
    out = s.look({})
    assert len(slept) == 2
    assert "still loading" in out["waited"]


def test_the_opening_says_the_tools_wait(tmp_path):
    assert LOADING_LINE in opening(tmp_path)


def test_with_dfs_hook_it_waits_on_the_hook_and_calls_nothing_in_df(tmp_path):
    looks = []
    frames = iter([LOADING, PLAYING])
    slept = []
    s = Session(daemon_id="test", df=DFHack([sys.executable, str(FAKE)]), data_dir=tmp_path,
                sleep=slept.append, clock=lambda: 1000.0)
    s.game.look = lambda: (looks.append(1), next(frames))[1]
    states = iter([{"known": True, "map": True, "at": 900},     # the check: hook installed (old map)
                   {"known": True, "map": True, "at": 900},     # still the old load: keep waiting
                   {"known": False, "map": False, "at": 0},
                   {"known": True, "map": True, "at": 1004}])   # loaded after we started
    s.df.map_state = lambda: next(states)
    out = s.look({})
    assert "You stand in the road" in out["seen"]
    assert len(looks) == 2          # one to see the loading screen, one after the hook said ready
    assert len(slept) == 2


def test_the_hook_file_beside_dfhack_run(tmp_path):
    run = tmp_path / "dfhack-run"
    run.write_text("")
    df = DFHack([str(run)])
    assert df.map_state() == {"known": False, "map": False, "at": 0}
    (tmp_path / "house-state.txt").write_text("map 1798141480\n")
    assert df.map_state() == {"known": True, "map": True, "at": 1798141480}
    (tmp_path / "house-state.txt").write_text("none 1798141999\n")
    assert df.map_state()["map"] is False
