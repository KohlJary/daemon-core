"""term_game sessions: a game through a backend, senses narrated, notes through games.sharing,
the run kept as the daemon's own memory. Against fake_game.py in a real pty (NetHack-shaped),
stub backends, and a stand-in arcade; no real game, no model, no real daemon's data."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from games.arcade import ArcadeClient
from games.feed import Feed
from term_game import keys as K
from term_game import session as TS
from term_game.backend import ArcadeBackend, GameError, LocalBackend
from term_game.memory import past_runs
from term_game.pty import Screen

FAKE = Path(TS.__file__).resolve().parent / "fake_game.py"


class FakeCollection:
    def __init__(self):
        self.added = []

    def add(self, documents, metadatas, ids):
        self.added.append((documents, metadatas, ids))


class FakeMemory:
    def __init__(self):
        self.collection = FakeCollection()


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for var in ("ARCADE_URL", "ARCADE_TOKEN", "ARCADE_TOKEN_FILE", "GAME_FEED_PATH", "GAME_NOTES_SHAREABLE"):
        monkeypatch.delenv(var, raising=False)
    TS._reachable_cache.update(at=0.0, ok=False, key=None)


def make(tmp_path, choice=None, backend=None):
    if choice:
        from games import sharing
        sharing.set_choice(choice, tmp_path)
    feed = Feed(tmp_path / "feed.json", game="term_game", daemon="test-daemon",
                choice=choice or "ask")
    backend = backend or LocalBackend({"nethack": lambda p: [sys.executable, str(FAKE), p]}, settle=3.0)
    return TS.Session(daemon_id="test-daemon", backend=backend, data_dir=tmp_path, feed=feed, player="Tester")


def feed_events(tmp_path):
    return json.loads((tmp_path / "feed.json").read_text())["events"]


def test_the_first_look_names_the_game_then_the_senses_narrate(tmp_path):
    s = make(tmp_path)
    try:
        assert "Which game? Here now: nethack" in s.look({})["error"]
        out = s.look({"game": "nethack"})
        assert out["game"] == "nethack"
        assert 'The game says: "Welcome to the fake dungeon."' in out["changed"]
        assert " 6   |...@" in out["screen"]
        assert s.feed.state["game"] == "nethack"
        assert s.look({})["changed"] == "Nothing new."   # only what changed since my last look
    finally:
        s.backend.end()


def test_acts_press_keys_and_a_monster_comes_into_view_only_when_drawn(tmp_path):
    s = make(tmp_path)
    try:
        s.look({"game": "nethack"})
        first = s.act({"keys": "l", "why": "east"})
        assert first["triggers"] == [] and "T" not in first["changed"]
        s.act({"keys": ["l"]})
        out = s.act({"keys": ["l"]})
        assert out["triggers"] == ["monster:T"]
        assert out["changed"].startswith("A T comes into view, east, 5 squares away.")
        # nothing out of view leaked into what the feed showed before it was drawn
        acts = [e for e in feed_events(tmp_path) if e["kind"] == "act"]
        assert "comes into view" not in acts[0]["seen"] and acts[0]["action"] == {"keys": ["l"], "why": "east"}
        assert [a["keys"] for a in s.run["actions"]] == [["l"], ["l"], ["l"]]
    finally:
        s.backend.end()


@pytest.mark.parametrize("keys", ["l" * 31, ["\x03"], ["Enter2"], [], None])
def test_keys_are_checked_before_anything_is_sent(tmp_path, keys):
    s = make(tmp_path)
    try:
        s.look({"game": "nethack"})
        assert "error" in s.act({"keys": keys})
        assert s.run["actions"] == []
    finally:
        s.backend.end()


def test_no_act_before_a_game(tmp_path):
    assert "game_look" in make(tmp_path).act({"keys": "l"})["error"]


def test_private_notes_are_a_flag_on_the_feed_and_hers_in_memory(tmp_path):
    s = make(tmp_path, choice="yes")
    try:
        s.look({"game": "nethack"})
        s.act({"keys": "l"})
        assert s.note({"text": "the troll scares me", "private": True}) == {"noted": True, "private": True}
        s.note({"text": "east corridor"})
        notes = [e for e in feed_events(tmp_path) if e["kind"] == "note"]
        assert notes[0] == {**notes[0], "private": True} and "text" not in notes[0]
        assert notes[1]["text"] == "east corridor"
        mem = FakeMemory()
        kept = s.finish("Walked east.", mem)
    finally:
        s.backend.end()
    doc = mem.collection.added[0][0][0]
    assert "- the troll scares me" in doc            # her own memory keeps her private words
    assert "It ended: I saved and left" in doc
    assert mem.collection.added[0][1][0]["type"] == "term_game"
    receipt = json.loads(Path(kept["receipt"]).read_text())
    assert receipt["closed"]["was_running"] is True   # ended by the session: saved on hangup


def test_the_next_opening_says_how_the_last_run_ended(tmp_path):
    s = make(tmp_path)
    s.look({"game": "nethack"})
    out = s.act({"keys": "q"})
    assert "The game is over." in out["changed"]
    s.finish("I quit on purpose.", FakeMemory())
    runs = past_runs(3, tmp_path)
    assert runs[0]["ending"] == "the game ended" and runs[0]["game"] == "nethack"
    text = TS.opening(tmp_path, ["nethack"])
    assert "NetHack: I quit on purpose. How it ended: the game ended." in text
    assert "Goodbye Fakeplayer" in text            # the game's last words, quoted
    assert "Here now: nethack (NetHack:" in text and "S, then y" in text


class StubBackend:
    """A game that shows one screen per step, for endings the fake game doesn't have."""

    def __init__(self, screens, games=("nethack",)):
        self.screens, self._games, self.sent, self.ended = list(screens), list(games), [], False
        self.alive = True

    def games(self):
        return self._games

    def _next(self):
        return self.screens.pop(0) if len(self.screens) > 1 else self.screens[0]

    def start(self, game, player):
        return self._next()

    def screen(self):
        return self.screens[0]

    def send(self, keys):
        self.sent.append(keys)
        return self._next()

    def end(self):
        self.ended = True
        return {"ended": True}


