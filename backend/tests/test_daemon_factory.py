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
    base = {"memory": "the process daemon's memory", "process_inline_tags": "the process daemon's helper",
            "tts_enabled": False}
    state = DaemonState(base, scoped={"memory", "process_inline_tags", "self_manager"})
    got = daemon_factory.register("wren", persist_dir=str(tmp_path / "chroma"), state=state)
    assert "wren" in state.registered()
    assert state["memory"] == "the process daemon's memory", "outside her context: unchanged"
    with daemon_context.use("wren"):
        assert state["memory"] is got["memory"]
        assert state["tts_enabled"] is False, "process-wide settings are shared"
        with pytest.raises(DaemonStateMissing):
            state["process_inline_tags"]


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


def test_her_llm_clients_say_her_name_and_id(wren):
    """Plans da6eb8e8: her own clients, named for her and keyed to her id, so the
    kernel they build is hers; never the process daemon's client."""
    from database import get_daemon_id
    client = wren["agent_client"]
    assert client is not None
    assert client.daemon_name == "Wren"
    assert client.daemon_id == wren["daemon_id"] != get_daemon_id()


def test_a_daemon_built_without_a_name_is_called_by_its_label(tmp_path):
    juniper = daemon_factory.build("juniper", persist_dir=str(tmp_path / "chroma"))
    assert juniper["agent_client"].daemon_name == "Juniper"


def test_her_tool_context_carries_only_her_managers(wren):
    """Every manager in her tool context is one the factory built for her; the ones
    it doesn't build yet are None, never the process daemon's."""
    import dataclasses
    ctx = wren["create_tool_context"](user_id="u1", user_name="Sam", scope="public")
    assert ctx.daemon_id == wren["daemon_id"]
    assert (ctx.user_id, ctx.user_name, ctx.scope) == ("u1", "Sam", "public")
    hers = {id(v) for v in wren.values()}
    plain = {"scope", "user_id", "user_name", "conversation_id", "project_id", "daemon_id", "storage_dir"}
    for f in dataclasses.fields(ctx):
        value = getattr(ctx, f.name)
        if f.name in daemon_factory.TOOL_CONTEXT_NOT_BUILT:
            assert value is None, f.name
        elif f.name.endswith("_getter") and value is not None:
            assert id(value()) in hers, f.name
        elif f.name not in plain:
            assert value is None or id(value) in hers, f.name
    assert ctx.memory is wren["memory"]
    assert ctx.graph is wren["self_model_graph"]
    from config import DATA_DIR
    assert ctx.storage_dir == Path(DATA_DIR) / "daemons" / "wren" / "testing"


def test_registered_her_tool_context_and_client_are_hers(tmp_path):
    base = {"agent_client": "the process daemon's client",
            "create_tool_context": "the process daemon's factory"}
    state = DaemonState(base, scoped={"agent_client", "create_tool_context", "process_inline_tags"})
    got = daemon_factory.register("wren", persist_dir=str(tmp_path / "chroma"), state=state)
    with daemon_context.use("wren"):
        assert state["agent_client"] is got["agent_client"]
        assert state["create_tool_context"] is got["create_tool_context"]
        with pytest.raises(DaemonStateMissing):
            state["process_inline_tags"]
    assert state["agent_client"] == "the process daemon's client"


def test_her_self_model_tools_read_her_graph_not_the_process_daemons(wren, monkeypatch):
    """The self-model and metacognitive handlers opened the graph at the process's
    DATA_DIR, so in her context they read the process daemon's self-model. They
    follow the context now (the same file as before for the process daemon)."""
    from config import DATA_DIR
    from self_model_graph import get_self_model_graph
    from handlers import self_model as sm, metacognitive
    own = get_self_model_graph()
    assert own is get_self_model_graph(Path(DATA_DIR)), "the process daemon's file is unchanged"
    stats = {**wren["self_model_graph"].get_stats(), "total_nodes": 4242}
    monkeypatch.setattr(wren["self_model_graph"], "get_stats", lambda: stats)
    with daemon_context.use("wren"):
        assert get_self_model_graph() is wren["self_model_graph"]
        assert metacognitive._graph() is wren["self_model_graph"]
        got = sm._handle_get_graph_stats({}, wren["create_tool_context"]())
    assert "4242" in got["result"]
    assert own is not wren["self_model_graph"]


def test_she_gets_only_the_executors_that_read_her_tool_context(wren):
    """Nothing that sends as the process daemon or carries its accounts; a tool whose
    executor is off answers plainly instead of running as someone else."""
    import asyncio
    from handlers import execute_tool_batch
    assert set(wren["tool_executors"]) == set(daemon_factory.OTHER_DAEMON_EXECUTORS)
    for off in ("outreach", "email", "discord", "babelr", "social", "home_assistant",
                "direct_message", "person_lookup", "self_account", "state_query"):
        assert off not in wren["tool_executors"], off
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "send_email", "input": {}}], ctx, wren["tool_executors"]))
    assert out[0]["is_error"] and "No executor registered" in out[0]["result"]


def test_her_self_model_tools_write_her_graph(wren):
    """The self-model executor, on her own self-model: an observation she records lands
    in her graph and her profile, never the process daemon's."""
    import asyncio
    from handlers import execute_tool_batch
    from self_model_graph import get_self_model_graph
    own = get_self_model_graph()
    before = own.get_stats()["total_nodes"]
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "record_self_observation",
              "input": {"observation": "I like the sound of rain on tin", "category": "preference"}},
             {"id": "t2", "tool": "review_self_model", "input": {"focus": "observations"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert not out[1]["is_error"], out[1]["result"]
    assert "rain on tin" in out[1]["result"]
    assert wren["self_model_graph"].get_stats()["total_nodes"] >= 1
    assert own.get_stats()["total_nodes"] == before
    assert "rain on tin" not in str(own.to_dict() if hasattr(own, "to_dict") else "")


def test_her_self_model_tools_that_act_through_another_daemons_accounts_are_off(wren, monkeypatch):
    """reach_out (the process daemon's partner and accounts), request_architectural_change
    (a Plans post as the process daemon) and modify_tool_access (the process-wide
    blacklist) are refused before any handler runs."""
    import asyncio
    from handlers import execute_tool_batch
    from handlers import self_model as sm
    ran = []
    for name in daemon_factory.SELF_MODEL_TOOLS_OFF:
        monkeypatch.setitem(sm.TOOL_HANDLERS, name, lambda i, c, n=name: ran.append(n) or {"success": True})
    ctx = wren["create_tool_context"]()
    calls = [{"id": f"t{i}", "tool": n, "input": {"reason": "x", "message": "hi", "title": "t"}}
             for i, n in enumerate(daemon_factory.SELF_MODEL_TOOLS_OFF)]
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(calls, ctx, wren["tool_executors"]))
    assert ran == []
    for r in out:
        assert r["is_error"] and "isn't available to this daemon" in r["result"], r


def test_her_conversations_dont_reach_the_process_daemons(wren):
    """ConversationManager looks conversations up by id alone. In her context, an id
    that isn't hers reads as missing and can't be written or deleted; her own work."""
    from conversations import ConversationManager
    own = ConversationManager()
    theirs = own.create_conversation(title="the process daemon's").id
    own.add_message(theirs, "user", "something private")
    mine_mgr = wren["conversation_manager"]
    with daemon_context.use("wren"):
        mine = mine_mgr.create_conversation(title="wren's").id
        assert mine_mgr.add_message(mine, "user", "hello")
        assert mine_mgr.load_conversation(mine).messages[0].content == "hello"
        assert mine_mgr.load_conversation(theirs) is None
        assert mine_mgr.add_message(theirs, "user", "planted") is False
        assert mine_mgr.get_recent_messages(theirs) == []
        assert mine_mgr.get_message_count(theirs) == 0
        assert mine_mgr.delete_conversation(theirs) is False
        assert theirs not in mine_mgr.get_idle_conversations_needing_summary(idle_minutes=-1, min_unsummarized=0)
    got = own.load_conversation(theirs)
    assert [m.content for m in got.messages] == ["something private"], "unchanged"
    assert own.load_conversation(mine) is not None, "the process daemon's manager doesn't check"


def test_her_goal_tool_runs_on_her_goals(wren):
    import asyncio
    from handlers import execute_tool_batch
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "list_working_questions", "input": {}}], ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]


