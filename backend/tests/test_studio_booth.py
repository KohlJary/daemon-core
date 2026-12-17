"""studio_booth (Plans 055076b8): her brief, takes covered from a guide and scored against
it, her notes becoming the next pass's prompt, repaint over the misses, comp bar by bar.
ACE-Step and Orphic are faked; nothing touches a card or a real project."""
import json
from pathlib import Path

import pytest

import studio as ST
import studio_booth as B


class Resp:
    def __init__(self, code=200, body=None, content=b""):
        self.status_code, self._body, self.content, self.text = code, body or {}, content, json.dumps(body or {})

    def json(self):
        return self._body


class FakeACE:
    """The singer's API: every task finishes on its first poll; the 'audio' says what was asked."""

    def __init__(self, fail=False):
        self.requests, self.fail = [], fail

    def post(self, url, json=None):
        if url.endswith("/release_task"):
            self.requests.append(json)
            return Resp(body={"data": {"task_id": f"t{len(self.requests)}"}})
        tid = json["task_id_list"][0]
        if self.fail:
            return Resp(body={"data": [{"task_id": tid, "status": 2, "result": "out of memory"}]})
        return Resp(body={"data": [{"task_id": tid, "status": 1,
                                    "result": '[{"file": "/v1/audio?path=%s.wav"}]' % tid}]})

    def get(self, url):
        return Resp(content=url.encode())


def fake_orphic(calls, hits=None):
    """orphic booth, faked: takes score by `hits` in order (a repainted take scores the last)."""
    hits = list(hits or [])

    def run(args):
        calls.append(args)
        op = args[0]
        if op == "lyrics":
            text = Path(args[1]).read_text()
            if "BROKEN" in text:
                return {"error": "line 1 has 3 syllables and 2 notes"}
            return {"lyrics": "[verse]\n[sung] glass in the river", "style": "dark synthpop, female alto"}
        if op == "guide":
            Path(args[args.index("--out") + 1]).write_bytes(b"guide")
            return {"guide": "g", "seconds": 8.0, "notes": 4}
        if op == "score":
            takes = args[args.index("--takes") + 1:]
            out = []
            for t in takes:
                h = hits.pop(0) if hits else 4
                out.append({"take": t, "hit": h, "of": 4, "offset": 0.02, "fit": 0.9,
                            "bars": [{"bar": 0, "hit": min(h, 2), "of": 2}, {"bar": 1, "hit": max(0, h - 2), "of": 2}],
                            "misses": [] if h == 4 else [{"start": 2.0, "end": 2.6}]})
            return {"takes": out}
        if op == "comp":
            Path(args[args.index("--out") + 1]).write_bytes(b"comp")
            p = args[args.index("--picks") + 1]
            return {"comp": "c", "picks": {"0": 1, "1": 0} if p == "best" else json.loads(p)}
        return {"error": op}
    return run


@pytest.fixture
def booth(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "enabled", lambda: True)
    monkeypatch.setattr(B, "_to_wav", lambda p: p)
    calls = []
    held = []

    def hold(work):
        held.append(1)
        return work()
    singer = B.Singer(client=FakeACE(), poll=0)
    return {"dir": tmp_path, "calls": calls, "held": held, "hold": hold, "singer": singer}


BRIEF = "style: dark synthpop\nbpm: 96\nlines:\n- delivery: sung\n  words: glass in the river\n"


def test_brief_saves_only_what_reads(booth):
    d = booth["dir"]
    bad = B.brief("song", "BROKEN", d, orphic=fake_orphic(booth["calls"]))
    assert "didn't read" in bad["error"] and not (d / "studio" / "song" / "booth" / "brief.yaml").exists()
    ok = B.brief("song", BRIEF, d, orphic=fake_orphic(booth["calls"]))
    assert ok["saved"].endswith("booth/brief.yaml") and "[sung]" in ok["lyrics_for_the_singer"]


