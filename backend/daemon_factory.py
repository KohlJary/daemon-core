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
    the token ledger, the state bus,
    calendar events, tasks, roadmap items     rows under its own daemon id
    roadmap milestones                        DATA_DIR/daemons/<label>/roadmap
    its wiki (a git repo of its own)          DATA_DIR/daemons/<label>/wiki
    research schedules                        rows under its own daemon id
    research tasks and research proposals     rows under its own daemon id (nothing runs them)
    research and solo reflection sessions     rows under its own daemon id
    world state rollups                       a row under its own daemon id
    interview responses and protocols         DATA_DIR/daemons/<label>/interviews
    the consciousness-testing stores          DATA_DIR/daemons/<label>/testing
    its budget gate (BudgetManager)           its own ledger rows; cap DAILY_BUDGET_USD__<LABEL>,
                                              $0 when unset, and $0 refuses even a $0 task (73e9c66e)
    its scheduler (Synkratos)                 on that gate; built, not started, no system tasks
    its solo reflection runner                on that gate; starts only from its own
                                              request_solo_reflection, and only if the gate can pay
                                              (daemon_reflection_runner); runs as the autonomy piece
                                              daemon:<label>:solo_reflection
    its interview dispatcher                  on that gate, which counts interviews.dispatch; asks it
                                              before every call, refuses unpriced models, one model at
                                              a time (daemon_interview_dispatcher); runs as the
                                              autonomy piece daemon:<label>:interview
    its action registry                       an allowlist (daemon_actions): its own self-model
                                              and goal writes, and session.reflection on its own
                                              runner; never a Heartbeat job; runs in its context
    its day-phase work queues                 DATA_DIR/daemons/<label>/phase_queues.json, on its
                                              own Synkratos and registry; work waits until that
                                              Synkratos runs, and nothing starts it or ticks them;
                                              only its own running sessions hold them (agent_loop.felt)

These follow the daemon context on their own, with nothing to build here: generated
images (ComfyUIClient, and Apelles's paintings), music (get_music_client keeps one
client per daemon), the studio and the music log, the workspace, wakes and workshop.

`register(label)` puts them in websocket_handlers._state for that daemon, so code
running in `daemon_context.use(label)` gets them. The admin research session and
schedule routes take `?daemon_id=` and reach a registered daemon's own managers
(routes/admin/daemon_scope.py); an id this vessel doesn't run is a 404.

It also builds the daemon's LLM clients (agent_client, and ollama_client and
openai_client where the vessel has them on), named for the daemon and keyed to its
id, so the kernel they build says its name; and `create_tool_context`, which hands a
tool only this daemon's managers. Managers the factory doesn't build yet (projects, web research and the research
runner) are None in its tool context: a tool that needs one fails,
it never reaches the process daemon's. TOOL_CONTEXT_NOT_BUILT names them.

`tool_executors` is an allowlist, OTHER_DAEMON_EXECUTORS: the executors whose
handlers touch nothing but the tool context (journal, memory, marker, wiki, goal,
testing, self_model, recall, letters, commitments, interest,
symbol, user_model, peopledex, insight, stakeholder, activity, dream, calendar, task, roadmap,
research_scheduler, interview, research_session, solo_reflection, world_observation,
research). A goal or roadmap manager built
for another daemon treats an id that isn't its daemon's as missing; the research
scheduler loads only its daemon's rows, so another's schedule ids aren't there. Its
requests wait for approval: nothing runs a second daemon's scheduler yet, so an
approved one doesn't fire. Interview protocols and analyses are files in its own
folder; run_interview calls a model only if its own gate pays for that call ($0 until
its cap is set, so by default it says so and calls nothing). Its research and solo reflection sessions are rows under
its own id; with no research runner, initiate_autonomous_research refuses, and
request_solo_reflection starts a session on its own runner only if its own budget
pays for it ($0 until its cap is set, so by default it says so and spends nothing).
start_research_session only opens a timed record (web search stays off). Its research
proposals (draft, submit, refine, list) are rows under its own id; a submitted one
waits, since the admin review routes and the research runner are the process
daemon's, and its research dashboard reads cross-context samples from its own
testing folder. Its world
observations are self-observations in its own self-model; its world context is its own
rollups (nothing refreshes them for it yet) without anyone's location, since people's
locations aren't kept per daemon and sharing them is undecided. PeopleDex keeps the people themselves
(names, handles, facts) shared across daemons by design, and each daemon's notes
about them (observations, moments, patterns) under its own id; for another daemon
the user-model tools read and change only its own notes.
The rest stay off for now: they send as the process daemon or
carry its accounts (outreach, email, Discord, Babelr, social, Home Assistant). The
self-model executor comes without SELF_MODEL_TOOLS_OFF (reach-outs, Plans posts, the
process-wide tool blacklist). A tool whose executor is off answers "No executor
registered" (handlers.tool_router.route_tool); it never runs as the process daemon.