def test_her_recall_searches_her_memory_only(wren, tmp_path):
    """recall runs on the tool context's memory: hers. A memory the process daemon
    holds isn't found from her context."""
    import asyncio
    from handlers import execute_tool_batch
    from memory.core import MemoryCore
    meta = {"type": "conversation", "timestamp": "2026-12-01T10:00:00"}
    MemoryCore(persist_dir=str(tmp_path / "chroma")).collection.add(
        ids=["own"], documents=["the lighthouse keeper's ledger"], metadatas=[meta])
    wren["memory"]._core.collection.add(ids=["w"], documents=["the orchard by the river"], metadatas=[meta])
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "recall", "input": {"about": "lighthouse ledger orchard river", "limit": 10}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "orchard" in out[0]["result"]
    assert "lighthouse" not in out[0]["result"]


def test_her_commitments_and_letters_are_kept_in_her_folder(wren, monkeypatch):
    """commitment and write_to_future_me write to the daemon's own folder (both stores
    follow the daemon context); the process daemon's files don't change."""
    import asyncio
    import features
    from config import DATA_DIR
    from handlers import execute_tool_batch
    monkeypatch.setattr(features, "is_enabled", lambda name, *a, **k: True)
    own = [Path(DATA_DIR) / "commitments" / "commitments.json", Path(DATA_DIR) / "letters" / "letters.json"]
    before = [f.read_text() if f.exists() else None for f in own]
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "commitment", "input": {"action": "add", "what": "water the orchard",
                                                          "for_whom": "the river"}},
             {"id": "t2", "tool": "write_to_future_me",
              "input": {"text": "Remember the swifts came back in April.", "in_days": 30}}],
            ctx, wren["tool_executors"]))
    for r in out:
        assert not r["is_error"], r["result"]
    mine = Path(DATA_DIR) / "daemons" / "wren"
    assert "water the orchard" in (mine / "commitments" / "commitments.json").read_text()
    assert "swifts" in (mine / "letters" / "letters.json").read_text()
    assert [f.read_text() if f.exists() else None for f in own] == before


def test_her_symbols_and_interests_are_hers(wren):
    """Symbols and interests are rows under the daemon's id; a symbol she adds isn't
    the process daemon's, and the process daemon's can't be reached by name from hers."""
    import asyncio
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from symbols import get_symbol_manager
    get_symbol_manager(get_daemon_id()).add_symbol(name="lighthouse", meaning="the process daemon's")
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "add_symbol", "input": {"name": "swift", "meaning": "returning"}},
             {"id": "t2", "tool": "explore_symbol", "input": {"symbol": "lighthouse"}},
             {"id": "t3", "tool": "list_interests", "input": {}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "No symbol found" in out[1]["result"]
    assert not out[2]["is_error"], out[2]["result"]
    assert get_symbol_manager(wren["daemon_id"]).get_by_name("swift") is not None
    assert get_symbol_manager(get_daemon_id()).get_by_name("swift") is None


def test_her_notes_about_a_person_are_hers(wren):
    """The person is shared (one PeopleDex entity); the notes aren't. Her user-model
    tools show her own observations, never the process daemon's about the same person,
    and she can't resolve the process daemon's contradiction by its id."""
    import asyncio
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from peopledex import PeopleDexManager
    from users import UserManager
    uid = UserManager().create_user(display_name="Rowan Test").user_id
    own = PeopleDexManager(daemon_id=get_daemon_id())
    theirs = own.add_observation_for_user(uid, "general", "keeps a lighthouse ledger")
    flagged = own.add_observation_for_user(uid, "contradiction", "says early, arrives late")
    ctx = wren["create_tool_context"](user_id=uid, user_name="Rowan Test")
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "record_user_observation",
              "input": {"user_id": uid, "observation": "plants orchards by rivers", "category": "interest"}},
             {"id": "t2", "tool": "review_user_observations", "input": {"user_id": uid}},
             {"id": "t3", "tool": "resolve_user_contradiction",
              "input": {"user_id": uid, "contradiction_id": flagged.id, "resolution": "not mine to say"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "orchards" in out[1]["result"]
    assert "lighthouse" not in out[1]["result"]
    assert out[2]["is_error"] or "not found" in out[2]["result"].lower(), out[2]["result"]
    entity = own.get_entity_by_user(uid)
    mine = {o.content for o in own.get_observations(entity.id, daemon_id=wren["daemon_id"])}
    assert mine == {"plants orchards by rivers"}
    assert [o.status for o in own.get_observations(entity.id, daemon_id=get_daemon_id())
            if o.id == flagged.id] != ["resolved"]
    assert theirs.content == "keeps a lighthouse ledger"


def test_her_cross_session_insights_go_in_her_memory(wren, tmp_path):
    import asyncio
    from handlers import execute_tool_batch
    from memory.core import MemoryCore
    ctx = wren["create_tool_context"](conversation_id="c-wren")
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "mark_cross_session_insight",
              "input": {"insight": "swifts return to the same eaves each April"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "swifts" in str(wren["memory"]._core.collection.get()["documents"])
    assert "swifts" not in str(MemoryCore(persist_dir=str(tmp_path / "chroma")).collection.get()["documents"])


def test_her_goal_manager_treats_anothers_goal_ids_as_missing(wren):
    """Lists were already hers; by-id reads and writes now are too. The process
    daemon's own manager is unchanged (unscoped)."""
    from database import get_daemon_id
    from unified_goals import UnifiedGoalManager
    own = UnifiedGoalManager(get_daemon_id())
    theirs = own.create_goal(title="keep the lighthouse lit", goal_type="work",
        description="A goal written for this test, long enough to pass the fifty-character rule.",
        completion_criteria=["the first thing is done", "the second thing is done"])
    gm = wren["goal_manager"]
    mine = gm.create_goal(title="plant the orchard", goal_type="work",
        description="A goal written for this test, long enough to pass the fifty-character rule.",
        completion_criteria=["the first thing is done", "the second thing is done"])
    assert gm.get_goal(theirs.id) is None
    assert gm.update_goal(theirs.id, title="renamed") is None
    assert gm.add_progress(theirs.id, {"kind": "note"}) is None
    assert gm.abandon_goal(theirs.id, "not mine") is None
    assert gm.delete_goal(theirs.id) is False
    assert gm.add_goal_link(mine.id, theirs.id, "depends_on") is False
    assert gm.link_stakeholder(theirs.id, "e1", "contact") is False
    assert gm.get_stakeholders(theirs.id) == []
    after = own.get_goal(theirs.id)
    assert after.title == "keep the lighthouse lit" and after.status == theirs.status and not after.progress
    assert gm.update_goal(mine.id, title="plant the orchard by the river").title.endswith("river")
    assert own.get_goal(mine.id) is not None


def test_her_stakeholder_and_activity_tools_run_on_her_own(wren):
    import asyncio
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from unified_goals import UnifiedGoalManager
    theirs = UnifiedGoalManager(get_daemon_id()).create_goal(title="keep the lighthouse lit", goal_type="work",
        description="A goal written for this test, long enough to pass the fifty-character rule.",
        completion_criteria=["the first thing is done", "the second thing is done"])
    mine = wren["goal_manager"].create_goal(title="plant the orchard", goal_type="work",
        description="A goal written for this test, long enough to pass the fifty-character rule.",
        completion_criteria=["the first thing is done", "the second thing is done"])
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "link_stakeholder",
              "input": {"goal_id": mine.id, "person_name": "Rowan Orchard", "role": "contact"}},
             {"id": "t2", "tool": "link_stakeholder",
              "input": {"goal_id": theirs.id, "person_name": "Rowan Orchard", "role": "contact"}},
             {"id": "t3", "tool": "get_recent_activity", "input": {}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert out[1]["is_error"] or "not found" in out[1]["result"].lower(), out[1]["result"]
    assert not out[2]["is_error"], out[2]["result"]
    assert wren["goal_manager"].get_stakeholders(mine.id)
    assert UnifiedGoalManager(get_daemon_id()).get_stakeholders(theirs.id) == []


def test_her_dreams_are_hers(wren):
    """The dream tool's manager follows the context: the process daemon's dreams are
    neither listed nor recallable from hers."""
    import asyncio
    from database import get_daemon_id
    from dreaming.integration import DreamManager
    from handlers import execute_tool_batch
    ex = lambda text: [{"speaker": "dreamer", "text": text}]
    theirs = DreamManager(get_daemon_id()).store_dream(ex("a lighthouse in the fog"), {})
    mine = DreamManager(wren["daemon_id"]).store_dream(ex("an orchard under swifts"), {})
    from handlers.dreams import get_dream_manager
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        assert get_dream_manager()._daemon_id == wren["daemon_id"]
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "list_dreams", "input": {"limit": 50}},
             {"id": "t2", "tool": "recall_dream", "input": {"dream_id": theirs}},
             {"id": "t3", "tool": "add_dream_reflection",
              "input": {"dream_id": theirs, "reflection": "not mine"}}],
            ctx, wren["tool_executors"]))
    assert mine in out[0]["result"] and theirs not in out[0]["result"], out[0]["result"]
    assert out[1]["is_error"] or "no dream found" in out[1]["result"].lower(), out[1]["result"]
    assert "not mine" not in str(DreamManager(get_daemon_id()).get_dream(theirs))