def test_takes_cover_the_guide_hold_the_card_once_and_score(booth):
    d, calls = booth["dir"], booth["calls"]
    orphic = fake_orphic(calls, hits=[3, 4, 2])
    assert "no brief" in B.takes("song", 3, None, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])["error"]
    B.brief("song", BRIEF, d, orphic=orphic)
    out = B.takes("song", 3, None, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    assert out["pass"] == 1 and out["best"] == 2 and [t["hit"] for t in out["takes"]] == ["3/4", "4/4", "2/4"]
    assert booth["held"] == [1]   # one GPU hold for the whole pass
    reqs = booth["singer"].client.requests
    assert len(reqs) == 3 and {r["task_type"] for r in reqs} == {"cover"}
    assert all(r["audio_cover_strength"] == 0.85 and r["src_audio_path"].endswith("pass-1/guide.wav") for r in reqs)
    assert len({r["seed"] for r in reqs}) == 3 and reqs[0]["lyrics"].startswith("[verse]")
    book = json.loads((d / "studio" / "song" / "booth" / "booth.json").read_text())
    assert book["passes"][0]["takes"][1]["file"].endswith("take-2.mp3")
    assert (d / "studio" / "song" / "booth" / "pass-1" / "brief.yaml").read_text() == BRIEF


def test_her_notes_become_the_next_pass_prompt(booth):
    d = booth["dir"]
    orphic = fake_orphic(booth["calls"])
    B.brief("song", BRIEF, d, orphic=orphic)
    assert "what do you want" in B.note("song", " ", d)["error"]
    B.note("song", "More breath on the long notes.", d)
    B.note("song", "Don't rush the second line", d)
    out = B.takes("song", 1, 0.7, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    assert out["prompt"] == ("dark synthpop, female alto More breath on the long notes. Don't rush the second line.")
    assert booth["singer"].client.requests[-1]["audio_cover_strength"] == 0.7
    book = B._book("song", d)
    assert book["notes"] == [] and len(book["passes"][0]["notes_applied"]) == 2
    nxt = B.takes("song", 1, None, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    assert nxt["prompt"] == "dark synthpop, female alto"   # applied once, not carried forever


def test_keep_then_repaint_the_misses(booth):
    d = booth["dir"]
    orphic = fake_orphic(booth["calls"], hits=[3, 2, 4])
    B.brief("song", BRIEF, d, orphic=orphic)
    B.takes("song", 2, None, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    assert "keep a take first" in B.repaint("song", d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])["error"]
    assert "takes 1 to 2" in B.keep("song", None, 5, d)["error"]
    kept = B.keep("song", None, 1, d)
    assert kept["misses"] == [{"start": 2.0, "end": 2.6}]
    out = B.repaint("song", d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    req = booth["singer"].client.requests[-1]
    assert req["task_type"] == "repaint" and (req["repainting_start"], req["repainting_end"]) == (2.0, 2.6)
    assert req["src_audio_path"].endswith("take-1.mp3")
    assert out["before"] == "3/4" and out["takes"][0]["hit"] == "4/4" and out["pass"] == 2
    assert B._book("song", d)["passes"][1]["kind"] == "repaint"


def test_comp_best_or_her_picks(booth):
    d = booth["dir"]
    orphic = fake_orphic(booth["calls"])
    B.brief("song", BRIEF, d, orphic=orphic)
    B.takes("song", 2, None, d, orphic=orphic, singer=booth["singer"], hold=booth["hold"])
    best = B.comp("song", None, None, d, orphic=orphic)
    assert best["picks"] == {"0": 2, "1": 1} and best["hit"] == "4/4"
    B.comp("song", 1, {"1": 2}, d, orphic=orphic)
    comp_call = [c for c in booth["calls"] if c[0] == "comp"][-1]
    assert json.loads(comp_call[comp_call.index("--picks") + 1]) == {"1": 1}   # her takes are 1-based


def test_a_failed_session_is_said_and_not_kept(booth):
    d = booth["dir"]
    orphic = fake_orphic(booth["calls"])
    B.brief("song", BRIEF, d, orphic=orphic)
    out = B.takes("song", 2, None, d, orphic=orphic, singer=B.Singer(client=FakeACE(fail=True), poll=0),
                  hold=booth["hold"])
    assert "didn't happen" in out["error"] and "out of memory" in out["error"]
    assert B._book("song", d)["passes"] == []


def test_the_lever_and_where_she_has_it(monkeypatch, tmp_path):
    monkeypatch.setattr(B, "enabled", lambda: False)
    assert "switched on" in B.handle({"action": "status", "project": "song"})["error"]
    assert B.booth_tools() == {}
    monkeypatch.setattr(ST, "enabled", lambda: True)
    assert set(ST.studio_tools("x")) == {"studio"}
    monkeypatch.setattr(B, "enabled", lambda: True)
    assert set(ST.studio_tools("x")) == {"studio", "booth"}
    assert "which project" in B.handle({"action": "status", "project": "../x"})["error"]