What it doesn't build, on purpose:
  - the helper functions main_sdk builds around the process daemon's managers
    (process_inline_tags, the summary and title generators, ...). Reading one in
    another daemon's context raises DaemonStateMissing (daemon_context.DaemonState),
    so a half-wired daemon fails loudly instead of acting as the process daemon.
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
        from calendar_manager import CalendarManager
        from task_manager import TaskManager
        from roadmap import RoadmapManager
        from research_session import ResearchSessionManager
        from solo_reflection import SoloReflectionManager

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
            "calendar_manager": CalendarManager(daemon_id),
            "task_manager": TaskManager(daemon_id),
            "roadmap_manager": RoadmapManager(daemon_id),
            "research_session_manager": ResearchSessionManager(daemon_id),
            "reflection_manager": SoloReflectionManager(daemon_id),
        }
        from config import SERVER_LOCATION
        from sources.world_state_source import WorldStateSource
        values["world_state_source"] = WorldStateSource(daemon_id, str(dd), SERVER_LOCATION)
        from wiki import WikiStorage, WikiRetrieval
        from research_scheduler import ResearchScheduler
        from wiki.research import ResearchQueue, ProposalQueue
        from interviews import InterviewAnalyzer
        from interviews.protocols import ProtocolManager
        wiki = WikiStorage(wiki_root=str(dd / "wiki"), git_enabled=True)
        values.update({
            "wiki_storage": wiki,
            "wiki_retrieval": WikiRetrieval(wiki, memory),
            "research_scheduler": ResearchScheduler(daemon_id=daemon_id),
            # Research tasks and proposals: rows under its own id. Nothing runs them
            # for this daemon (no research runner), so they wait as drafted.
            "research_queue": ResearchQueue(daemon_id=daemon_id),
            "proposal_queue": ProposalQueue(daemon_id=daemon_id),
            "interview_analyzer": InterviewAnalyzer(storage_dir=str(dd / "interviews")),
            "protocol_manager": ProtocolManager(storage_dir=str(dd / "interviews" / "protocols")),
        })
        values.update(_testing_stores(dd, values))
        values.update(_llm_clients(daemon_id))
        values["budget_manager"] = _budget_manager(label, values["token_tracker"])
        values["synkratos"] = _scheduler(values)
        import daemon_reflection_runner
        values["reflection_runner"] = daemon_reflection_runner.build(label, values)
        import daemon_interview_dispatcher
        values["interview_dispatcher"] = daemon_interview_dispatcher.build(label, values)
        values["create_tool_context"] = _tool_context_fn(values, dd)
        values["tool_executors"] = _tool_executors()
        try:
            from state_bus import get_state_bus
            values["state_bus"] = get_state_bus(daemon_id)
        except Exception:   # optional, as in init_websocket_state
            pass
        import daemon_actions
        values["action_registry"] = daemon_actions.build(label, values)
        values["phase_queue_manager"] = _phase_queue(label, values, dd)
        return values


def budget_cap_env(label: str) -> str:
    """The environment variable that sets daemon `label`'s daily cap in USD:
    DAILY_BUDGET_USD__<LABEL>, upper case, '-' as '_' (wren -> DAILY_BUDGET_USD__WREN)."""
    return "DAILY_BUDGET_USD__" + label.upper().replace("-", "_")


def budget_cap(label: str) -> float:
    """Daemon `label`'s daily budget in USD. Unset, unreadable or negative is $0:
    a daemon with no cap of its own can't spend on autonomous work (fail closed;
    Plans 73e9c66e). It never inherits the house's DAILY_BUDGET_USD, which would let a
    second daemon double the day's spend. Raising it is one line in .env."""
    import os
    try:
        cap = float(os.getenv(budget_cap_env(label), "") or 0.0)
    except ValueError:
        return 0.0
    return cap if cap > 0 else 0.0