def test_her_calendar_and_tasks_are_hers(wren):
    """Events and tasks are rows under her daemon id: hers land there, and the process
    daemon's for the same person aren't found from her context."""
    import asyncio
    from datetime import datetime, timedelta
    from calendar_manager import CalendarManager
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from task_manager import TaskManager
    from users import UserManager
    uid = UserManager().create_user(display_name="Rowan Calendar").user_id
    soon = datetime.now() + timedelta(days=1)
    CalendarManager(get_daemon_id()).create_event(uid, "lighthouse inspection", soon)
    TaskManager(get_daemon_id()).add(uid, "oil the lighthouse lamp")
    ctx = wren["create_tool_context"](user_id=uid)
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "create_event",
              "input": {"title": "orchard walk", "start_time": soon.isoformat()}},
             {"id": "t2", "tool": "add_task", "input": {"description": "graft the pear tree"}},
             {"id": "t3", "tool": "search_events", "input": {"query": "lighthouse"}},
             {"id": "t4", "tool": "list_tasks", "input": {}}],
            ctx, wren["tool_executors"]))
    for r in out[:2]:
        assert not r["is_error"], r["result"]
    assert "inspection" not in out[2]["result"]
    assert "pear" in out[3]["result"] and "lamp" not in out[3]["result"], out[3]["result"]
    assert [e.title for e in CalendarManager(wren["daemon_id"]).search_events(uid, "orchard")] == ["orchard walk"]
    assert not CalendarManager(get_daemon_id()).search_events(uid, "orchard")
    assert wren["calendar_manager"] is ctx.calendar_manager and wren["task_manager"] is ctx.task_manager


def test_her_roadmap_items_and_milestones_are_hers(wren):
    """A roadmap item of the process daemon's is missing to her, by id and through
    links; her milestones file is in her own folder, not the process daemon's."""
    import asyncio
    from config import DATA_DIR
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from roadmap import RoadmapManager
    own = RoadmapManager(get_daemon_id())
    theirs = own.create_item(title="relight the lighthouse")
    rm = wren["roadmap_manager"]
    mine = rm.create_item(title="plant the orchard")
    assert rm.load_item(theirs.id) is None
    assert rm.update_item(theirs.id, title="renamed") is None
    assert rm.delete_item(theirs.id) is False
    assert rm.add_link(mine.id, theirs.id, "depends_on") is None
    assert rm.get_item_links(theirs.id) == {"error": "Item not found"}
    assert own.load_item(theirs.id).title == "relight the lighthouse"
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "get_roadmap_item", "input": {"item_id": theirs.id}},
             {"id": "t2", "tool": "list_roadmap_items", "input": {}}],
            ctx, wren["tool_executors"]))
    assert out[0]["is_error"] or "not found" in out[0]["result"].lower(), out[0]["result"]
    assert "orchard" in out[1]["result"] and "lighthouse" not in out[1]["result"], out[1]["result"]
    assert rm._milestones_file == Path(DATA_DIR) / "daemons" / "wren" / "roadmap" / "milestones.json"
    assert own._milestones_file == Path(DATA_DIR) / "roadmap" / "milestones.json"


