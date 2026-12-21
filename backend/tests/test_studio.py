"""studio (plan "Cass's ears and studio", phase 4): a draft is committed only when it
renders, with her message; drafts can be read and compared; patches go on her gun belt."""
import json
import stat
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

import studio as ST
import workshop as W

FAKE = r'''#!/usr/bin/env python3
import json, sys, os
from pathlib import Path
import numpy as np, soundfile as sf
song, out = sys.argv[2], Path(sys.argv[4])
text = open(song).read()
if "BROKEN" in text:
    print(json.dumps({"error": "bar 1 'E2/5' has 5 beats, more than 4"})); sys.exit(2)
gain = 0.5 if "loud" in text else 0.1
(out / "stems").mkdir(parents=True, exist_ok=True); (out / "listening").mkdir(exist_ok=True)
sf.write(out / "stems" / "bass.wav", np.full((4410, 2), gain), 44100)
(out / "listening" / "record.md").write_text("# Song\n\n## At a glance\n- Form: A B\n\n## A · bars 1–4\n- bar 1 (0:00) Em (i)\n")
(out / "listening" / "record.json").write_text(json.dumps({"rhythm": {"tempo": 92.0}, "harmony": {"key": {"name": "E minor"}},
    "loudness": {"integrated_lufs": -14.0 if gain > 0.2 else -20.0}, "form": {"sections": [{"label": "A", "sound": {"centroid_hz": 900}}]}}))
print(json.dumps({"title": "Song", "length_s": 10.4, "tracks": {"bass": {"plays": "nekobi"}}, "would_have_clipped": False}, indent=1))
'''


@pytest.fixture
def setup(tmp_path, monkeypatch):
    fake = tmp_path / "orphic"
    import sys
    fake.write_text(FAKE.replace("#!/usr/bin/env python3", f"#!{sys.executable}"))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(ST, "ORPHIC", str(fake))
    monkeypatch.setattr(ST, "enabled", lambda: True)
    r = W.new("First Light", "other", "My first track.", data_dir=tmp_path)
    slug = r["project"]
    W.write(slug, "song.yaml", "title: x\ntempo: 92\n", data_dir=tmp_path)
    return tmp_path, slug


def test_a_draft_is_committed_with_her_message_only_when_it_renders(setup):
    data, slug = setup
    before = len(W.log(slug, data_dir=data)["log"])
    out = ST.handle({"action": "render", "project": slug, "message": "First sketch: a bass line in E minor"}, data)
    assert out["draft"] == 1 and "Form: A B" in out["what_my_ears_heard"]
    log = W.log(slug, data_dir=data)["log"]
    assert len(log) == before + 1 and log[0]["message"] == "First sketch: a bass line in E minor"
    W.write(slug, "song.yaml", "BROKEN\n", data_dir=data)
    bad = ST.handle({"action": "render", "project": slug, "message": "try"}, data)
    assert "didn't render" in bad["error"] and "5 beats" in bad["error"]
    assert len(W.log(slug, data_dir=data)["log"]) == before + 1        # nothing committed
    assert len(ST.drafts(slug, data)) == 1
    assert "message" in ST.handle({"action": "render", "project": slug, "message": ""}, data)["error"]


def test_read_compare_and_drafts(setup):
    data, slug = setup
    ST.handle({"action": "render", "project": slug, "message": "quiet bass"}, data)
    W.write(slug, "song.yaml", "title: x\ntempo: 92\n# loud\n", data_dir=data)
    ST.handle({"action": "render", "project": slug, "message": "bass up: it was buried"}, data)
    r = ST.handle({"action": "read", "project": slug, "part": "A"}, data)
    assert r["draft"] == 2 and "Em (i)" in r["record"]
    c = ST.handle({"action": "compare", "project": slug}, data)
    assert c["from"]["draft"] == 1 and c["to"]["draft"] == 2
    assert any(l.startswith("bass: +") for l in c["changes"]) and any("loudness" in l for l in c["changes"])
    ds = ST.handle({"action": "drafts", "project": slug}, data)["drafts"]
    assert [d["message"] for d in ds] == ["quiet bass", "bass up: it was buried"]