def _budget_manager(label: str, token_tracker) -> Any:
    """The daemon's own budget gate, counting its own ledger (its tracker is pinned to
    its id), capped by budget_cap(label). The emergency reserve is a tenth of the cap,
    at most the house's $0.50, so a $0 cap has no reserve to spend either."""
    from scheduler.budget import BudgetConfig, BudgetManager
    cap = budget_cap(label)
    return BudgetManager(BudgetConfig(daily_budget_usd=cap, emergency_reserve=min(0.5, cap / 10), share_usd={},
                                      closed_at_zero=True,
                                      also_counts=frozenset({"interviews.dispatch"})),
                         token_tracker)


def _scheduler(values: Dict[str, Any]) -> Any:
    """The daemon's own Synkratos on its own budget gate and ledger, built and not
    started, with no system tasks: nothing ticks for it yet. Strict: a CRITICAL task
    still goes through its gate, it syncs that gate from its own ledger (Heartbeat
    syncs only the process daemon's), and its events go to its own state bus."""
    from scheduler import Synkratos
    return Synkratos(values["budget_manager"], values["token_tracker"],
                     strict_budget=True, daemon_id=values["daemon_id"])


def _phase_queue(label: str, values: Dict[str, Any], dd) -> Any:
    """The daemon's own day-phase work queues, kept in its folder (phase_queues.json,
    where the Daybook reads them), on its own Synkratos, state bus and action registry
    (daemon_actions). Queued work waits there until that Synkratos is running, and
    nothing starts it or ticks the queues yet (no DayPhaseTracker is built for it)."""
    from scheduling import PhaseQueueManager
    return PhaseQueueManager(synkratos=values["synkratos"], state_bus=values.get("state_bus"),
                             daemon_id=values["daemon_id"], daemon_label=label,
                             persist_path=dd / "phase_queues.json",
                             action_registry=values["action_registry"])


def _llm_clients(daemon_id: str) -> Dict[str, Any]:
    """The daemon's own clients, the way startup.init_llm_clients builds the process
    daemon's, with its name (house_identity follows the context) and its id. Called
    inside its context."""
    from house_identity import daemon_name
    from startup import init_llm_clients
    return init_llm_clients(daemon_name=daemon_name(), daemon_id=daemon_id)


# ToolContext fields create_tool_context fills from main_sdk globals that this factory
# doesn't build per daemon yet. They stay None in a daemon's tool context.
TOOL_CONTEXT_NOT_BUILT = (
    "research_manager", "research_runner", "project_manager",
)


# Executors a daemon other than the process's own gets: each one's handler reads only
# the tool context. Widen it one executor at a time, after reading the handler.
OTHER_DAEMON_EXECUTORS = ("journal", "memory", "marker", "wiki", "goal", "testing", "self_model",
                          "recall", "letters", "commitments", "interest", "symbol",
                          "user_model", "peopledex", "insight", "stakeholder", "activity", "dream", "calendar", "task", "roadmap",
                          "research_scheduler", "interview", "research_session", "solo_reflection",
                          "world_observation", "research")

# Self-model tools that reach past the daemon's own self-model, so another daemon
# doesn't get them: reach_out and reach_out_channel message the process daemon's
# primary partner through its accounts; request_architectural_change posts in Plans
# as the process daemon; modify_tool_access writes the process-wide tool blacklist.
# Every other self-model handler reads and writes only the tool context's graph and
# self_manager, or rows under the daemon's own id (research focus, research triggers).
SELF_MODEL_TOOLS_OFF = ("reach_out", "reach_out_channel", "request_architectural_change",
                        "modify_tool_access")


async def _own_self_model_tool(tool_name: str, tool_input: Dict, **kw) -> Dict[str, Any]:
    """execute_self_model_tool, minus SELF_MODEL_TOOLS_OFF."""
    if tool_name in SELF_MODEL_TOOLS_OFF:
        return {"success": False,
                "error": f"{tool_name} isn't available to this daemon yet: it acts through another daemon's accounts."}
    from handlers import execute_self_model_tool
    return await execute_self_model_tool(tool_name=tool_name, tool_input=tool_input, **kw)