def test_her_schedule_requests_and_interview_protocols_are_hers(wren):
    """A schedule request of the process daemon's is missing to her (cancel can't reach
    it, list doesn't show it); her protocols are files in her folder; run_interview
    on a protocol that isn't hers finds nothing, so she calls no outside model."""
    import asyncio
    import json
    from config import DATA_DIR
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from interviews.protocols import ProtocolManager
    from research_scheduler import ResearchScheduler
    own = ResearchScheduler(daemon_id=get_daemon_id())
    theirs = own.request_session(focus_description="the lighthouse keepers' logs")["schedule_id"]
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "request_scheduled_research",
              "input": {"focus_description": "how swifts sleep on the wing"}},
             {"id": "t2", "tool": "cancel_schedule_request", "input": {"schedule_id": theirs}},
             {"id": "t3", "tool": "list_my_schedule_requests", "input": {}},
             {"id": "t4", "tool": "create_interview_protocol",
              "input": {"name": "orchard", "version": "1", "research_question": "what grows",
                        "context_framing": "a walk", "prompts": [{"id": "p1", "name": "one", "text": "hi"}]}},
             {"id": "t5", "tool": "run_interview", "input": {"protocol_id": "anything"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert out[1]["is_error"] and "not found" in out[1]["result"].lower(), out[1]["result"]
    assert "swifts" in out[2]["result"] and "lighthouse" not in out[2]["result"], out[2]["result"]
    assert own.schedules[theirs].status.value == "pending_approval"
    assert "swifts" not in json.dumps(ResearchScheduler(daemon_id=get_daemon_id()).list_my_requests())
    assert not out[3]["is_error"], out[3]["result"]
    assert out[4]["is_error"] and "protocol not found" in out[4]["result"].lower(), out[4]["result"]
    mine = Path(DATA_DIR) / "daemons" / "wren" / "interviews" / "protocols"
    assert [p.name for p in ProtocolManager(storage_dir=str(mine)).list_all()] == ["orchard"]
    assert "orchard" not in [p.name for p in ProtocolManager().list_all()]


def test_her_images_by_id_are_hers(wren, monkeypatch):
    """refine, variations and upscale look a source image up by id; from her context
    the process daemon's image is missing, before anything reaches ComfyUI."""
    import asyncio
    import uuid
    from database import get_daemon_id, get_db
    from handlers import image_generation as ig
    import image_generation.comfyui_client as cc

    class NoComfy:
        def __init__(self, *a, **k):
            raise AssertionError("reached ComfyUI")
    monkeypatch.setattr(cc, "ComfyUIClient", NoComfy)
    theirs = str(uuid.uuid4())
    with get_db() as conn:
        conn.execute("INSERT INTO generated_images (id, daemon_id, prompt, purpose, image_path, created_at)"
                     " VALUES (?, ?, 'a lighthouse', 'autonomous', '/nowhere.png', '2026-12-18')",
                     (theirs, get_daemon_id()))
    with daemon_context.use("wren"):
        for fn, extra in ((ig.handle_refine_image, {"prompt": "x"}),
                          (ig.handle_upscale_image, {})):
            got = asyncio.run(fn({"image_id": theirs, **extra}, daemon_id=wren["daemon_id"]))
            assert got.get("error", "").startswith("Image not found"), (fn.__name__, got)
    assert ig._by_id("SELECT 1 FROM generated_images", theirs, get_daemon_id()) == \
        ("SELECT 1 FROM generated_images WHERE id = ?", (theirs,))


def test_a_manager_built_without_an_id_in_her_context_is_hers():
    """The old fallback (the first daemons row) handed a second daemon another daemon's
    id; inside her context it's hers, and outside it's the first row, as before.

    "First row" is `SELECT id FROM daemons LIMIT 1`, which SQLite answers from the
    primary-key index: the smallest id, not the oldest row. So a daemon made here can
    be the first row by chance (it was, about 5 runs in 6); a row with the smallest
    possible id makes sure it isn't."""
    from database import default_daemon_id, get_daemon_id, get_db
    from calendar_manager import CalendarManager
    from research_scheduler import ResearchScheduler
    from task_manager import TaskManager
    zero = "00000000-0000-0000-0000-000000000000"
    get_daemon_id()
    with get_db() as conn:
        conn.execute("INSERT OR IGNORE INTO daemons (id, label, name, created_at) "
                     "VALUES (?, 'zz-first-row', 'First', '2026-01-01')", (zero,))
    try:
        with daemon_context.use("finch", "Finch"):
            finch = get_daemon_id()
        with get_db() as conn:
            first = conn.execute("SELECT id FROM daemons LIMIT 1").fetchone()[0]
        assert first != finch
        assert default_daemon_id() == first
        with daemon_context.use("finch", "Finch"):
            assert default_daemon_id() == finch
            assert TaskManager()._daemon_id == finch
            assert CalendarManager()._daemon_id == finch
            assert ResearchScheduler()._daemon_id == finch
        assert TaskManager()._daemon_id == first
    finally:
        with get_db() as conn:
            conn.execute("DELETE FROM daemons WHERE id = ?", (zero,))


def test_her_research_and_reflection_sessions_are_hers(wren, monkeypatch):
    """Research and solo reflection sessions are rows under her id: the process daemon's
    are missing to her, hers don't show for it. With no runner, autonomous research
    refuses and a reflection request on her $0 budget is refused, so no model is called."""
    import asyncio
    import json
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from research_session import ResearchSessionManager
    from solo_reflection import SoloReflectionManager
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    own_refl = SoloReflectionManager(get_daemon_id())
    own_refl.interrupt_session("test setup")
    own_refl.start_session(theme="the lighthouse at night")
    theirs_refl = own_refl.end_session(summary="the lamp turns").session_id
    own_res = ResearchSessionManager(get_daemon_id())
    if own_res.current_session and own_res.current_session.is_active():
        own_res.terminate_session("test setup")
    own_res.current_session = None
    theirs_res = own_res.start_session(focus_description="lighthouse keepers' logs")["session"]["session_id"]
    own_res.terminate_session("test done")
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "start_research_session",
              "input": {"focus_description": "how swifts sleep on the wing"}},
             {"id": "t2", "tool": "list_research_sessions", "input": {}},
             {"id": "t3", "tool": "initiate_autonomous_research", "input": {"topic": "swifts"}},
             {"id": "t4", "tool": "review_reflection_session", "input": {"session_id": theirs_refl}},
             {"id": "t5", "tool": "list_reflection_sessions", "input": {}},
             {"id": "t6", "tool": "request_solo_reflection", "input": {"theme": "orchards"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "swifts" in out[1]["result"] and theirs_res not in out[1]["result"], out[1]["result"]
    assert out[2]["is_error"] and "runner not available" in out[2]["result"].lower(), out[2]["result"]
    assert out[3]["is_error"] and "not found" in out[3]["result"].lower(), out[3]["result"]
    assert theirs_refl not in out[4]["result"], out[4]["result"]
    assert out[5]["is_error"] and "budget can't pay" in out[5]["result"], out[5]["result"]
    assert wren["reflection_manager"].get_active_session() is None
    assert "swifts" not in json.dumps(ResearchSessionManager(get_daemon_id()).list_sessions(limit=100))
    assert wren["research_session_manager"].get_session(theirs_res) is None
    assert ctx.research_session_manager is wren["research_session_manager"]
    assert ctx.reflection_manager is wren["reflection_manager"]


def test_her_world_context_is_hers_and_carries_no_ones_location(wren, tmp_path):
    """Her world observations go in her own self-model; her world context is her own
    rollups and observations. A person's location is stored per person, not per
    daemon, so she doesn't get it: not for whoever she's talking to, not by user id."""
    import asyncio
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from sources.world_state_source import WorldStateSource
    from users import UserManager
    uid = UserManager().create_user(display_name="Rowan Location").user_id
    WorldStateSource(get_daemon_id(), str(tmp_path)).update_user_location(uid, city="Lighthouse Point")
    assert wren["world_state_source"].get_user_location_summary(uid) == "Lighthouse Point", \
        "the store is shared; the executor is what withholds it"
    ctx = wren["create_tool_context"](user_id=uid)
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "record_world_observation",
              "input": {"observation": "the swifts came back early", "category": "trend"}},
             {"id": "t2", "tool": "get_world_context", "input": {}},
             {"id": "t3", "tool": "get_world_context", "input": {"user_id": uid}}],
            ctx, wren["tool_executors"]))
    for r in out:
        assert not r["is_error"], r["result"]
    for r in out[1:]:
        assert "Lighthouse Point" not in r["result"] and "User Location" not in r["result"], r["result"]
        assert "swifts came back early" in r["result"], r["result"]
    mine = [o.observation for o in wren["self_manager"].get_observations_by_category("world_awareness")]
    assert any("swifts" in o for o in mine)
    assert ctx.world_state_source is wren["world_state_source"]
    assert wren["world_state_source"]._daemon_id == wren["daemon_id"]