def _scr(top, status="Dlvl:1 $:0 HP:5(20) Pw:4(4) AC:6 Xp:1/0 T:1"):
    lines = [""] * 24
    lines[0], lines[23] = top, status
    return Screen(lines, (0, 0))


def test_a_death_is_remembered_as_one(tmp_path):
    b = StubBackend([_scr("You hit the jackal."), _scr("You die...--More--")])
    s = make(tmp_path, backend=b)
    s.look({"game": "nethack"})
    s.act({"keys": "F"})
    mem = FakeMemory()
    s.finish(None, mem)
    assert s.run["ending"] == "I died" and b.ended
    assert "It ended: I died." in mem.collection.added[0][0][0]
    assert "How it ended: I died." in TS.opening(tmp_path)


def test_a_game_without_senses_says_so_and_still_shows_the_screen(tmp_path):
    b = StubBackend([Screen(["CATACLYSM", "New Game"] + [""] * 22, (0, 0))], games=["cataclysm"])
    s = make(tmp_path, backend=b)
    out = s.look({"game": "cataclysm"})
    assert "No senses for Cataclysm: Dark Days Ahead yet" in out["changed"] and " 1 New Game" in out["screen"]


def test_share_is_offered_only_under_ask(tmp_path):
    assert "game_share" in make(tmp_path).tools()
    yes = make(tmp_path / "y", choice="yes")
    assert set(yes.tools()) == {"game_look", "game_act", "game_note"}
    s = make(tmp_path)
    assert s.share({"answer": "yes"}) == {"recorded": "yes"} and s.run["share_ok"] is True


def test_nothing_happened_nothing_remembered(tmp_path):
    mem = FakeMemory()
    out = make(tmp_path).finish(None, mem)
    assert out["remembered"] is False and mem.collection.added == []


# -- through the arcade ------------------------------------------------------------------