def test_patch_goes_on_the_gun_belt(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: True)
    out = ST.handle({"action": "patch", "name": "Glass Bass", "synth": "vitalium",
                     "params": {"filter_1_cutoff": 40}, "notes": "dark, round"}, tmp_path)
    assert out["saved"] == "glass-bass"
    saved = json.loads((tmp_path / "studio" / "belt" / "glass-bass.json").read_text())
    assert saved["synth"] == "vitalium" and saved["params"]["filter_1_cutoff"] == 40
    assert "start" not in saved and "starts_from" not in out


def test_a_patch_can_start_from_one_of_the_synths_own(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: True)
    out = ST.handle({"action": "patch", "name": "growl", "synth": "surge", "start": " Bass 1 ",
                     "params": {"a_filter_1_cutoff": 0.45}}, tmp_path)
    saved = json.loads((tmp_path / "studio" / "belt" / "growl.json").read_text())
    assert saved["start"] == "Bass 1" and saved["params"] == {"a_filter_1_cutoff": 0.45}
    assert "Bass 1" in out["starts_from"]
    assert "start" in ST.TOOL["input_schema"]["properties"]
    assert "start:" in ST.help_text(tmp_path)["playing_from_a_patch"]


def test_the_lever_and_where_she_has_it(monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: False)
    assert "switched on" in ST.handle({"action": "help"})["error"]
    assert ST.studio_tools() is None
    monkeypatch.setattr(ST, "enabled", lambda: True)
    assert set(ST.studio_tools("x")) == {"studio"}
    import workshop_turn
    assert "studio" in workshop_turn.STUDIO_LINE


NOODLE = r'''#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv
inst = json.loads(args[args.index("--instrument") + 1])
cut = (inst.get("params") or {}).get("cutoff", 50)
print(json.dumps({"notes_heard": ["E2@0.00s", "G2@0.50s"], "sound": {"brightness": cut * 30},
                  "sound_raw": {"brightness_hz": cut * 30.0, "level_db": -6.0}, "would_have_clipped": False}))
'''


def test_noodling_keeps_sketches_and_says_what_a_knob_did(tmp_path, monkeypatch):
    import sys
    fake = tmp_path / "orphic"
    fake.write_text(NOODLE.replace("#!/usr/bin/env python3", f"#!{sys.executable}"))
    fake.chmod(0o755)
    monkeypatch.setattr(ST, "ORPHIC", str(fake))
    monkeypatch.setattr(ST, "enabled", lambda: True)
    a = ST.handle({"action": "noodle", "instrument": {"synth": "nekobi", "params": {"cutoff": 20}},
                   "riff": "E2/0.5 G2/0.5", "note": "dark"}, tmp_path)
    assert a["sketch"] == 1 and a["notes_heard"][0] == "E2@0.00s" and "since_last_try" not in a
    b = ST.handle({"action": "noodle", "instrument": {"synth": "nekobi", "params": {"cutoff": 80}},
                   "riff": "E2/0.5 G2/0.5"}, tmp_path)
    assert b["sketch"] == 2 and any(l.startswith("brightness (Hz): 600.0 -> 2400.0") for l in b["since_last_try"])
    assert [s["n"] for s in ST.handle({"action": "sketchbook"}, tmp_path)["sketches"]] == [1, 2]
    slug = W.new("First Light", "other", "x", data_dir=tmp_path)["project"]
    k = ST.handle({"action": "keep", "project": slug, "sketch": 1, "note": "the verse riff?"}, tmp_path)
    riffs = (W._project(slug, tmp_path) / "riffs.md").read_text()
    assert k["kept"] == 1 and "the verse riff?" in riffs and "E2/0.5 G2/0.5" in riffs