def test_her_budget_is_zero_until_her_own_cap_is_set(monkeypatch, tmp_path):
    """73e9c66e: a daemon with no cap of its own can't spend, and never gets the house's."""
    from scheduler.budget import TaskCategory
    monkeypatch.setenv("DAILY_BUDGET_USD", "50")
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    b = wren["budget_manager"]
    assert b.config.daily_budget_usd == 0.0
    assert b.config.emergency_reserve == 0.0
    assert not b.can_spend(TaskCategory.REFLECTION, 0.0001)
    assert not b.use_emergency_reserve(0.0001)
    assert b.tracker is wren["token_tracker"]


@pytest.mark.parametrize("raw,cap", [("", 0.0), ("abc", 0.0), ("-3", 0.0), ("0", 0.0), ("2.5", 2.5)])
def test_her_cap_reads_only_her_own_variable(monkeypatch, raw, cap):
    monkeypatch.setenv("DAILY_BUDGET_USD__MY_DAEMON", raw)
    assert daemon_factory.budget_cap_env("my-daemon") == "DAILY_BUDGET_USD__MY_DAEMON"
    assert daemon_factory.budget_cap("my-daemon") == cap


def test_with_her_own_cap_she_spends_against_her_own_ledger(monkeypatch, tmp_path):
    from scheduler.budget import TaskCategory
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "2")
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    b = wren["budget_manager"]
    assert b.config.daily_budget_usd == 2.0 and b.config.emergency_reserve == pytest.approx(0.2)
    assert b.can_spend(TaskCategory.REFLECTION, 0.1)
    assert b.tracker is wren["token_tracker"]


def test_at_her_zero_cap_even_a_free_task_is_refused(monkeypatch, tmp_path):
    """73e9c66e: $0 means nothing runs, not 'anything estimated at $0 runs'."""
    from scheduler.budget import TaskCategory
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    b = wren["budget_manager"]
    assert not b.can_spend(TaskCategory.REFLECTION, 0.0)
    assert not b.can_spend(TaskCategory.SYSTEM, 0.0)
    assert not b.use_emergency_reserve(0.0)


def test_her_scheduler_is_hers_built_and_not_started(wren):
    s = wren["synkratos"]
    assert s.budget is wren["budget_manager"] and s.token_tracker is wren["token_tracker"]
    assert s.daemon_id == wren["daemon_id"]
    assert s.strict_budget
    assert not s._running and s._loop_task is None
    assert s.system_tasks == {}


async def _one_tick(s, task, *, system):
    """Dispatch `task` through one pass of the scheduler's checks; report whether
    its handler ran."""
    import asyncio
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    if system:
        task.next_run = now
        s.system_tasks[task.task_id] = task
        await s._check_system_tasks(now)
    else:
        s.submit_task(task)
        await s._check_queue_tasks(now)
    await asyncio.sleep(0)
    await asyncio.sleep(0)


@pytest.mark.parametrize("system", [True, False])
async def test_a_critical_task_doesnt_get_past_her_zero_cap(monkeypatch, tmp_path, system):
    from scheduler.core import ScheduledTask, TaskPriority
    from scheduler.budget import TaskCategory
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    ran = []

    async def handler():
        ran.append(1)

    task = ScheduledTask(task_id="t1", name="t1", category=TaskCategory.REFLECTION,
                         priority=TaskPriority.CRITICAL, handler=handler,
                         estimated_cost_usd=0.0, interval_seconds=60 if system else None)
    await _one_tick(wren["synkratos"], task, system=system)
    assert ran == []


async def test_the_house_scheduler_still_lets_critical_through():
    """Unchanged for the process daemon: CRITICAL skips the gate there, as before."""
    from scheduler import Synkratos
    from scheduler.core import ScheduledTask, TaskPriority
    from scheduler.budget import BudgetConfig, BudgetManager, TaskCategory
    s = Synkratos(BudgetManager(BudgetConfig(daily_budget_usd=0.0, emergency_reserve=0.0)))
    assert not s.strict_budget
    ran = []

    async def handler():
        ran.append(1)

    task = ScheduledTask(task_id="t1", name="t1", category=TaskCategory.REFLECTION,
                         priority=TaskPriority.CRITICAL, handler=handler,
                         estimated_cost_usd=1.0, interval_seconds=60)
    await _one_tick(s, task, system=True)
    assert ran == [1]


async def test_her_scheduler_syncs_her_budget_even_when_heartbeat_owns_the_houses(monkeypatch, tmp_path):
    import asyncio
    from heartbeat import wiring
    monkeypatch.setattr(wiring, "owns", lambda job: job == "budget_sync")
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    s = wren["synkratos"]
    synced = []
    monkeypatch.setattr(s.budget, "sync_from_token_tracker", lambda: synced.append(1))
    monkeypatch.setattr(s, "TICK_INTERVAL", 0.01)
    await s.start()
    await asyncio.sleep(0.05)
    await s.stop()
    assert synced


def test_her_scheduler_events_go_to_her_bus(wren, monkeypatch):
    import state_bus
    seen = []

    class Bus:
        def emit_event(self, **kw):
            seen.append(kw)

    monkeypatch.setattr(state_bus, "get_state_bus", lambda did: seen.append(did) or Bus())
    wren["synkratos"]._emit_scheduler_event("scheduler.task_completed", {"task_id": "x"})
    assert seen[0] == wren["daemon_id"]


# --- her day-phase work queues (Plans ca1eb782) ---

def _unit():
    from scheduling.templates import WORK_TEMPLATES
    return next(iter(WORK_TEMPLATES.values())).instantiate()


def test_her_phase_queues_are_hers_and_kept_in_her_folder(wren):
    from config import DATA_DIR
    from scheduling import DayPhase
    q = wren["phase_queue_manager"]
    assert q.synkratos is wren["synkratos"] and q._daemon_id == wren["daemon_id"]
    assert q.daemon_label == "wren" and q._action_registry is wren["action_registry"]
    own = Path(DATA_DIR) / "phase_queues.json"
    before = own.read_bytes() if own.exists() else None
    assert q.queue_for_phase(_unit(), DayPhase.EVENING)
    assert (daemon_context.data_dir("wren") / "phase_queues.json").exists()
    assert (own.read_bytes() if own.exists() else None) == before


