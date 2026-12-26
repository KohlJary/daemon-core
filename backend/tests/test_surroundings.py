"""Around you (surroundings.py): measured lines about where a daemon is. Fake /proc,
/sys/class/hwmon, broker status and organ state only; nothing of a real daemon's."""
import json
from datetime import datetime, timedelta, timezone

import pytest

import features
import surroundings as S


@pytest.fixture(autouse=True)
def _fresh_cache():
    S._cache.update(at=0.0, text=None)
    yield
    S._cache.update(at=0.0, text=None)


def _machine(tmp_path, load="0.5 0.4 0.3 1/100 1", up="200000.0 1.0", sensors=(("gigabyte_wmi", 38000),)):
    proc = tmp_path / "proc"; proc.mkdir()
    (proc / "uptime").write_text(up)
    (proc / "loadavg").write_text(load)
    hw = tmp_path / "hwmon"; hw.mkdir()
    for i, (name, milli) in enumerate(sensors):
        d = hw / f"hwmon{i}"; d.mkdir()
        (d / "name").write_text(name)
        (d / "temp1_input").write_text(str(milli))
    return str(proc), str(hw)


def test_the_machine_line_says_up_busy_and_warm(tmp_path):
    proc, hw = _machine(tmp_path, sensors=(("nvme", 55850), ("gigabyte_wmi", 38000), ("acpitz", 16800)))
    line = S.machine_line(proc, hw, cores=8)
    assert "up 2 days" in line and "quiet" in line
    assert "the board is at 38°C, the drive is at 56°C" in line
    assert "17" not in line   # the ACPI zone's fixed number isn't a temperature of anything


def test_how_busy_reads_from_load_per_core(tmp_path):
    proc, hw = _machine(tmp_path, load="7.5 7 7 1/1 1")
    assert "working hard" in S.machine_line(proc, hw, cores=8)


def test_nothing_readable_means_no_machine_line(tmp_path):
    assert S.machine_line(str(tmp_path / "nope"), str(tmp_path / "nope"), cores=4) is None


def test_the_gpu_line_from_broker_status():
    assert S.gpu_line(lambda: {"running": {"kind": "music", "requester": "eris"}, "queue": [{}, {}]}) == \
        "The house's GPU is working on music for eris, with 2 jobs waiting."
    assert S.gpu_line(lambda: {"resident_llm": "qwen3-14b"}) == "The house's GPU is idle, holding qwen3-14b."
    assert S.gpu_line(lambda: (_ for _ in ()).throw(OSError("down"))) is None


def test_the_rooms_line_says_where_not_who(tmp_path):
    now = datetime(2026, 12, 26, 18, 0, tzinfo=timezone.utc)
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"presence": {
        "jaryk": {"at": (now - timedelta(minutes=12)).isoformat(), "kind": "channel", "place_label": "#workshop"},
        "eris": {"at": (now - timedelta(hours=2)).isoformat(), "kind": "dm", "place_label": "DM with @eris"},
        "old": {"at": (now - timedelta(days=3)).isoformat(), "kind": "channel", "place_label": "#attic"},
    }}))
    line = S.rooms_line(state, now)
    assert line == "In the house's rooms you can read, someone last wrote: #workshop 12 min ago, a DM 2 h ago."
    assert "jaryk" not in line and "eris" not in line and "#attic" not in line


def test_the_lever_is_on_by_default_and_off_means_nothing(levers, monkeypatch):
    assert features.LEVERS["around_you"].default is True
    monkeypatch.setattr(S, "machine_line", lambda: "You run on the house's machine: it's quiet.")
    for name in ("weather_line", "gpu_line", "games_line", "rooms_line"):
        monkeypatch.setattr(S, name, lambda: None)
    with levers(around_you=False):
        assert S.section(force=True) is None
    with levers(around_you=True):
        text = S.section(force=True)
    assert text.startswith("## Around you") and "not imagined" in text and "it's quiet" in text


def test_a_broken_source_is_left_out_not_guessed(levers, monkeypatch):
    def boom():
        raise RuntimeError("sensor gone")
    monkeypatch.setattr(S, "machine_line", boom)
    monkeypatch.setattr(S, "gpu_line", lambda: "The house's GPU is idle.")
    for name in ("weather_line", "games_line", "rooms_line"):
        monkeypatch.setattr(S, name, lambda: None)
    with levers(around_you=True):
        text = S.section(force=True)
    assert "GPU is idle" in text and "machine" not in text


def test_it_is_cached_between_turns(levers, monkeypatch):
    calls = []
    monkeypatch.setattr(S, "machine_line", lambda: calls.append(1) or "x")
    for name in ("weather_line", "gpu_line", "games_line", "rooms_line"):
        monkeypatch.setattr(S, name, lambda: None)
    with levers(around_you=True):
        S.section(); S.section()
    assert calls == [1]


def test_games_line_only_for_levers_that_are_on(levers):
    with levers(dwarf_fortress=True, games=False):
        assert S.games_line(df=lambda: True) == "Dwarf Fortress is running."
    with levers(dwarf_fortress=False, games=True):
        assert S.games_line(term=lambda: False) == "The roguelikes are all in use."
    with levers(dwarf_fortress=False, games=False):
        assert S.games_line() is None


def test_it_reaches_a_public_room_turn():
    import continuous_context as cc
    assert "around_you" in cc.PUBLIC_SECTIONS and cc.SECTION_LEVERS["around_you"] == "around_you"
    assert "## Around you" in cc._assemble_turn_prompt({"temporal": "t", "around_you": "## Around you\n- x"})


def test_the_weather_line_has_the_weather_and_not_the_town():
    from types import SimpleNamespace
    w = SimpleNamespace(current_weather="Overcast , 37°F", server_location="Somewhere, NY")
    assert S.weather_line(w) == "Outside the house it's overcast, 37°F."
    assert S.weather_line(SimpleNamespace(current_weather=None)) is None