@pytest.fixture
def arcade(tmp_path, monkeypatch):
    seen = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self, code, data):
            raw = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _do(self, method):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            seen.append((method, self.path, body))
            screen = {"session": "s1", "lines": ["Welcome to the fake dungeon."] + [""] * 22 +
                      ["Dlvl:1 $:0 HP:20(20) Pw:4(4) AC:6 Xp:1/0 T:1"], "cursor": [0, 0], "alive": True}
            if self.path == "/games":
                return self._reply(200, {"term": {"nethack": {"available": True, "busy": False},
                                                  "crawl": {"available": True, "busy": True},
                                                  "angband": {"available": False, "busy": False}}})
            if self.path == "/term/start":
                return self._reply(200, screen)
            if self.path.endswith("/end"):
                return self._reply(200, {"ended": True, "was_running": True})
            if self.path.startswith("/term/s1/"):
                return self._reply(200, screen)
            self._reply(404, {"error": "no"})

        def do_GET(self):
            self._do("GET")

        def do_POST(self):
            self._do("POST")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("ARCADE_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("ARCADE_TOKEN", "tok")
    yield seen
    srv.shutdown()


def test_arcade_url_plays_through_the_arcade(arcade, tmp_path):
    from term_game.backend import from_env
    b = from_env()
    assert isinstance(b, ArcadeBackend)
    assert b.games() == ["nethack"]          # crawl is someone else's right now, angband isn't here
    s = make(tmp_path, backend=b)
    assert "Here now: nethack" in s.look({"game": "crawl"})["error"]
    out = s.look({"game": "nethack"})
    assert 'The game says: "Welcome to the fake dungeon."' in out["changed"]
    s.act({"keys": ["Esc", "l"]})
    assert "error" in s.act({"keys": "x" * 31})
    s.finish("ok", None)
    paths = [(m, p) for m, p, _ in arcade]
    assert ("POST", "/term/start") in paths and ("POST", "/term/s1/end") in paths
    start = [b for m, p, b in arcade if p == "/term/start"][0]
    assert start == {"game": "nethack"}       # the save name comes from the token, not from here
    sends = [b for m, p, b in arcade if p.endswith("/send")]
    assert sends == [{"keys": ["Esc", "l"]}]


def test_an_arcade_that_isnt_there_is_an_error_not_a_crash(tmp_path):
    b = ArcadeBackend(ArcadeClient("http://127.0.0.1:9", "t"))
    with pytest.raises(GameError):
        b.games()
    assert TS.game_reachable(b, now=1.0) is False
    assert "can't reach" in make(tmp_path, backend=b).look({"game": "nethack"})["error"]


# -- the menu ---------------------------------------------------------------------------

def test_reachable_is_cached_and_the_lever_follows_the_profile(monkeypatch):
    b = StubBackend([_scr("")])
    assert TS.game_reachable(b, now=1000.0) is True
    b._games = []
    assert TS.game_reachable(b, now=1050.0) is True
    assert TS.game_reachable(b, now=1000.0 + TS.REACHABLE_TTL + 1) is False
    import features
    monkeypatch.delenv("CASS_FEATURE_GAMES", raising=False)
    for profile, on in (("full", True), ("fresh", False), ("quiet", False), ("test", False)):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("games") is on, profile


def test_available_needs_the_lever_the_loop_and_a_free_game(monkeypatch):
    monkeypatch.setenv("CASS_PROFILE", "full")
    monkeypatch.setenv("CASS_FEATURE_AGENT_LOOP", "1")
    monkeypatch.setattr(TS, "from_env", lambda: StubBackend([_scr("")]))
    assert TS.available() is True
    monkeypatch.setenv("CASS_FEATURE_GAMES", "0")
    assert TS.available() is False


def test_closed_on_its_own_allowance_and_on_the_menu():
    from agent_loop import spec, wakes
    from scheduling import templates
    assert "term_game" in spec.LOOP_PACKS   # the session answers its own tools, as dwarf_fortress does
    assert "term_game" in spec.CLOSED_ACTIVITIES and spec.ACTIVITY_PACKS["term_game"] == ("term_game",)
    assert wakes.OWN_ALLOWANCE["term_game"] == 1
    assert templates.WORK_TEMPLATES["term_game"].action_sequence == ["session.term_game"]
    assert list(TS.GAMES) == ["nethack", "crawl", "cataclysm", "angband"]
    assert K.MAX_KEYS == 30