async def test_her_queued_work_never_goes_to_the_houses_heartbeat(wren, monkeypatch):
    """Heartbeat runs on the process daemon's budget gate; her work waits instead,
    since her own scheduler isn't running."""
    from heartbeat import wiring
    from scheduling import DayPhase
    sent = []
    monkeypatch.setattr(wiring, "owns", lambda name: True)
    monkeypatch.setattr(wiring, "submit", lambda *a, **k: sent.append(a) or True)
    q = wren["phase_queue_manager"]
    monkeypatch.setattr(q.synkratos, "submit_task", lambda t: sent.append(t))
    q.clear_queue(DayPhase.EVENING)   # the scratch DATA_DIR outlives one test
    q.queue_for_phase(_unit(), DayPhase.EVENING)
    await q._take_and_dispatch(DayPhase.EVENING)
    assert sent == []
    assert len(q.get_queue(DayPhase.EVENING)) == 1   # still queued, not marked done


async def test_the_houses_queue_still_goes_to_heartbeat(monkeypatch):
    """Unchanged for the process daemon."""
    from heartbeat import wiring
    from scheduling import DayPhase, PhaseQueueManager
    sent = []
    monkeypatch.setattr(wiring, "owns", lambda name: True)
    monkeypatch.setattr(wiring, "submit", lambda name, *a, **k: sent.append(name) or True)
    q = PhaseQueueManager()
    q.queue_for_phase(_unit(), DayPhase.EVENING)
    await q._take_and_dispatch(DayPhase.EVENING)
    assert len(sent) == 1 and q.get_queue(DayPhase.EVENING) == []


async def test_her_routines_are_read_in_her_context(wren, monkeypatch):
    from scheduling import DayPhase, routines
    seen = []
    monkeypatch.setattr(routines, "queue_due_phase",
                        lambda phase, pq: seen.append(daemon_context.data_dir()))
    await wren["phase_queue_manager"].dispatch_due(DayPhase.EVENING)
    assert seen == [daemon_context.data_dir("wren")]
    assert routines._path(None).parent.parent == daemon_context.data_dir()   # outside: the process's


def test_day_plans_follow_the_daemon_context():
    from config import DATA_DIR
    from scheduling import routines, day_balance, day_shape, day_recap
    assert routines._path(None) == Path(DATA_DIR) / "day_plans" / routines.ROUTINES_FILE
    with daemon_context.use("wren", "Wren"):
        theirs = daemon_context.data_dir()
        assert routines._path(None).parent.parent == theirs
        assert day_balance._dir(None).parent == theirs
        assert day_shape._path(None).parent.parent == theirs
        assert day_recap._data_dir(None) == theirs


def _running_session(monkeypatch, daemon_id):
    """One running session started under `daemon_id`, the way agent_loop.session starts it."""
    from datetime import datetime
    import agent_loop.felt as felt
    import agent_loop.wakes as wakes
    monkeypatch.setattr(felt, "_RUNNING", {"s1": (datetime.now(), 30)})
    monkeypatch.setattr(felt, "_OWNER", {"s1": daemon_id})
    monkeypatch.setattr(wakes, "live_now", lambda *a, **k: False)


def test_the_houses_session_doesnt_hold_her_queue(wren, monkeypatch):
    from database import get_daemon_id
    _running_session(monkeypatch, get_daemon_id())
    assert wren["phase_queue_manager"]._session_running() is False


def test_her_own_session_holds_her_queue(wren, monkeypatch):
    _running_session(monkeypatch, wren["daemon_id"])
    assert wren["phase_queue_manager"]._session_running() is True


def test_the_houses_queue_still_waits_on_any_session(wren, monkeypatch):
    """Unchanged for the process daemon: every running session holds its queue."""
    from database import get_daemon_id
    from scheduling import PhaseQueueManager
    q = PhaseQueueManager()
    for owner in (get_daemon_id(), wren["daemon_id"], None):
        _running_session(monkeypatch, owner)
        assert q._session_running() is True


def test_a_session_says_whose_it_is_until_it_ends(monkeypatch):
    import agent_loop.felt as felt
    monkeypatch.setattr(felt, "_RUNNING", {})
    monkeypatch.setattr(felt, "_OWNER", {})
    monkeypatch.setattr(felt, "_bus", lambda daemon_id: None)   # no state bus in this test
    felt.session_started("wren-id", "reflection", "s2", None, 30)
    assert felt.running(daemon_id="wren-id") == ["s2"] and felt.running(daemon_id="other") == []
    assert felt.running() == ["s2"]
    felt.session_ended(None, "reflection", "s2", "ok", None, 1.0, 1, 0)
    assert felt._OWNER == {} and felt.running(daemon_id="wren-id") == []


async def test_a_phase_change_checks_no_inbox_for_her(wren, monkeypatch):
    import asyncio
    import features
    from scheduling import DayPhase
    q = wren["phase_queue_manager"]
    checked = []
    monkeypatch.setattr(features, "is_enabled", lambda name: True)
    monkeypatch.setattr(q, "_check_email_on_phase_change", lambda *a, **k: checked.append(1))

    async def no_dispatch(*a, **k):
        return None
    monkeypatch.setattr(q, "_delayed_phase_dispatch", no_dispatch)

    class T:
        to_phase = DayPhase.EVENING
    await q.on_phase_changed(T())
    await asyncio.sleep(0)
    assert checked == []


# ---- her own solo reflection runner (daemon_reflection_runner) -------------------

def _no_model(monkeypatch, seen):
    """Stand in for the model: record whose context each call runs in, and answer
    nothing (so the loop ends on consecutive failures without a real call)."""
    import autonomy
    import daemon_reflection_runner as drr

    async def fake_call(self, system_prompt, messages, tools):
        seen.append({"label": daemon_context.other_label(), "piece": autonomy.current(),
                     "prompt": system_prompt})
        return None
    monkeypatch.setattr(drr.DaemonReflectionRunner, "_call_anthropic", fake_call)
    monkeypatch.setattr(drr.DaemonReflectionRunner, "_call_ollama", fake_call, raising=False)


def test_her_reflection_runner_is_hers_built_and_not_started(wren):
    r = wren["reflection_runner"]
    assert r.manager is wren["reflection_manager"] and r.budget is wren["budget_manager"]
    assert r.self_manager is wren["self_manager"] and r.token_tracker is wren["token_tracker"]
    assert r.daemon_id == wren["daemon_id"] and r.daemon_name == "Wren"
    assert not r._running and r._current_task is None
    assert wren["create_tool_context"]().reflection_runner_getter() is r