TONE = r'''#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv
if "check-chain" in args:
    print(json.dumps({"ok": True})); sys.exit(0)
inst = json.loads(args[args.index("--instrument") + 1])
chain = json.loads(args[args.index("--chain") + 1]) if "--chain" in args else []
drive = (chain[0].get("params") or {}).get("preampdrive", 0.5) if chain else 0.5
t = {"band_fizz_db": -20 + 10 * drive, "odd_even_db": -6.0}
out = {"tone": t, "in_words": ["driven" if drive > 0.3 else "clean"], "labels": {}}
if "--previous" in args:
    prev = json.loads(Path(args[args.index("--previous") + 1]).read_text())
    out["since_last_try"] = [f"fizz: {prev['band_fizz_db']} -> {t['band_fizz_db']}"]
if "--against" in args:
    stem = Path(args[args.index("--against") + 1])
    out["against"] = {"stem_was_there": stem.exists(), "stem": str(stem), "gap_rms_db": 8.4,
                      "in_words": ["Less than the record's guitars in: mids (-4 dB)."]}
print(json.dumps(out))
'''


def test_tone_tries_and_rigs(tmp_path, monkeypatch):
    import sys
    fake = tmp_path / "orphic"
    fake.write_text(TONE.replace("#!/usr/bin/env python3", f"#!{sys.executable}"))
    fake.chmod(0o755)
    monkeypatch.setattr(ST, "ORPHIC", str(fake))
    monkeypatch.setattr(ST, "enabled", lambda: True)
    r = ST.handle({"action": "rig", "name": "First Crunch", "chain": [{"plugin": "swankyamp"}]}, tmp_path)
    assert r["saved"] == "first-crunch" and (tmp_path / "studio" / "belt" / "first-crunch.json").exists()
    a = ST.handle({"action": "tone", "chain": [{"plugin": "swankyamp", "params": {"preampdrive": 0.2}}]}, tmp_path)
    assert a["try"] == 1 and a["in_words"] == ["clean"] and "since_last_try" not in a
    b = ST.handle({"action": "tone", "chain": [{"plugin": "swankyamp", "params": {"preampdrive": 0.9}}]}, tmp_path)
    assert b["try"] == 2 and b["since_last_try"] == ["fizz: -18.0 -> -11.0"]


def test_chat_offers_the_studio_while_its_lever_is_on(monkeypatch):
    from agent_loop import spec
    monkeypatch.setattr(spec, "_studio_on", lambda: True)
    assert "studio_chat" in spec.conversation_spec().packs
    monkeypatch.setattr(spec, "_studio_on", lambda: False)
    assert "studio_chat" not in spec.conversation_spec().packs


def test_the_router_runs_the_studio(monkeypatch, tmp_path):
    import asyncio
    from handlers.tool_router import TOOL_REGISTRY
    assert TOOL_REGISTRY["studio"] == "studio"
    monkeypatch.setattr(ST, "enabled", lambda: True)
    monkeypatch.setattr(ST, "handle", lambda a, data_dir=None: {"help": "ok", "asked": a.get("action")})
    out = asyncio.run(ST.execute_studio_tool("studio", {"action": "help"}))
    assert out == {"success": True, "result": {"help": "ok", "asked": "help"}}
    monkeypatch.setattr(ST, "enabled", lambda: False)
    assert asyncio.run(ST.execute_studio_tool("studio", {"action": "help"}))["success"] is False


def test_the_router_dispatches_the_studio_end_to_end():
    """Through route_tool itself: the first chat try (2026-11-18) failed with
    'Unhandled executor type: studio' because the dispatch branch was missing."""
    import asyncio
    from handlers.tool_router import ToolContext, route_tool

    async def fake(tool_name, tool_input, **_):
        return {"success": True, "result": {"ran": tool_input.get("action")}}
    out = asyncio.run(route_tool("studio", {"action": "tone"}, ToolContext(), {"studio": fake}))
    assert out == {"success": True, "result": {"ran": "tone"}}


