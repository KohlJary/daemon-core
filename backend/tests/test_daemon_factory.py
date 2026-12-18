"""A daemon's own managers (daemon_factory.py, Plans da6eb8e8): built in its context,
each in its own place, never the process daemon's. Scratch Chroma, scratch DATA_DIR,
the test database; a made-up daemon ("wren")."""
from pathlib import Path

import pytest

import daemon_context
import daemon_factory
from daemon_context import DaemonState, DaemonStateMissing


@pytest.fixture(autouse=True)
def _own_is_cass(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)


@pytest.fixture
def wren(tmp_path):
    return daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))


def test_the_process_daemon_is_never_rebuilt(tmp_path):
    with pytest.raises(daemon_factory.ProcessDaemon):
        daemon_factory.build("cass", persist_dir=str(tmp_path))


def test_each_manager_lands_in_wrens_own_place(wren):
    from config import DATA_DIR
    from database import get_daemon_id
    own = Path(DATA_DIR)
    mine = own / "daemons" / "wren"
    assert wren["daemon_id"] != get_daemon_id()
    with daemon_context.use("wren"):
        assert wren["daemon_id"] == get_daemon_id()
    assert wren["memory"]._core.collection_name == "cass_memory__wren"
    assert wren["marker_store"].collection_name.endswith("__wren")
    assert Path(wren["self_model_graph"].storage_path).resolve() == (mine / "cass" / "self_model_graph.json").resolve()
    assert Path(wren["user_manager"].storage_dir) == mine / "users"
    for k in ("self_manager", "goal_manager", "conversation_manager", "thread_manager", "question_manager"):
        assert getattr(wren[k], "daemon_id", None) in (None, wren["daemon_id"]), k
    assert wren["self_manager"].daemon_id == wren["daemon_id"]
    assert wren["conversation_manager"].daemon_id == wren["daemon_id"]


def test_her_graph_starts_empty_not_seeded_from_disk(wren):
    assert wren["self_model_graph"].get_stats()["total_nodes"] == 0


def test_memories_dont_cross(wren, tmp_path):
    from memory.core import MemoryCore
    own = MemoryCore(persist_dir=str(tmp_path / "chroma"))
    wren["memory"]._core.collection.add(ids=["w"], documents=["wren saw swifts"], metadatas=[{"k": "v"}])
    assert own.collection.get()["ids"] == []
    assert wren["memory"]._core.collection.get()["ids"] == ["w"]


def test_registered_she_gets_her_own_and_nothing_she_wasnt_given(tmp_path):
    base = {"memory": "the process daemon's memory", "agent_client": "the process daemon's client",
            "tts_enabled": False}
    state = DaemonState(base, scoped={"memory", "agent_client", "self_manager"})
    got = daemon_factory.register("wren", persist_dir=str(tmp_path / "chroma"), state=state)
    assert "wren" in state.registered()
    assert state["memory"] == "the process daemon's memory", "outside her context: unchanged"
    with daemon_context.use("wren"):
        assert state["memory"] is got["memory"]
        assert state["tts_enabled"] is False, "process-wide settings are shared"
        with pytest.raises(DaemonStateMissing):
            state["agent_client"]


def test_building_her_writes_nothing_outside_her_own_folder(tmp_path):
    from config import DATA_DIR
    own = Path(DATA_DIR)

    def files():
        return {p for p in own.rglob("*") if p.is_file() and "daemons" not in p.relative_to(own).parts[:1]}
    before = files()
    daemon_factory.build("wren", persist_dir=str(tmp_path / "chroma"))
    assert files() == before


def test_a_user_manager_built_in_her_context_is_hers(tmp_path):
    """Plans ca1eb782: UserManager's own default and get_user_manager() follow the context."""
    from config import DATA_DIR
    import users
    assert users.UserManager().storage_dir == Path(DATA_DIR) / "users"
    own = users.get_user_manager()
    with daemon_context.use("wren"):
        um = users.UserManager()
        assert um.storage_dir == Path(DATA_DIR) / "daemons" / "wren" / "users"
        mine = users.get_user_manager()
        assert mine is not own and mine.daemon_id == um.daemon_id != own.daemon_id
        assert users.get_user_manager() is mine
    assert users.get_user_manager() is own


def test_her_startup_stores_are_hers_too(wren):
    """Plans ca1eb782: the stores main_sdk builds once at startup with DATA_DIR passed in
    (wiki, research schedules, interviews) get their own place for another daemon."""
    from config import DATA_DIR
    mine = Path(DATA_DIR) / "daemons" / "wren"
    assert Path(wren["wiki_storage"].wiki_root) == mine / "wiki"
    assert (mine / "wiki" / ".git").is_dir(), "its own wiki history, not hers"
    assert wren["wiki_retrieval"].wiki is wren["wiki_storage"]
    assert wren["research_scheduler"]._daemon_id == wren["daemon_id"]
    assert wren["interview_analyzer"].analyses_dir == mine / "interviews" / "analyses"
    assert wren["protocol_manager"].storage_dir == mine / "interviews" / "protocols"


def test_interview_defaults_follow_the_context():
    """Built with no storage_dir: the process daemon's stay exactly DATA_DIR/interviews."""
    from config import DATA_DIR
    from interviews import InterviewAnalyzer
    from interviews.protocols import ProtocolManager
    assert ProtocolManager().storage_dir == Path(DATA_DIR) / "interviews" / "protocols"
    assert InterviewAnalyzer().analyses_dir == Path(DATA_DIR) / "interviews" / "analyses"
    with daemon_context.use("wren"):
        assert ProtocolManager().storage_dir == Path(DATA_DIR) / "daemons" / "wren" / "interviews" / "protocols"
        assert InterviewAnalyzer().analyses_dir == Path(DATA_DIR) / "daemons" / "wren" / "interviews" / "analyses"


def test_her_testing_stores_are_hers(wren):
    """Plans ca1eb782: fingerprints, probes, drift, rollback and the rest live under her
    own testing folder, wired to her own managers; rollback sees only her folder."""
    from config import DATA_DIR
    mine = Path(DATA_DIR) / "daemons" / "wren"
    t = mine / "testing"
    assert wren["rollback_manager"].data_dir == mine
    assert wren["rollback_manager"].storage_dir == t
    assert wren["longitudinal_test_manager"].storage_dir == t / "longitudinal"
    assert wren["memory_coherence_tests"].memory is wren["memory"]
    assert wren["consciousness_test_runner"].fingerprint_analyzer is wren["fingerprint_analyzer"]
    assert wren["drift_detector"].fingerprint_analyzer is wren["fingerprint_analyzer"]