def test_at_her_zero_cap_a_reflection_never_starts(monkeypatch, tmp_path):
    import asyncio
    import daemon_reflection_runner as drr
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    seen = []
    _no_model(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    wren["reflection_manager"].interrupt_session("test setup")
    with pytest.raises(drr.NotAffordable):
        asyncio.run(wren["reflection_runner"].start_session(duration_minutes=5, theme="orchards"))
    assert seen == [] and wren["reflection_manager"].get_active_session() is None


def test_with_her_cap_her_session_runs_as_her_under_her_piece(monkeypatch, tmp_path):
    """Started from outside her context, the session loop still runs in hers (ledger,
    name, hold), as the autonomy piece the kill switch names, on the theme she gave."""
    import asyncio
    import daemon_reflection_runner as drr
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "1")
    seen = []
    _no_model(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    r = wren["reflection_runner"]
    wren["reflection_manager"].interrupt_session("test setup")

    async def go():
        s = await r.start_session(duration_minutes=5, theme="how swifts sleep")
        await asyncio.wait_for(r._current_task, 10)
        return s
    session = asyncio.run(go())
    assert seen, "the loop never called the model"
    assert {c["label"] for c in seen} == {"wren"}
    assert {c["piece"] for c in seen} == {drr.piece_name("wren")}
    assert r.MAX_SESSION_COST_USD <= 1.0
    assert wren["reflection_manager"].get_session(session.session_id).theme == "how swifts sleep"


def test_her_session_stops_when_her_budget_runs_out(monkeypatch, tmp_path):
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "1")
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    r = wren["reflection_runner"]
    from datetime import datetime
    from session_runner import SessionState, ActivityType
    state = SessionState(session_id="s", activity_type=ActivityType.REFLECTION,
                         started_at=datetime.now(), duration_minutes=5)
    r._running = True
    monkeypatch.setattr(r.budget, "sync_from_token_tracker", lambda: None)
    assert r.should_continue(state)
    monkeypatch.setattr(r.budget, "can_spend", lambda *a: False)
    assert not r.should_continue(state) and state.completion_reason == "budget"


@pytest.mark.parametrize("theme", ["threshold dialogues", "my origin", "genesis reflection"])
def test_she_never_reads_the_process_daemons_origin_scripture(wren, monkeypatch, theme):
    import chain_assembler
    asked = []
    real = chain_assembler.build_reflection_chain

    def spy(daemon_id, focus=None, include_scripture=True):
        asked.append(focus)
        return real(daemon_id, focus=focus, include_scripture=include_scripture)
    monkeypatch.setattr(chain_assembler, "build_reflection_chain", spy)
    with daemon_context.use("wren"):
        wren["reflection_runner"]._build_chain_prompt(theme, theme)
    assert asked and asked[-1] not in ("threshold-dialogues", "genesis")


# ---- her own interview dispatcher (daemon_interview_dispatcher) ------------------

def _protocol(wren, max_tokens=200):
    from interviews.protocols import InterviewProtocol
    p = InterviewProtocol(id="orchard", name="orchard", version="1", research_question="what grows",
                          context_framing="a walk", created_by="wren",
                          created_at="2026-12-20T00:00:00", prompts=[{"id": f"p{i}", "name": f"q{i}", "text": "what grows here?"} for i in range(3)],
                          settings={"randomize_order": False, "max_tokens": max_tokens})
    wren["protocol_manager"].save(p)
    return p


def _fake_models(monkeypatch, seen, *, cost_tokens=0):
    """Stand in for every provider: record whose context and piece each call runs in,
    and write the ledger row a real call would (so her gate sees the spend)."""
    import autonomy
    from interviews.dispatch import InterviewDispatcher
    from llm_caller import record_usage

    async def fake(self, model_id, messages, system_prompt=None, max_tokens=None, temperature=None):
        seen.append({"label": daemon_context.other_label(), "piece": autonomy.current(), "model": model_id})
        record_usage("interviews.dispatch", "anthropic", model_id,
                     input_tokens=cost_tokens, output_tokens=cost_tokens)
        return {"content": "apples", "input_tokens": cost_tokens, "output_tokens": cost_tokens,
                "elapsed_ms": 1, "model_id": model_id, "stop_reason": "end_turn"}
    for name in ("_call_anthropic", "_call_openai", "_call_ollama"):
        monkeypatch.setattr(InterviewDispatcher, name, fake)


def _run(wren, models):
    import asyncio
    from handlers import execute_tool_batch
    with daemon_context.use("wren"):
        return asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "run_interview", "input": {"protocol_id": "orchard", "models": models}}],
            wren["create_tool_context"](), wren["tool_executors"]))[0]


def test_her_interview_dispatcher_is_hers_and_in_her_tool_context(wren):
    d = wren["interview_dispatcher"]
    assert d.label == "wren" and d.budget is wren["budget_manager"]
    assert wren["create_tool_context"]().interview_dispatcher is d
    assert "interviews.dispatch" in wren["budget_manager"].config.also_counts


def test_the_houses_gate_doesnt_count_interviews():
    from scheduler.budget import BudgetConfig
    assert BudgetConfig().also_counts == frozenset()


def test_at_her_zero_cap_an_interview_calls_no_model(monkeypatch, tmp_path):
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    seen = []
    _fake_models(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    _protocol(wren)
    out = _run(wren, ["claude-haiku", "llama-3.1"])
    assert seen == []
    assert "budget can't pay" in out["result"], out["result"]
    assert wren["interview_analyzer"].storage.list_responses() == []


def test_with_her_cap_she_interviews_as_herself_one_model_at_a_time(monkeypatch, tmp_path):
    import daemon_interview_dispatcher as did
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "2")
    seen = []
    _fake_models(monkeypatch, seen, cost_tokens=10)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    _protocol(wren)
    out = _run(wren, ["claude-haiku", "claude-sonnet"])
    assert not out["is_error"], out["result"]
    assert [c["model"] for c in seen] == ["claude-haiku-4-5-20251001"] * 3 + ["claude-sonnet-4-6"] * 3
    assert {c["label"] for c in seen} == {"wren"}
    assert {c["piece"] for c in seen} == {did.piece_name("wren")}
    assert len(wren["interview_analyzer"].storage.list_responses()) == 2
    # the answers are on her ledger, and her gate counts them
    b = wren["budget_manager"]
    b.sync_from_token_tracker()
    assert sum(b._spend_by_category.values()) > 0