@pytest.mark.skipif(not Path(ST.ORPHIC).exists(), reason="needs Orphic installed")
def test_clips_write_read_and_list_in_a_project(tmp_path, monkeypatch):
    import workshop as W
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setattr(W, "_project", lambda slug, data_dir=None: proj)
    monkeypatch.setattr(ST, "enabled", lambda: True)
    w = ST.handle({"action": "clip", "project": "p", "name": "Chug One",
                   "riff": "[E2 B2 E3]/0.25pm [E2 B2 E3]/0.25pm r/3.5"}, tmp_path)
    assert w["clip"] == "chug-one" and (proj / "clips" / "chug-one.mid").exists()
    assert "m" in w["roll"] and "sounds 0.5 of 4 beats" in w["roll"]
    n = ST.handle({"action": "clip", "project": "p", "name": "lift",
                   "clip_notes": [{"bar": 1, "beat": 1, "pitch": ["G2", "D3"], "len": 4}]}, tmp_path)
    assert n["as_notation"] == "[G2 D3]/4"
    r = ST.handle({"action": "clip", "project": "p", "name": "lift"}, tmp_path)
    assert r["notes"] == 2 and "X===" in r["roll"]
    assert {c["clip"] for c in ST.handle({"action": "clips", "project": "p"}, tmp_path)["clips"]} == {"chug-one", "lift"}
    assert "error" in ST.handle({"action": "clip", "project": "p", "name": "nope"}, tmp_path)
    # an edit: bar 2 of a two-bar clip rewritten, bar 1 untouched
    ST.handle({"action": "clip", "project": "p", "name": "two", "riff": "C4/4 | D4/4"}, tmp_path)
    e = ST.handle({"action": "clip", "project": "p", "name": "two", "bars": "2", "riff": "G4/4"}, tmp_path)
    assert e.get("edited") == "bars 2" and e["as_notation"] == "C4/4 | G4/4"


def test_session_builds_in_her_studio_folder(tmp_path, monkeypatch):
    import sys
    import workshop as W
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "song.yaml").write_text("tempo: 100\n")
    monkeypatch.setattr(W, "_project", lambda slug, data_dir=None: proj)
    monkeypatch.setattr(ST, "enabled", lambda: True)
    fake = tmp_path / "orphic"
    fake.write_text(f"#!{sys.executable}\nimport json, sys\na = sys.argv\n"
                    "print(json.dumps({'session': a[a.index('-o') + 1] + '/session.rpp', 'tracks': []}))\n")
    fake.chmod(0o755)
    monkeypatch.setattr(ST, "ORPHIC", str(fake))
    out = ST.handle({"action": "session", "project": "p"}, tmp_path)
    assert out["session"] == str(tmp_path / "studio" / "p" / "session" / "session.rpp")
    assert "Reaper" in out["for_kohl"]
    assert "error" in ST.handle({"action": "session", "project": "p", "song": "nope.yaml"}, tmp_path)


def test_song_writes_and_commits_a_song_file(tmp_path, monkeypatch):
    import workshop as W
    monkeypatch.setattr(ST, "enabled", lambda: True)
    slug = W.new("Song Test", "music", "a test", tmp_path)["project"]
    ok = ST.handle({"action": "song", "project": slug, "message": "First song file",
                    "text": "tempo: 100\ninstruments: {g: {gm: 30}}\nsections: {a: {bars: 1, g: 'E2/4'}}\n"}, tmp_path)
    assert ok["written"] == "song.yaml" and ok["committed"]
    assert "First song file" in W.log(slug, data_dir=tmp_path)["log"][0]["message"] if isinstance(W.log(slug, data_dir=tmp_path).get("log"), list) else True
    assert "valid YAML" in ST.handle({"action": "song", "project": slug, "text": "tempo: [1"}, tmp_path)["error"]
    assert "tempo" in ST.handle({"action": "song", "project": slug, "text": "title: x"}, tmp_path)["error"]
    assert ".yaml" in ST.handle({"action": "song", "project": slug, "song": "../x.yaml", "text": "tempo: 1"}, tmp_path)["error"]


@pytest.mark.skipif(not Path(ST.ORPHIC).exists(), reason="needs Orphic installed")
def test_a_rig_with_knobs_that_dont_exist_isnt_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: True)
    bad = ST.handle({"action": "rig", "name": "x", "chain": [{"builtin": "eq", "low_cut_hz": 100}]}, tmp_path)
    assert "not saved" in bad["error"] and "highpass" in bad["error"]
    assert not (tmp_path / "studio" / "belt" / "x.json").exists()
    ok = ST.handle({"action": "rig", "name": "x", "chain": [{"builtin": "highpass", "cutoff_frequency_hz": 100}]}, tmp_path)
    assert ok["saved"] == "x"


