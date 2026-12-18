"""
A daemon's own managers (Plans da6eb8e8, step 3 of "A per-daemon context instead of
one global state"; spec/babelr-daemon-frontend.md).

main_sdk builds the process daemon's managers once at startup, and
websocket_handlers._state holds them. A second daemon in the same process needs its
own: its memory, self-model, the people it knows, its goals, conversations, token
ledger. `build(label)` makes them inside that daemon's context, so each lands in its
own place:

    memory, markers, self-model graph nodes   Chroma collections <base>__<label> (c4eca5d2)
    self-model graph and its files            DATA_DIR/daemons/<label>/cass (ca1eb782)
    the people it knows (user models)         DATA_DIR/daemons/<label>/users
    conversations, goals, threads, questions,
    the token ledger, the state bus           rows under its own daemon id
    its wiki (a git repo of its own)          DATA_DIR/daemons/<label>/wiki
    research schedules                        rows under its own daemon id
    interview responses and protocols         DATA_DIR/daemons/<label>/interviews
    the consciousness-testing stores          DATA_DIR/daemons/<label>/testing

These follow the daemon context on their own, with nothing to build here: generated
images (ComfyUIClient, and Apelles's paintings), music (get_music_client keeps one
client per daemon), the studio and the music log, the workspace, wakes and workshop.

`register(label)` puts them in websocket_handlers._state for that daemon, so code
running in `daemon_context.use(label)` gets them.

What it doesn't build, on purpose:
  - the LLM clients, tool executors and the helper functions main_sdk builds around
    the process daemon's managers (agent_client, tool_executors, create_tool_context,
    process_inline_tags, ...). Reading one in another daemon's context raises
    DaemonStateMissing (daemon_context.DaemonState), so a half-wired daemon fails
    loudly instead of thinking with the process daemon's. They come with the chat
    entry points.
  - the process daemon. Its managers are main_sdk's; `build` refuses its label.
  - a seeded self-model. startup.init_heavy_components fills an empty graph from the
    data already on disk, which for the process daemon is its own history; for a new
    daemon that would be someone else's, so its graph starts empty (Genesis seeds it).

Nothing calls this outside tests yet: the vessel's own daemon runs exactly as before.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import daemon_context


class ProcessDaemon(ValueError):
    """The process's own daemon: its managers are main_sdk's, never rebuilt here."""


def build(label: str, name: Optional[str] = None, *, persist_dir: Optional[str] = None) -> Dict[str, Any]:
    """Daemon `label`'s own managers, built in its context. `persist_dir` is the Chroma
    store (default the vessel's; each daemon has its own collections in it)."""
    if label == daemon_context.own_label():
        raise ProcessDaemon(f"{label} is this process's own daemon; its managers are main_sdk's")
    with daemon_context.use(label, name):
        from database import get_daemon_id
        from memory import CassMemory, ThreadManager, OpenQuestionManager
        from self_model import SelfManager
        from self_model_graph import get_self_model_graph
        from markers import MarkerStore
        from users import UserManager
        from conversations import ConversationManager
        from token_tracker import TokenUsageTracker
        from unified_goals import UnifiedGoalManager

        dd = daemon_context.data_dir()
        (dd / "cass").mkdir(parents=True, exist_ok=True)
        daemon_id = get_daemon_id()
        memory = CassMemory(persist_dir, daemon_label=label)
        graph = get_self_model_graph(dd)
        values: Dict[str, Any] = {
            "daemon_id": daemon_id,
            "memory": memory,
            "self_model_graph": graph,
            "self_manager": SelfManager(daemon_id=daemon_id, graph_callback=graph),
            "marker_store": MarkerStore(client=memory.client, graph_callback=graph, daemon_label=label),
            "user_manager": UserManager(storage_dir=str(dd / "users")),
            "conversation_manager": ConversationManager(),
            "goal_manager": UnifiedGoalManager(daemon_id),
            "token_tracker": TokenUsageTracker(daemon_id=daemon_id),
            "thread_manager": ThreadManager(daemon_id),
            "question_manager": OpenQuestionManager(daemon_id),
        }
        from wiki import WikiStorage, WikiRetrieval
        from research_scheduler import ResearchScheduler
        from interviews import InterviewAnalyzer
        from interviews.protocols import ProtocolManager
        wiki = WikiStorage(wiki_root=str(dd / "wiki"), git_enabled=True)
        values.update({
            "wiki_storage": wiki,
            "wiki_retrieval": WikiRetrieval(wiki, memory),
            "research_scheduler": ResearchScheduler(daemon_id=daemon_id),
            "interview_analyzer": InterviewAnalyzer(storage_dir=str(dd / "interviews")),
            "protocol_manager": ProtocolManager(storage_dir=str(dd / "interviews" / "protocols")),
        })
        values.update(_testing_stores(dd, values))
        try:
            from state_bus import get_state_bus
            values["state_bus"] = get_state_bus(daemon_id)
        except Exception:   # optional, as in init_websocket_state
            pass
        return values


def _testing_stores(dd, v: Dict[str, Any]) -> Dict[str, Any]:
    """The consciousness-testing stores main_sdk builds at startup, under the daemon's
    own DATA_DIR/daemons/<label>/testing, wired to its own managers. Same names as
    main_sdk's globals. Rollback snapshots and restores only the daemon's own folder."""
    from testing.cognitive_fingerprint import CognitiveFingerprintAnalyzer
    from testing.value_probes import ValueProbeRunner
    from testing.memory_coherence import MemoryCoherenceTests
    from testing.cognitive_diff import CognitiveDiffEngine
    from testing.authenticity_scorer import AuthenticityScorer
    from testing.drift_detector import DriftDetector
    from testing.runner import ConsciousnessTestRunner
    from testing.longitudinal import LongitudinalTestManager
    from testing.pre_deploy import PreDeploymentValidator
    from testing.rollback import RollbackManager
    from testing.cross_context_analyzer import CrossContextAnalyzer
    t = dd / "testing"
    fp = CognitiveFingerprintAnalyzer(storage_dir=t)
    probes = ValueProbeRunner(storage_dir=t)
    coherence = MemoryCoherenceTests(storage_dir=t, memory=v["memory"],
                                     conversation_manager=v["conversation_manager"],
                                     user_manager=v["user_manager"], self_manager=v["self_manager"])
    diff = CognitiveDiffEngine(storage_dir=t, fingerprint_analyzer=fp)
    auth = AuthenticityScorer(storage_dir=t, fingerprint_analyzer=fp)
    drift = DriftDetector(storage_dir=t, fingerprint_analyzer=fp, cognitive_diff_engine=diff)
    runner = ConsciousnessTestRunner(storage_dir=t, fingerprint_analyzer=fp, value_probe_runner=probes,
                                     memory_coherence_tests=coherence, cognitive_diff_engine=diff,
                                     authenticity_scorer=auth, drift_detector=drift,
                                     conversation_manager=v["conversation_manager"])
    return {
        "fingerprint_analyzer": fp,
        "cross_context_analyzer": CrossContextAnalyzer(storage_dir=t / "cross_context"),
        "value_probe_runner": probes,
        "memory_coherence_tests": coherence,
        "cognitive_diff_engine": diff,
        "authenticity_scorer": auth,
        "drift_detector": drift,
        "consciousness_test_runner": runner,
        "longitudinal_test_manager": LongitudinalTestManager(storage_dir=t / "longitudinal", test_runner=runner,
                                                             self_model_graph=v["self_manager"]),
        "pre_deploy_validator": PreDeploymentValidator(storage_dir=t, test_runner=runner, fingerprint_analyzer=fp),
        "rollback_manager": RollbackManager(storage_dir=t, data_dir=dd, test_runner=runner, fingerprint_analyzer=fp),
    }


def register(label: str, name: Optional[str] = None, *, persist_dir: Optional[str] = None,
             state=None) -> Dict[str, Any]:
    """Build daemon `label`'s managers and give them to it in websocket_handlers._state."""
    values = build(label, name, persist_dir=persist_dir)
    if state is None:
        from websocket_handlers import _state as state
    state.register(label, values)
    return values
