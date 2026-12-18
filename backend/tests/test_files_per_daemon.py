"""Each daemon's files in its own place (Plans ca1eb782), first batch: the self-model
graph and the self-model's fallback files. The process's own daemon keeps DATA_DIR,
so nothing of hers moves; another daemon gets DATA_DIR/daemons/<label>."""
from pathlib import Path

import pytest

import config
import daemon_context


@pytest.fixture(autouse=True)
def _scratch(monkeypatch, tmp_path):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


def test_data_dir(tmp_path):
    assert daemon_context.data_dir() == tmp_path
    assert daemon_context.data_dir("cass") == tmp_path
    assert daemon_context.data_dir("wren") == tmp_path / "daemons" / "wren"
    with daemon_context.use("wren"):
        assert daemon_context.data_dir() == tmp_path / "daemons" / "wren"
    with pytest.raises(ValueError):
        daemon_context.data_dir("../x")


def test_house_up_daemon_keeps_data_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("CASS_DAEMON_LABEL", "juniper")
    assert daemon_context.data_dir() == tmp_path
    assert daemon_context.data_dir("cass") == tmp_path / "daemons" / "cass"


def test_self_model_graph_per_daemon(tmp_path):
    from self_model_graph import get_self_model_graph
    own = get_self_model_graph()
    with daemon_context.use("wren"):
        wren = get_self_model_graph()
    assert own is not wren
    assert Path(own.storage_path) == (tmp_path / "cass" / "self_model_graph.json").resolve()
    assert Path(wren.storage_path) == (tmp_path / "daemons" / "wren" / "cass" / "self_model_graph.json").resolve()
    assert own._node_collection_name == "self_model_graph_nodes"
    assert wren._node_collection_name == "self_model_graph_nodes__wren"


def test_wakes_workspace_workshop_and_credentials(tmp_path):
    import json
    import workshop
    from agent_loop import wakes, workspace
    own = (wakes.default_path(), workspace.default_root(), workshop.root())
    assert own == (tmp_path / "agent_loop" / "wakes.json", tmp_path / "workspace", tmp_path / "workshop")
    (tmp_path / "github").mkdir()
    (tmp_path / "github" / "credentials.json").write_text(json.dumps({"token": "own"}))
    assert workshop._credentials()["token"] == "own"
    with daemon_context.use("wren"):
        w = tmp_path / "daemons" / "wren"
        assert (wakes.default_path(), workspace.default_root(), workshop.root()) == (
            w / "agent_loop" / "wakes.json", w / "workspace", w / "workshop")
        with pytest.raises(FileNotFoundError):
            workshop._credentials()          # never the process daemon's token



def test_batch_3_the_daemons_own_small_stores(tmp_path, monkeypatch):
    """Letters, commitments, the self-account, the hold, reach-out, the daybook, place
    days, plan areas, mixtapes, talk, happenings, listening, the panel, world events,
    lately and journal tasks: the process daemon's paths are today's; another daemon's
    are under its own folder, never hers."""
    import commitments, daybook, happenings, journal_tasks, lately, letters, listening
    import mixtape_turn, panel, place_days, plan_areas, reach_out, self_account
    import self_model_hold, talk, world_events
    monkeypatch.setattr(self_model_hold, "DATA_DIR_OVERRIDE", None)

    def paths():
        return [
            letters._path(None), commitments._path(), self_account._data_dir(),
            self_model_hold._dir(), reach_out._preference_path(),
            daybook._data_dir(None), place_days._store_path(), plan_areas._path(),
            mixtape_turn._data_dir(), talk._root(), happenings._dir(), listening._root(),
            panel._dir(), world_events._dir(), lately._data_dir(None),
            journal_tasks._get_data_dir(),
        ]

    own = paths()
    assert all(Path(p).is_relative_to(tmp_path) for p in own)
    assert not any(Path(p).is_relative_to(tmp_path / "daemons") for p in own)
    with daemon_context.use("wren"):
        wren = paths()
    w = tmp_path / "daemons" / "wren"
    assert [Path(p).relative_to(w) for p in wren] == [Path(p).relative_to(tmp_path) for p in own]


def test_left_off_reads_only_this_daemons_session_logs(tmp_path):
    """Where she left off is read from the daemon's own session logs: another daemon
    never gets her note as its own."""
    import json
    from datetime import datetime
    from agent_loop.session import left_off
    day = tmp_path / "session_logs" / "curiosity" / "2026-12-16"
    day.mkdir(parents=True)
    (day / "010000_x.json").write_text(json.dumps(
        {"started_at": "2026-12-16T01:00:00", "pick_up_next": "the Discipline sketch"}))
    now = datetime(2026, 12, 16, 9)
    assert "the Discipline sketch" in left_off("curiosity", now=now)
    with daemon_context.use("wren"):
        assert left_off("curiosity", now=now) is None


def test_images_music_studio_per_daemon(tmp_path, monkeypatch):
    """Batch 5: generated images, music, the studio, the music log and Apelles's
    paintings. The process daemon's paths are exactly DATA_DIR's as before."""
    import music_log
    import studio
    from art_study import apelles_hands
    from image_generation import comfyui_client
    from music import music_client as mc

    monkeypatch.setattr(mc, "_music_client", None)
    monkeypatch.setattr(mc, "_other_music_clients", {})
    monkeypatch.setenv("IMAGE_OUTPUT_DIR", str(tmp_path / "override"))
    w = tmp_path / "daemons" / "wren"

    own_music = mc.get_music_client()
    assert own_music.output_dir == tmp_path / "music"
    assert comfyui_client.ComfyUIClient().output_dir == str(tmp_path / "override")
    assert studio._root() == tmp_path / "studio"
    assert music_log._data() == tmp_path
    assert apelles_hands._images_root() == tmp_path / "images" / "apelles"

    with daemon_context.use("wren"):
        wren_music = mc.get_music_client()
        assert wren_music is not own_music and wren_music is mc.get_music_client()
        assert wren_music.output_dir == w / "music"
        # The env override is the process daemon's; wren's images stay in its folder.
        assert comfyui_client.ComfyUIClient().output_dir == str(w / "images")
        assert studio._root() == w / "studio"
        assert music_log._data() == w
        assert apelles_hands._images_root() == w / "images" / "apelles"
    assert mc.get_music_client() is own_music