def test_form_writes_sections_that_play_clips(tmp_path, monkeypatch):
    import yaml
    import workshop as W
    monkeypatch.setattr(ST, "enabled", lambda: True)
    slug = W.new("Form Test", "music", "x", tmp_path)["project"]
    ST.handle({"action": "song", "project": slug, "message": "instruments",
               "text": "tempo: 100\ninstruments: {guitar: {sfz: fsbs-direct}, bass: {synth: vitalium}}\n"}, tmp_path)
    out = ST.handle({"action": "form", "project": slug,
                     "form": "intro 4 · verse 8 · chorus 8 · verse 8 · chorus 16 · outro 4"}, tmp_path)
    assert out["sections"] == ["intro 4", "verse 8", "chorus 8", "verse 8", "chorus-16 16", "outro 4"]
    assert "verse-guitar" in out["clips_to_write"] and "chorus-bass" in out["clips_to_write"]
    song = yaml.safe_load((W._project(slug, tmp_path) / "song.yaml").read_text())
    assert song["tempo"] == 100 and song["sections"]["verse"]["guitar"] == {"clip": "verse-guitar"}
    assert song["arrangement"][4] == "chorus-16"
    assert "error" in ST.handle({"action": "form", "project": slug, "form": "verse eight"}, tmp_path)



def test_form_reads_instruments_written_as_a_list(tmp_path, monkeypatch):
    import workshop as W
    monkeypatch.setattr(ST, "enabled", lambda: True)
    slug = W.new("Form List", "music", "x", tmp_path)["project"]
    ST.handle({"action": "song", "project": slug, "message": "instruments",
               "text": "tempo: 100\ninstruments:\n  - {name: melody, gm: 1}\n  - {name: bass, gm: 34}\n"}, tmp_path)
    out = ST.handle({"action": "form", "project": slug, "form": "verse 4"}, tmp_path)
    assert out.get("error") is None, out
    assert sorted(out["clips_to_write"]) == ["verse-bass", "verse-melody"]

AUDITION_SONG = """title: t
tempo: 120
instruments:
  keys: {gm: 1}
sections:
  a: {bars: 1, keys: "C/4"}
  b: {bars: 1, keys: "Am/4"}
arrangement: [a, b, a]
"""


@pytest.mark.skipif(not Path(ST.ORPHIC).exists(), reason="needs Orphic installed")
def test_audition_hears_a_section_in_place_and_changes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: True)
    r = W.new("Audition", "other", "x", data_dir=tmp_path)
    slug = r["project"]
    W.write(slug, "song.yaml", AUDITION_SONG, data_dir=tmp_path)
    W.commit(slug, "the song", tmp_path)
    head = W._git(W._project(slug, tmp_path), "rev-parse", "HEAD")
    out = ST.handle({"action": "audition", "project": slug, "section": "b", "swap": {"keys": "F/4"},
                     "repeat": 2}, tmp_path)
    assert out.get("error") is None, out
    assert out["heard"] == ["a", "b (trying)", "b (trying)", "a"]
    assert out["swapped"] == ["keys"] and out["what_my_ears_heard"]
    assert "findings" in out["the_mix"]                                      # she hears the mix too
    proj = W._project(slug, tmp_path)
    assert (proj / "song.yaml").read_text() == AUDITION_SONG                 # the song is untouched
    assert W._git(proj, "rev-parse", "HEAD") == head                         # nothing committed
    assert ST.drafts(slug, tmp_path) == []                                   # and it isn't a draft
    bad = ST.handle({"action": "audition", "project": slug, "section": "chorus"}, tmp_path)
    assert "no section" in bad["error"]
    assert "needs a section" in ST.handle({"action": "audition", "project": slug}, tmp_path)["error"]