def _own_world_observation_tool(tool_name: str, tool_input: Dict, user_id=None, **kw) -> Dict[str, Any]:
    """execute_world_observation_tool without anyone's location. Locations a person's
    phone sends are kept per person, not per daemon (user_locations), so the stock
    get_world_context would hand this daemon the location of whoever it's talking to,
    or of any user id it names. Whether another daemon may see them isn't decided;
    until it is, it sees its own rollups and observations only."""
    from handlers.world_observation import execute_world_observation_tool
    tool_input = {k: v for k, v in (tool_input or {}).items() if k != "user_id"}
    return execute_world_observation_tool(tool_name=tool_name, tool_input=tool_input, user_id=None, **kw)


def _tool_executors() -> Dict[str, Any]:
    import handlers
    from handlers.recall import execute_recall_tool
    from letters import execute_letters_tool
    from commitments import execute_commitment_tool
    from handlers.interests import execute_interest_tool
    from handlers.symbols import execute_symbol_tool
    from handlers.peopledex import execute_peopledex_tool
    from handlers.stakeholders import execute_stakeholder_tool
    from handlers.activity import execute_activity_tool
    found = {
        "journal": handlers.execute_journal_tool,
        "memory": handlers.execute_memory_tool,
        "marker": handlers.execute_marker_tool,
        "wiki": handlers.execute_wiki_tool,
        "goal": handlers.execute_goal_tool,
        "testing": handlers.execute_testing_tool,
        "self_model": _own_self_model_tool,
        "recall": execute_recall_tool,
        "letters": execute_letters_tool,
        "commitments": execute_commitment_tool,
        "interest": execute_interest_tool,
        "symbol": execute_symbol_tool,
        "user_model": handlers.execute_user_model_tool,
        "peopledex": execute_peopledex_tool,
        "insight": handlers.execute_insight_tool,
        "stakeholder": execute_stakeholder_tool,
        "activity": execute_activity_tool,
        "dream": handlers.execute_dream_tool,
        "calendar": handlers.execute_calendar_tool,
        "task": handlers.execute_task_tool,
        "roadmap": handlers.execute_roadmap_tool,
        "research_scheduler": handlers.execute_research_scheduler_tool,
        "interview": handlers.execute_interview_tool,
        "research_session": handlers.execute_research_session_tool,
        "solo_reflection": handlers.execute_solo_reflection_tool,
        "world_observation": _own_world_observation_tool,
        "research": handlers.execute_research_tool,
    }
    return {k: found[k] for k in OTHER_DAEMON_EXECUTORS}


def _tool_context_fn(v: Dict[str, Any], dd):
    """main_sdk.create_tool_context's signature, filled only from this daemon's own
    managers (TOOL_CONTEXT_NOT_BUILT stay None)."""
    from handlers import ToolContext

    def create_tool_context(user_id=None, user_name=None, conversation_id=None,
                            project_id=None, scope: str = "private"):
        return ToolContext(
            scope=scope, user_id=user_id, user_name=user_name,
            conversation_id=conversation_id, project_id=project_id,
            daemon_id=v["daemon_id"],
            memory=v["memory"],
            conversation_manager=v["conversation_manager"],
            token_tracker=v["token_tracker"],
            self_manager=v["self_manager"],
            graph=v["self_model_graph"],
            user_manager=v["user_manager"],
            wiki_storage=v["wiki_storage"],
            marker_store=v["marker_store"],
            goal_manager=v["goal_manager"],
            calendar_manager=v["calendar_manager"],
            task_manager=v["task_manager"],
            roadmap_manager=v["roadmap_manager"],
            research_scheduler=v["research_scheduler"],
            research_queue=v["research_queue"],
            proposal_queue=v["proposal_queue"],
            research_session_manager=v["research_session_manager"],
            reflection_manager=v["reflection_manager"],
            reflection_runner_getter=lambda: v["reflection_runner"],
            world_state_source=v["world_state_source"],
            consciousness_test_runner=v["consciousness_test_runner"],
            fingerprint_analyzer=v["fingerprint_analyzer"],
            drift_detector=v["drift_detector"],
            authenticity_scorer=v["authenticity_scorer"],
            storage_dir=dd / "testing",
            interview_analyzer=v["interview_analyzer"],
            protocol_manager=v["protocol_manager"],
            interview_dispatcher=v["interview_dispatcher"],
            state_bus=v.get("state_bus"),
            longitudinal_manager=v["longitudinal_test_manager"],
        )
    return create_tool_context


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
