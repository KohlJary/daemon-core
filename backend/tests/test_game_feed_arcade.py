"""The game feed to the house arcade (ARCADE_URL): every event the local feed writes also goes
to the arcade's POST /feed, a private note as a flag with no text, the end with share_ok, and
an arcade that fails or isn't there never stops the game (2026-12-24). A stand-in arcade; no
real arcade, game, model or daemon's data."""
import json
import logging
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from games.arcade import ArcadeClient, ArcadeError
from games.feed import Feed

SECRET = "only for me: the baron frightens me"


class StubArcade:
    """An ArcadeClient stand-in: keeps each call; `fail` makes every call raise."""

    def __init__(self, fail=None, order=None):
        self.calls, self.fail, self.order = [], fail, order

    def call(self, method, path, body=None, *, timeout=None):
        self.calls.append((method, path, body, timeout))
        if self.order is not None:
            self.order.append(("feed", body["kind"]))
        if self.fail:
            raise self.fail
        return {"session": "s1", "t": 0.0}

    def bodies(self):
        return [c[2] for c in self.calls]


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for var in ("ARCADE_URL", "ARCADE_TOKEN", "ARCADE_TOKEN_FILE", "GAME_FEED_PATH", "GAME_NOTES_SHAREABLE"):
        monkeypatch.delenv(var, raising=False)


def local(tmp_path):
    return json.loads((tmp_path / "feed.json").read_text())["events"]


def test_every_event_goes_to_the_arcade_with_its_game_and_sharing(tmp_path):
    arc = StubArcade()
    f = Feed(tmp_path / "feed.json", game="dwarf_fortress", daemon="test", choice="yes", arcade=arc)
    f.look("a fort")
    f.act({"action": "keys", "keys": ["A_MOVE_N"], "why": "north", "secret_field": 1}, {"ok": True}, "a hall")
    f.note({"at": "n1", "text": "Met a baron."})
    f.end("a good day", True)
    assert [(m, p) for m, p, _, _ in arc.calls] == [("POST", "/feed")] * 4
    bodies = arc.bodies()
    assert [b["kind"] for b in bodies] == ["look", "act", "note", "end"]
    assert all(b["game"] == "dwarf_fortress" and b["sharing"] == "yes" for b in bodies)
    # the body is the local event plus game and sharing, nothing else
    for b, e in zip(bodies, local(tmp_path)):
        assert {k: v for k, v in b.items() if k not in ("game", "sharing")} == e
    assert "secret_field" not in bodies[1]["action"]
    assert bodies[2]["text"] == "Met a baron."
    assert all(c[3] == 5.0 for c in arc.calls)        # a short timeout: the game doesn't wait long
    assert set(local(tmp_path)[0]) == {"at", "kind", "seen"}   # the local file is as it was


@pytest.mark.parametrize("choice", ["yes", "ask", "no"])
def test_a_private_note_reaches_the_arcade_with_no_text(tmp_path, choice):
    arc = StubArcade()
    f = Feed(None, game="term_game", daemon="test", choice=choice, arcade=arc)
    f.note({"at": "n1", "text": SECRET, "private": True})
    body = arc.bodies()[0]
    assert "text" not in body and "pending_yes" not in body
    assert SECRET not in json.dumps(body)
    assert {k: body[k] for k in ("kind", "private")} == {"kind": "note", "private": True}


def test_ask_sends_the_words_marked_pending_and_no_sends_none(tmp_path):
    arc = StubArcade()
    Feed(None, game="term_game", daemon="test", choice="ask", arcade=arc).note({"text": "The river was loud."})
    Feed(None, game="term_game", daemon="test", choice="no", arcade=arc).note({"text": "Not for anyone."})
    ask, no = arc.bodies()
    assert ask["text"] == "The river was loud." and ask["pending_yes"] is True and ask["sharing"] == "ask"
    assert "text" not in no and "Not for anyone." not in json.dumps(no) and no["sharing"] == "no"


@pytest.mark.parametrize("choice,ok,summary", [("yes", True, "dug"), ("ask", False, "dug"),
                                               ("ask", None, "dug"), ("no", True, None)])
def test_the_end_carries_share_ok(tmp_path, choice, ok, summary):
    arc = StubArcade()
    f = Feed(tmp_path / "feed.json", game="term_game", daemon="test", choice=choice, arcade=arc)
    f.end("dug", ok)
    end = arc.bodies()[-1]
    assert end["kind"] == "end" and "share_ok" in end and end["share_ok"] is ok
    assert end["summary"] == summary
    assert local(tmp_path)[-1]["share_ok"] is ok


def test_an_arcade_that_refuses_is_logged_once_and_the_game_goes_on(tmp_path, caplog):
    arc = StubArcade(fail=ArcadeError("no open session of yours to feed (409)", 409))
    f = Feed(tmp_path / "feed.json", game="dwarf_fortress", daemon="test", choice="yes", arcade=arc)
    with caplog.at_level(logging.WARNING, logger="games.feed"):
        f.look("a")
        f.look("b")
        f.end("done", True)
    assert len(arc.calls) == 3                   # it keeps offering: the next lease may take them
    assert len([r for r in caplog.records if "arcade" in r.getMessage()]) == 1
    assert [e["kind"] for e in local(tmp_path)] == ["look", "look", "end"]