@pytest.mark.skipif(not Path(ST.ORPHIC).exists(), reason="needs Orphic installed")
def test_her_own_space_goes_on_the_belt(tmp_path, monkeypatch):
    monkeypatch.setattr(ST, "enabled", lambda: True)
    assert "your words" in ST.handle({"action": "space", "name": "attic"}, tmp_path)["error"] or \
        "my words" in ST.handle({"action": "space", "name": "attic"}, tmp_path)["error"]
    out = ST.handle({"action": "space", "name": "Attic", "notes": "under the roof",
                     "params": {"size": 0.4, "walls_ms": 10}}, tmp_path)
    assert out.get("error") is None, out
    assert out["saved"]["name"] == "attic" and out["saved"]["ring_s"] > 0
    rooms = ST.handle({"action": "spaces"}, tmp_path)["spaces"]
    assert rooms["attic"]["mine"] is True and "cathedral" in rooms
    assert (ST._belt(tmp_path) / "spaces" / "attic.json").exists()


def test_a_crash_says_so_and_names_the_last_part_finished():
    import subprocess
    r = subprocess.CompletedProcess([], -11, "", "DPF warning: noise\n  bass: nekobi, 16 notes\n")
    note = ST._crash_note(r)
    assert "crashed (signal 11)" in note and "bass" in note and "DPF" not in note


def test_help_marks_a_synth_crashed_only_from_its_own_plugin(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(ST.Path, "home", lambda: tmp_path)
    cache = tmp_path / ".cache" / "orphic"
    cache.mkdir(parents=True)
    cache.joinpath("plays-safely.json").write_text(json.dumps({
        "/x/Surge XT.vst3|1|2": False, "/x/vitalium.vst3|1|2": True}))
    synths = ST.help_text(tmp_path)["synths"]
    assert "crashes" in synths["surge"] and "crashes" not in synths["vitalium"]
    cache.joinpath("plays-safely.json").write_text(json.dumps({"/x/Surge XT.vst3|1|2": True}))
    assert "crashes" not in ST.help_text(tmp_path)["synths"]["surge"]


@pytest.mark.skipif(not Path(ST.ORPHIC).exists() or not shutil.which("lilypond"),
                    reason="needs Orphic and LilyPond installed")
def test_engrave_shows_a_clip_as_sheet_music(tmp_path, monkeypatch):
    import asyncio
    monkeypatch.setattr(ST, "enabled", lambda: True)
    slug = W.new("Engrave", "music", "x", data_dir=tmp_path)["project"]
    w = ST.handle({"action": "clip", "project": slug, "name": "riff",
                   "riff": "[E2 B2 E3]/0.5 E2/0.25 G2/0.25 A2/1 B2/2 | C3/1 r/1 D3/2"}, tmp_path)
    assert w.get("error") is None, w
    out = ST.handle({"action": "engrave", "project": slug, "name": "riff"}, tmp_path)
    assert out.get("error") is None, out
    assert out["bars"] == [1, 2] and out["pages"] == 1
    assert out["_images"][0]["media_type"] == "image/png" and len(out["_images"][0]["data"]) > 1000
    assert ST.handle({"action": "engrave", "project": slug, "name": "riff", "bars": "2"}, tmp_path)["bars"] == [2, 2]
    assert "no clip" in ST.handle({"action": "engrave", "project": slug, "name": "nope"}, tmp_path)["error"]
    assert "which clip" in ST.handle({"action": "engrave", "project": slug}, tmp_path)["error"]


def test_engrave_is_in_her_tool():
    assert "engrave" in ST.STUDIO_TOOLS[0]["input_schema"]["properties"]["action"]["enum"]


def test_help_lists_the_mapped_effects(tmp_path, monkeypatch):
    maps = tmp_path / "orphic" / "maps"
    for name in ("SwankyAmp", "gx_bossds1", "vitalium", "half-done"):
        (maps / name).mkdir(parents=True)
    for name in ("SwankyAmp", "gx_bossds1", "vitalium"):
        (maps / name / "map.md").write_text("# map")
    monkeypatch.setattr(ST, "ORPHIC_HOME", tmp_path / "orphic")
    assert ST.help_text(tmp_path)["effects_mapped"] == ["SwankyAmp", "gx_bossds1"]
    # an LV2 synth Monochord mapped (Orphic 515ff55) isn't an effect, and isn't playable yet
    for name in ("amsynth", "amsynth@synth-strings-1", "dexed"):
        (maps / name).mkdir()
        (maps / name / "map.md").write_text("# map")
        (maps / name / "map.json").write_text('{"synth": "x", "swept": {}}')
    (maps / "SwankyAmp" / "map.json").write_text('{"effect": "SwankyAmp"}')
    h = ST.help_text(tmp_path)
    assert h["effects_mapped"] == ["SwankyAmp", "gx_bossds1"]
    assert h["synths"]["amsynth"] == "mapped (studio map)" and h["synths"]["helm"] == "not mapped yet"
    assert list(h["other_synths_mapped"]) == ["dexed"] and "not playable" in h["other_synths_mapped"]["dexed"]
    assert h["maps_from_a_patch"] == ["amsynth@synth-strings-1"]
    assert "lv2" in ST.TOOL["input_schema"]["properties"]["chain"]["description"]


# Her ears on her own work: close (Plans 41cbc95f) and reference (Plans 38b4948d).

@pytest.fixture
def heard(tmp_path, monkeypatch):
    import listening as L
    proj = tmp_path / "proj"
    (proj / "clips").mkdir(parents=True)
    (proj / "clips" / "verse-guitar.mid").write_bytes(b"MThd")
    monkeypatch.setattr(W, "_project", lambda slug, data_dir=None: proj)
    monkeypatch.setattr(ST, "enabled", lambda: True)
    tracks = [{"id": f"x/{i}.mp3", "artist": "Band", "album": "Night Drive", "title": f"Song {i}"} for i in (1, 2)]
    monkeypatch.setattr(L, "index", lambda *a, **k: tracks)
    monkeypatch.setattr(L, "_root", lambda: tmp_path / "listening")
    recs = {t["title"]: tmp_path / "listening" / "records" / t["title"].replace(" ", "") for t in tracks}
    for d in recs.values():
        d.mkdir(parents=True)
    monkeypatch.setattr(L, "_ready", lambda t: recs.get(t["title"]))
    fake = tmp_path / "acousmatic"
    fake.write_text("#!/bin/sh\n")
    monkeypatch.setattr(L, "ACOUSMATIC", str(fake))
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)

        class R:
            returncode, stderr = 0, ""
            stdout = f"{cmd[4]}: checked\n"
        return R()
    monkeypatch.setattr(ST.subprocess, "run", run)
    return tmp_path, proj, calls


