"""Game notes: private stays private, the daemon's sharing choice is honoured, the live feed
shows a private note as a flag only (2026-12-24)."""
import json

from dwarf_fortress.connector import DFHack
from dwarf_fortress.session import Session
from games import sharing
from games.feed import Feed

import sys
from pathlib import Path

FAKE = Path(__file__).resolve().parents[1] / "dwarf_fortress" / "fake_dfhack.py"


import pytest


@pytest.fixture(autouse=True)
def fake_world(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "world.json"))
    monkeypatch.delenv("GAME_NOTES_SHAREABLE", raising=False)


def _session(tmp_path, choice=None):
    if choice:
        sharing.set_choice(choice, tmp_path)
    df = DFHack([sys.executable, str(FAKE)])
    feed_path = tmp_path / "feed.json"
    s = Session(daemon_id="test", df=df, data_dir=tmp_path,
                feed=Feed(feed_path, game="dwarf_fortress", daemon="test", choice=sharing.get(tmp_path)))
    return s, feed_path


def _feed(p):
    return json.loads(p.read_text())


SECRET = "only for me: the baron frightens me"


def test_the_default_is_ask_and_she_is_told(tmp_path, monkeypatch):
    monkeypatch.delenv("GAME_NOTES_SHAREABLE", raising=False)
    assert sharing.get(tmp_path) == "ask"
    s, _ = _session(tmp_path)
    assert "df_share" in s.tools()
    assert "asked yes or no" in sharing.opening_line(s.sharing)


def test_a_private_note_is_a_flag_in_the_feed_and_the_receipt(tmp_path):
    s, feed = _session(tmp_path, "yes")
    s.look({})
    s.act({"action": "wait", "turns": 1, "why": "listen"})
    s.note({"text": "Met a baron in the hall."})
    s.note({"text": SECRET, "private": True})
    raw = feed.read_text()
    assert SECRET not in raw
    notes = [e for e in _feed(feed)["events"] if e["kind"] == "note"]
    assert notes[0]["text"] == "Met a baron in the hall." and notes[0]["private"] is False
    assert notes[1] == {"at": notes[1]["at"], "kind": "note", "private": True}
    kinds = [e["kind"] for e in _feed(feed)["events"]]
    assert kinds[:2] == ["look", "act"]
    run = s.game.end("a good day")
    run["sharing"] = s.sharing
    out = sharing.shareable_run(run)
    assert SECRET not in json.dumps(out)
    assert out["summary"] == "a good day"
    # Her own memory keeps it.
    assert any(n["text"] == SECRET and n["private"] for n in s.game.run["notes"])


def test_ask_shares_nothing_until_her_yes(tmp_path):
    s, feed = _session(tmp_path)
    s.note({"text": "The river was loud."})
    note = [e for e in _feed(feed)["events"] if e["kind"] == "note"][0]
    assert note["pending_yes"] is True          # on Kohl's local page only, marked as such
    run = dict(s.game.run, sharing="ask", summary="mine")
    assert "text" not in sharing.shareable_run(run)["notes"][0]
    assert sharing.shareable_run(run).get("summary") is None
    assert s.share({"answer": "yes"}) == {"recorded": "yes"}
    run = dict(s.game.run, sharing="ask", summary="mine")
    assert sharing.shareable_run(run)["notes"][0]["text"] == "The river was loud."


def test_no_means_no_words_leave(tmp_path):
    s, feed = _session(tmp_path, "no")
    s.note({"text": "Not for anyone."})
    assert "Not for anyone." not in feed.read_text()
    assert "df_share" not in s.tools()
    run = dict(s.game.run, sharing="no", summary="private day", share_ok=True)
    assert "Not for anyone." not in json.dumps(sharing.shareable_run(run))


def test_no_feed_path_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("GAME_FEED_PATH", raising=False)
    f = Feed.from_env(game="dwarf_fortress", daemon="test", choice="yes")
    f.note({"text": "x"})
    assert f.path is None


def test_her_stated_choice_from_config_and_her_own_setting_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("GAME_NOTES_SHAREABLE", "yes")
    assert sharing.get(tmp_path) == "yes"
    sharing.set_choice("no", tmp_path)
    assert sharing.get(tmp_path) == "no"
    monkeypatch.setenv("GAME_NOTES_SHAREABLE", "maybe")
    assert sharing.get(tmp_path / "elsewhere") == "ask"