def test_an_arcade_that_isnt_answering_is_left_alone_after_one_try(tmp_path, caplog):
    arc = StubArcade(fail=ArcadeError("the arcade isn't answering at http://x: refused"))
    f = Feed(tmp_path / "feed.json", game="term_game", daemon="test", choice="yes", arcade=arc)
    with caplog.at_level(logging.WARNING, logger="games.feed"):
        for i in range(4):
            f.look(str(i))
    assert len(arc.calls) == 1 and f.arcade is None
    assert len(caplog.records) == 1
    assert len(local(tmp_path)) == 4


def test_any_other_failure_never_stops_the_game(tmp_path):
    f = Feed(tmp_path / "feed.json", game="term_game", daemon="test", choice="yes",
             arcade=StubArcade(fail=RuntimeError("boom")))
    f.look("a")
    f.end("x", None)
    assert len(local(tmp_path)) == 2


def test_from_env_posts_only_with_arcade_url(tmp_path, monkeypatch):
    assert Feed.from_env(game="term_game", daemon="test", choice="yes").arcade is None
    monkeypatch.setenv("ARCADE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("ARCADE_TOKEN", "tok")
    f = Feed.from_env(game="term_game", daemon="test", choice="yes")
    assert isinstance(f.arcade, ArcadeClient) and f.arcade.token == "tok"
    assert f.path is None   # GAME_FEED_PATH still governs the local file


# -- through HTTP, the way a vessel reaches the arcade ---------------------------------------

@pytest.fixture
def http_arcade(monkeypatch, tmp_path):
    got = []

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            got.append((self.path, self.headers.get("Authorization"), raw))
            status = 409 if len(got) == 1 else 200
            data = json.dumps({"error": "no open session"} if status == 409 else {"session": "s", "t": 1}).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("ARCADE_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    (tmp_path / "tok").write_text("tok-cass\n")
    monkeypatch.setenv("ARCADE_TOKEN_FILE", str(tmp_path / "tok"))
    yield got
    srv.shutdown()


def test_events_reach_an_arcade_over_http_with_the_daemons_token(http_arcade, tmp_path):
    f = Feed.from_env(game="dwarf_fortress", daemon="test", choice="yes")
    f.look("first, before the lease: 409, and the game goes on")
    f.note({"text": SECRET, "private": True})
    f.end("ok", True)
    assert [g[0] for g in http_arcade] == ["/feed"] * 3
    assert all(g[1] == "Bearer tok-cass" for g in http_arcade)
    note = json.loads(http_arcade[1][2])
    assert SECRET.encode() not in http_arcade[1][2] and "text" not in note
    assert json.loads(http_arcade[2][2])["share_ok"] is True


# -- the sessions send the end before they give the game back --------------------------------

class FakeCollection:
    def add(self, documents, metadatas, ids):
        pass


class FakeMemory:
    collection = FakeCollection()


def test_df_sends_the_end_before_releasing_the_lease(tmp_path, monkeypatch):
    from dwarf_fortress.connector import DFHack
    from dwarf_fortress.session import Session
    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "world.json"))
    fake = Path(__file__).resolve().parents[1] / "dwarf_fortress" / "fake_dfhack.py"
    order = []
    df = DFHack([sys.executable, str(fake)])
    df.release = lambda: order.append(("release",))
    arc = StubArcade(order=order)
    s = Session(daemon_id="test", df=df, data_dir=tmp_path,
                feed=Feed(None, game="dwarf_fortress", daemon="test", choice="yes", arcade=arc))
    s.look({})
    s.share({"answer": "yes"})
    s.finish("a good day", FakeMemory())
    assert order[-2:] == [("feed", "end"), ("release",)]
    assert arc.bodies()[-1]["share_ok"] is True


def test_a_term_game_sends_the_end_before_closing_the_session(tmp_path):
    from term_game import session as TS
    order = []

    from term_game.backend import LocalBackend
    fake = Path(TS.__file__).resolve().parent / "fake_game.py"

    class Backend(LocalBackend):
        def end(self):
            order.append(("end",))
            return super().end()

    arc = StubArcade(order=order)
    backend = Backend({"nethack": lambda p: [sys.executable, str(fake), p]}, settle=3.0)
    s = TS.Session(backend=backend, daemon_id="test", data_dir=tmp_path, player="Tester",
                   feed=Feed(None, game="term_game", daemon="test", choice="ask", arcade=arc))
    s.look({"game": "nethack"})
    s.finish("Walked.", FakeMemory())
    assert order[-2:] == [("feed", "end"), ("end",)]
    assert arc.bodies()[-1]["game"] == "nethack" and arc.bodies()[-1]["share_ok"] is None
