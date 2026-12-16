"""Memory per daemon (Plans c4eca5d2): each daemon's Chroma collections are its own.
The process's own daemon keeps the plain names (cass_memory, cass_markers,
self_model_graph_nodes), so nothing of hers moves; another daemon gets its own
collections in the same store. Scratch Chroma only."""
import pytest

import daemon_context
from daemon_context import collection_name


@pytest.fixture(autouse=True)
def _own_is_cass(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)


def test_names():
    assert collection_name("cass_memory") == "cass_memory"
    assert collection_name("cass_memory", "cass") == "cass_memory"
    assert collection_name("cass_memory", "wren") == "cass_memory__wren"
    with daemon_context.use("wren"):
        assert collection_name("cass_memory") == "cass_memory__wren"
        assert collection_name("cass_memory", "cass") == "cass_memory"
    with daemon_context.use("cass"):
        assert collection_name("cass_memory") == "cass_memory"
    with pytest.raises(ValueError):
        collection_name("cass_memory", "../evil")


def test_a_house_up_daemon_keeps_the_plain_names(monkeypatch):
    monkeypatch.setenv("CASS_DAEMON_LABEL", "juniper")
    assert collection_name("cass_memory") == "cass_memory"
    assert collection_name("cass_memory", "juniper") == "cass_memory"
    assert collection_name("cass_memory", "cass") == "cass_memory__cass"


def test_two_daemons_memories_dont_mix(tmp_path):
    from memory.core import MemoryCore
    own = MemoryCore(persist_dir=str(tmp_path))
    wren = MemoryCore(persist_dir=str(tmp_path), daemon_label="wren")
    assert own.collection_name == "cass_memory"
    assert wren.collection_name == "cass_memory__wren"
    own.collection.add(ids=["a"], documents=["the process daemon's own memory"], metadatas=[{"k": "v"}])
    wren.collection.add(ids=["b"], documents=["wren's own memory"], metadatas=[{"k": "v"}])
    assert own.collection.get()["ids"] == ["a"]
    assert wren.collection.get()["ids"] == ["b"]
    wren.clear()                                  # clearing one never touches the other
    assert wren.count() == 0 and own.count() == 1
    with daemon_context.use("wren"):
        built_in_context = MemoryCore(persist_dir=str(tmp_path))
    assert built_in_context.collection_name == "cass_memory__wren"


def test_markers_and_graph_nodes_per_daemon(tmp_path):
    import chromadb
    from markers import MarkerStore
    from self_model_graph import SelfModelGraph
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    assert MarkerStore(client=client).collection_name == "cass_markers"
    assert MarkerStore(client=client, daemon_label="wren").collection_name == "cass_markers__wren"
    g_own = SelfModelGraph(storage_path=str(tmp_path / "own.json"), chroma_persist_dir=str(tmp_path / "chroma"))
    g_wren = SelfModelGraph(storage_path=str(tmp_path / "wren.json"),
                            chroma_persist_dir=str(tmp_path / "chroma"), daemon_label="wren")
    assert g_own._node_collection_name == "self_model_graph_nodes"
    assert g_wren._node_collection_name == "self_model_graph_nodes__wren"
    if g_wren._node_collection is not None:
        assert g_wren._node_collection.name == "self_model_graph_nodes__wren"
