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