def test_close_checks_her_clip_against_an_albums_records_and_its_style_sheet(heard):
    import listening as L
    tmp_path, proj, calls = heard
    out = ST.handle({"action": "close", "project": "p", "name": "verse-guitar", "record": "Night Drive"}, tmp_path)
    assert out["close"] == "close: checked\n" and out["style_sheet"] is False and "2 record(s)" in out["against"]
    cmd = calls[-1]
    assert cmd[4] == "close" and cmd[5].endswith("clips/verse-guitar.mid") and len(cmd) == 8
    sheet = L.style_path({"artist": "Band", "album": "Night Drive"})
    sheet.parent.mkdir(parents=True)
    sheet.write_text("{}")
    out = ST.handle({"action": "close", "project": "p", "name": "verse-guitar", "record": "Night Drive",
                     "chords": "i VI VII i", "drums": True}, tmp_path)
    cmd = calls[-1]
    assert out["style_sheet"] is True and "--style" in cmd and "i VI VII i" in cmd and "--drums" in cmd
    assert "no clip" in ST.handle({"action": "close", "project": "p", "name": "nope", "record": "Night Drive"}, tmp_path)["error"]
    assert "which record" in ST.handle({"action": "close", "project": "p", "name": "verse-guitar"}, tmp_path)["error"]