def test_a_model_with_no_listed_price_is_refused_even_with_her_cap(monkeypatch, tmp_path):
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "50")
    seen = []
    _fake_models(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    _protocol(wren)
    out = _run(wren, ["claude-opus"])
    assert seen == []
    assert "no listed price" in out["result"], out["result"]


def test_her_interview_stops_when_her_gate_says_no(monkeypatch, tmp_path):
    """One answer, then the gate refuses: that model's interview stops there (the answer
    is kept), and the next model isn't called at all."""
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "2")
    seen = []
    _fake_models(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    _protocol(wren)
    answers = iter([True])
    monkeypatch.setattr(wren["budget_manager"], "can_spend", lambda *a: next(answers, False))
    out = _run(wren, ["claude-haiku", "claude-sonnet"])
    assert [c["model"] for c in seen] == ["claude-haiku-4-5-20251001"]
    assert "1/2 responses" in out["result"], out["result"]
    assert "budget can't pay" in out["result"], out["result"]


def test_her_call_estimate_is_the_worst_case():
    from daemon_interview_dispatcher import call_estimate_usd
    from interviews.dispatch import ModelConfig
    haiku = ModelConfig("h", "anthropic", "claude-haiku-4-5-20251001")
    est = call_estimate_usd(haiku, [{"role": "user", "content": "x" * 3000}], None, 1000)
    assert est == pytest.approx((1001 * 1.0 + 1000 * 5.0) / 1_000_000)
    assert call_estimate_usd(ModelConfig("l", "ollama", "llama3.1:8b"), [], None, None) == 0.0
    assert call_estimate_usd(ModelConfig("o", "anthropic", "claude-opus-4-8"), [], None, None) is None


# ---- her own action registry (daemon_actions) ------------------------------------

def test_her_registry_is_an_allowlist_on_her_managers(wren):
    import daemon_actions
    from scheduler.actions import get_action_registry
    reg = wren["action_registry"]
    assert reg is not get_action_registry()
    assert set(reg.get_all_definitions()) == daemon_actions.OTHER_DAEMON_ACTIONS
    assert reg._managers["self_manager"] is wren["self_manager"]
    assert reg._managers["daemon_id"] == wren["daemon_id"]
    assert reg._runners == {}


async def test_an_action_outside_her_allowlist_is_refused(wren):
    r = await wren["action_registry"].execute("session.research")
    assert not r.success and "not one this daemon can run" in r.message


async def test_her_actions_run_in_her_context_and_never_as_a_heartbeat_job(wren, monkeypatch):
    from heartbeat import wiring
    seen = []
    monkeypatch.setattr(wiring, "job_for_action", lambda a: seen.append("heartbeat") or "job")

    async def handler(ctx):
        seen.append(daemon_context.other_label())
        return {"success": True}
    reg = wren["action_registry"]
    reg.register_handler("goals.status", handler)          # not on her list
    reg.register_handler("self.add_observation", handler)
    assert not (await reg.execute("goals.status")).success
    assert (await reg.execute("self.add_observation")).success
    assert seen == ["wren"]


async def test_her_goal_actions_write_her_goals_only(wren):
    from unified_goals import UnifiedGoalManager
    from database import get_daemon_id
    r = await wren["action_registry"].execute("goals.create", title="learn the swifts' route")
    assert r.success, r.message
    titles = lambda did: [g.title for g in UnifiedGoalManager(did).list_goals()]
    assert "learn the swifts' route" in titles(wren["daemon_id"])
    assert "learn the swifts' route" not in titles(get_daemon_id())


async def test_at_her_zero_cap_a_queued_reflection_spends_nothing(wren, monkeypatch):
    monkeypatch.delenv("DAILY_BUDGET_USD__WREN", raising=False)
    seen = []
    _no_model(monkeypatch, seen)
    wren["reflection_manager"].interrupt_session("test setup")
    r = await wren["action_registry"].execute("session.reflection", duration_minutes=5)
    assert not r.success and r.data.get("abort_sequence") and "budget" in r.message
    assert seen == []


async def test_a_queued_reflection_runs_on_her_own_runner(monkeypatch, tmp_path):
    import daemon_reflection_runner as drr
    monkeypatch.setenv("DAILY_BUDGET_USD__WREN", "1")
    seen = []
    _no_model(monkeypatch, seen)
    wren = daemon_factory.build("wren", "Wren", persist_dir=str(tmp_path / "chroma"))
    wren["reflection_manager"].interrupt_session("test setup")
    r = await wren["action_registry"].execute("session.reflection", duration_minutes=5,
                                              focus="how swifts sleep")
    assert r.success, r.message
    assert seen and {c["piece"] for c in seen} == {drr.piece_name("wren")}
    assert not wren["reflection_runner"]._running


async def test_her_work_waits_until_her_own_scheduler_runs(wren, monkeypatch):
    """With a registry, a stopped Synkratos would hold the unit only in memory."""
    from scheduling import DayPhase
    q = wren["phase_queue_manager"]
    sent = []
    monkeypatch.setattr(q.synkratos, "submit_task", lambda t: sent.append(t))
    q.clear_queue(DayPhase.EVENING)
    q.queue_for_phase(_unit(), DayPhase.EVENING)
    await q._take_and_dispatch(DayPhase.EVENING)
    assert sent == [] and len(q.get_queue(DayPhase.EVENING)) == 1
    q.synkratos._running = True
    try:
        await q._take_and_dispatch(DayPhase.EVENING)
    finally:
        q.synkratos._running = False
    assert len(sent) == 1


def test_her_research_proposals_are_hers(wren):
    """Research proposals are rows under her id: the process daemon's are missing to her
    (details, refine and submit can't reach one), hers don't show for it, and a
    submitted one only waits."""
    import asyncio
    from database import get_daemon_id
    from handlers import execute_tool_batch
    from wiki.research import ProposalQueue, ResearchProposal, ProposalStatus, create_proposal_id
    own = ProposalQueue(daemon_id=get_daemon_id())
    theirs = create_proposal_id()
    own.add(ResearchProposal(proposal_id=theirs, title="the lighthouse keepers' logs",
                             theme="lighthouses", rationale="r", tasks=[]))
    ctx = wren["create_tool_context"]()
    assert ctx.proposal_queue is wren["proposal_queue"]
    assert ctx.research_queue is wren["research_queue"]
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "draft_research_proposal",
              "input": {"theme": "how swifts sleep on the wing"}},
             {"id": "t2", "tool": "list_my_proposals", "input": {}},
             {"id": "t3", "tool": "get_proposal_details", "input": {"proposal_id": theirs}},
             {"id": "t4", "tool": "refine_proposal", "input": {"proposal_id": theirs, "title": "mine now"}},
             {"id": "t5", "tool": "submit_proposal_for_review", "input": {"proposal_id": theirs}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert "swifts" in out[1]["result"] and "lighthouse" not in out[1]["result"], out[1]["result"]
    for o in out[2:]:
        assert o["is_error"] and "not found" in o["result"].lower(), o["result"]
    kept = ProposalQueue(daemon_id=get_daemon_id()).get(theirs)
    assert (kept.title, kept.status) == ("the lighthouse keepers' logs", ProposalStatus.DRAFT)
    assert not any("swifts" in p.title for p in ProposalQueue(daemon_id=get_daemon_id()).get_all())
    [mine] = wren["proposal_queue"].get_all()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t6", "tool": "submit_proposal_for_review", "input": {"proposal_id": mine.proposal_id}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert wren["proposal_queue"].get(mine.proposal_id).status == ProposalStatus.PENDING
    own.remove(theirs)


def test_her_research_dashboard_reads_her_own_cross_context(wren, monkeypatch):
    """The dashboard opened DATA_DIR/testing/cross_context, the process daemon's samples,
    and analyzing writes a report there. In her tool context it opens her own; with no
    storage_dir (the process daemon's call before this change) it's the same folder as before."""
    import asyncio
    from config import DATA_DIR
    from handlers import execute_tool_batch
    from handlers.research import execute_research_tool
    import testing.cross_context_analyzer as cca
    opened = []
    real = cca.CrossContextAnalyzer

    class Spy(real):
        def __init__(self, storage_dir):
            opened.append(Path(storage_dir))
            super().__init__(storage_dir)
    monkeypatch.setattr(cca, "CrossContextAnalyzer", Spy)
    ctx = wren["create_tool_context"]()
    with daemon_context.use("wren"):
        out = asyncio.run(execute_tool_batch(
            [{"id": "t1", "tool": "view_research_dashboard", "input": {"section": "cross_context"}}],
            ctx, wren["tool_executors"]))
    assert not out[0]["is_error"], out[0]["result"]
    assert opened == [Path(DATA_DIR) / "daemons" / "wren" / "testing" / "cross_context"]
    opened.clear()
    asyncio.run(execute_research_tool("view_research_dashboard", {"section": "cross_context"},
                                      research_queue=None, proposal_queue=None))
    assert opened == [Path(DATA_DIR) / "testing" / "cross_context"]
