"""The DF connector through the house arcade (ARCADE_URL): the same Game over a different
transport. A stand-in arcade here runs fake_dfhack.py and keeps the arcade's lease rule; no
DF, no house service, no real daemon's data."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from dwarf_fortress import DFHack, DFHackError, Game
from dwarf_fortress import connector as C
from dwarf_fortress import install as I
from dwarf_fortress import session as S
from games.arcade import ArcadeClient

FAKE = Path(C.__file__).parent / "fake_dfhack.py"


class StandIn:
    """What the arcade does for DF: bearer token, the six scripts, one daemon on a lease."""

    def __init__(self, state):
        self.state = state
        self.local = DFHack([sys.executable, str(FAKE)])
        self.requests = []
        self.holder = None      # another daemon holding DF, when set
        self.up = True
        self.released = 0


@pytest.fixture
def arcade(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "world.json"))
    monkeypatch.setenv(I.ENV_HOME, str(tmp_path / "df-home"))
    monkeypatch.delenv(C.ENV_DFHACK_RUN, raising=False)
    S._reachable_cache.update(at=0.0, key=None, ok=False)
    st = StandIn(tmp_path / "world.json")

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
            st.requests.append((method, self.path, self.headers.get("Authorization"), body))
            if self.headers.get("Authorization") != "Bearer tok-eris":
                return self._reply(401, {"error": "a daemon's bearer token, please"})
            if self.path == "/df/status":
                return self._reply(200, {"up": st.up, "free": st.holder is None, "yours": False})
            if self.path == "/df/release":
                st.released += 1
                return self._reply(200, {"released": True})
            if self.path == "/df/run":
                if body["script"] not in C.SCRIPTS:
                    return self._reply(400, {"error": "not a connector script"})
                if st.holder:
                    return self._reply(409, {"error": "someone else is in Dwarf Fortress right now"})
                rc, out, err = st.local._exec(body["script"], body.get("args") or [])
                return self._reply(200, {"returncode": rc, "stdout": out, "stderr": err})
            self._reply(404, {"error": "no"})

        def do_GET(self):
            self._do("GET")

        def do_POST(self):
            self._do("POST")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    token = tmp_path / "arcade-token"
    token.write_text("tok-eris\n")
    monkeypatch.setenv("ARCADE_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("ARCADE_TOKEN_FILE", str(token))
    monkeypatch.delenv("ARCADE_TOKEN", raising=False)
    yield st
    srv.shutdown()


def test_arcade_url_picks_the_arcade_over_a_local_dfhack_run(arcade, tmp_path, monkeypatch):
    exe = tmp_path / "dfhack-run"
    exe.write_text("")
    monkeypatch.setenv(C.ENV_DFHACK_RUN, str(exe))
    assert isinstance(DFHack.from_env(), C.ArcadeDFHack)
    monkeypatch.delenv("ARCADE_URL")
    assert DFHack.from_env().command == [str(exe)]


def test_a_game_plays_the_same_through_the_arcade(arcade):
    """The fake world's trader walk, through the arcade: same scripts, same messages."""
    df = DFHack.from_env()
    g = Game(df, daemon_id="test-daemon")
    assert g.look()["focus"] == ["dungeonmode/Default"]
    assert g.act({"action": "walk_to", "target": "Pell"})["arrived"]
    g.act({"action": "keys", "keys": ["A_TALK"]})
    assert g.act({"action": "click_text", "label": "Ask about the road"}) == {"clicked": "Ask about the road"}
    g.look()
    assert "The trader Pell Ashcombe: Nobody has come from the east in a week." in g.run["df_messages"]
    runs = [r for r in arcade.requests if r[1] == "/df/run"]
    assert runs and {r[3]["script"] for r in runs} <= C.SCRIPTS
    assert all(r[2] == "Bearer tok-eris" for r in arcade.requests)
    calls = json.loads(arcade.state.read_text())["calls"]
    assert {c[0] for c in calls} <= C.SCRIPTS


def test_checks_happen_here_before_anything_is_sent(arcade):
    df = DFHack.from_env()
    with pytest.raises(ValueError):
        df.press(["not a key"])
    with pytest.raises(ValueError):
        df._run("add_thought", "1", "Fear", "50")   # not a connector script, never sent
    assert arcade.requests == []


def test_someone_else_in_df_is_an_error_the_game_reports(arcade):
    arcade.holder = "cass"
    df = DFHack.from_env()
    with pytest.raises(DFHackError, match="someone else"):
        df.screen()
    assert "someone else" in Game(df).look()["error"]


def test_reachable_means_up_and_free(arcade):
    df = DFHack.from_env()
    assert S.game_reachable(df, now=1000.0) is True
    arcade.holder = "cass"
    assert S.game_reachable(df, now=1000.0 + S.REACHABLE_TTL + 1) is False
    arcade.holder, arcade.up = None, False
    assert S.game_reachable(df, now=1000.0 + 2 * S.REACHABLE_TTL + 2) is False
    assert not [r for r in arcade.requests if r[1] == "/df/run"]   # status only, no screen read


def test_a_wrong_token_or_no_arcade_is_unreachable(arcade, tmp_path):
    (tmp_path / "arcade-token").write_text("wrong\n")
    df = DFHack.from_env()
    assert df.reachable() is False
    with pytest.raises(DFHackError, match="401"):
        df.screen()
    gone = C.ArcadeDFHack(ArcadeClient("http://127.0.0.1:9", "t"))
    assert gone.reachable() is False
    with pytest.raises(DFHackError, match="isn't answering"):
        gone.screen()


def test_the_session_gives_df_back_when_it_ends(arcade, tmp_path):
    s = S.Session(daemon_id="test-daemon", data_dir=tmp_path)
    assert isinstance(s.df, C.ArcadeDFHack)
    s.look({})
    s.act({"action": "keys", "keys": ["A_TALK"]})
    s.finish("talked", None)
    assert arcade.released == 1