def test_reference_holds_a_draft_against_one_song(heard, monkeypatch):
    tmp_path, proj, calls = heard
    monkeypatch.setattr(ST, "drafts", lambda slug, data_dir=None: [{"n": 3}])
    assert "no listening record" in ST.handle({"action": "reference", "project": "p", "record": "Song 1"}, tmp_path)["error"]
    mine = ST._draft_dir("p", 3, tmp_path) / "listening"
    mine.mkdir(parents=True)
    (mine / "record.json").write_text("{}")
    out = ST.handle({"action": "reference", "project": "p", "record": "Song 1"}, tmp_path)
    assert out["draft"] == 3 and out["reference"] == "reference: checked\n"
    assert calls[-1][5] == str(mine)
    assert "name one" in ST.handle({"action": "reference", "project": "p", "record": "Night Drive"}, tmp_path)["error"]


# Her tone against a record's guitars (Plans d5cf1e28): the song's other stem, made for the
# one comparison and never kept.

def test_tone_against_a_song_pulls_its_guitars_compares_and_keeps_no_stem(tmp_path, monkeypatch):
    import sys
    import listening as L
    fake = tmp_path / "orphic"
    fake.write_text(TONE.replace("#!/usr/bin/env python3", f"#!{sys.executable}"))
    fake.chmod(0o755)
    monkeypatch.setattr(ST, "ORPHIC", str(fake))
    monkeypatch.setattr(ST, "enabled", lambda: True)
    tracks = [{"id": f"x/{i}.flac", "artist": "Band", "album": "Night Drive", "title": f"Song {i}"} for i in (1, 2)]
    monkeypatch.setattr(L, "index", lambda *a, **k: tracks)
    recs = {t["title"]: tmp_path / "listening" / t["title"].replace(" ", "") for t in tracks}
    monkeypatch.setattr(L, "_ready", lambda t: recs.get(t["title"]))
    monkeypatch.setattr(L, "MUSIC_DIR", tmp_path / "music")
    calls = []

    def acousmatic(args, timeout=600):
        calls.append(args)
        out = Path(args[args.index("-o") + 1])
        (out / "stems").mkdir(parents=True)
        (out / "stems" / "other.flac").write_bytes(b"fLaC")
        return {"text": "done"}
    monkeypatch.setattr(ST, "_acousmatic", acousmatic)

    r = ST.handle({"action": "tone", "record": "Song 2", "chain": [{"plugin": "swankyamp"}]}, tmp_path)
    assert r["try"] == 1 and r["against"]["song"] == "Song 2" and r["against"]["stem_was_there"] is True
    a = calls[-1]
    assert a[0] == "listen" and a[1] == str(tmp_path / "music" / "x/2.flac")
    assert "--stems" in a and "--no-score" in a and "--offline" in a
    stem = Path(r["against"]["stem"])
    assert not stem.exists() and not stem.parent.parent.exists()      # the record's stems aren't kept
    kept = json.loads((tmp_path / "studio" / "tonebook" / "1" / "try.json").read_text())
    assert kept["against"]["gap_rms_db"] == 8.4 and kept["against"]["song"] == "Song 2"

    assert "name one" in ST.handle({"action": "tone", "record": "Night Drive"}, tmp_path)["error"]
    assert "nothing on my shelf" in ST.handle({"action": "tone", "record": "Nope"}, tmp_path)["error"]
    plain = ST.handle({"action": "tone"}, tmp_path)
    assert "against" not in plain and plain["try"] == 2 and len(calls) == 1


def test_tone_against_stops_before_the_probe_when_the_guitars_cant_be_pulled(tmp_path, monkeypatch):
    import listening as L
    monkeypatch.setattr(ST, "enabled", lambda: True)
    monkeypatch.setattr(L, "index", lambda *a, **k: [{"id": "a.flac", "artist": "B", "album": "C", "title": "D"}])
    monkeypatch.setattr(L, "_ready", lambda t: tmp_path / "rec")
    monkeypatch.setattr(ST, "_acousmatic", lambda args, timeout=600: {"error": "boom"})
    ran = []
    monkeypatch.setattr(ST, "_tone", lambda *a, **k: ran.append(a) or {"try": 1})
    r = ST.handle({"action": "tone", "record": "D"}, tmp_path)
    assert "couldn't pull the guitars out: boom" == r["error"] and not ran
