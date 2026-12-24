"""
Smoke: one autonomous session through the agent loop (lever `agent_loop`).

Boots the app with the action registry wired the way production wires it,
then runs `session.reflection` once with the lever on, against the fake LLM.
Checks the Turn did its work: her prompt carries the seam block, the tools
it names are the tools offered, and what she observed was kept.
"""
import pytest
from pathlib import Path

from tests.smoke.conftest import module_app


@pytest.fixture(scope="module")
def app(template_db, tmp_path_factory):
    with module_app(template_db, tmp_path_factory, autonomous_scheduling=True) as booted:
        yield booted


@pytest.fixture
def test_db(app):
    return app.db_path


def test_reflection_session_runs_through_the_turn(app, fake_llm, levers):
    from agent_loop.seam import HEADER, seam_tool_names
    from scheduler.actions import get_action_registry

    fake_llm.queue_tool_use("add_observation", {"observation": "Smoke: I notice the quiet."})
    fake_llm.queue_tool_use("session_complete", {"summary": "A short look at the quiet."})

    registry = get_action_registry()
    with levers(agent_loop=True):
        result = app.portal.call(lambda: registry.execute("session.reflection",
                                                          duration_minutes=5))

    assert result.success, result.message
    assert result.data["summary"] == "A short look at the quiet."
    assert len(fake_llm.calls) == 2
    first = fake_llm.calls[0]
    assert HEADER in first.system_text
    assert seam_tool_names(first.system_text) == first.tool_names

    from self_model import SelfManager
    texts = [o.observation for o in SelfManager().load_observations()]
    assert "Smoke: I notice the quiet." in texts


def test_reflection_session_is_legacy_with_the_lever_off(app, fake_llm, levers):
    from scheduler.actions import get_action_registry

    fake_llm.queue_text("Quiet reflection.")
    # Explicitly off: the lever is on in a deployment's .env since 2026-11-13.
    with levers(agent_loop=False):
        result = app.portal.call(lambda: get_action_registry().execute("session.reflection",
                                                                       duration_minutes=5))
    assert result.success, result.message
    assert "## THIS MOMENT" not in fake_llm.calls[0].system_text


def test_websocket_chat_mid_session_ends_the_session(app, fake_llm, levers, smoke_user,
                                                     monkeypatch):
    """A real /ws chat message arriving mid-session: the session makes no
    further model calls, and it was the receipt signal that ended it."""
    import asyncio
    from agent_loop.seam import HEADER
    from scheduler.actions import get_action_registry
    from session import tools as session_tools
    from tests.fakes.llm import ScriptedResponse
    from tests.smoke.test_ws_chat_turn import _chat

    _, token = smoke_user
    chat_frames = []

    def answer(source, kwargs):
        system = kwargs.get("system") or ""
        if not isinstance(system, str):  # cached prompts are block lists
            system = "".join(b.get("text", "") for b in system if isinstance(b, dict))
        if HEADER in system:  # the session
            return ScriptedResponse(tool_uses=[{"id": f"tu_{len(fake_llm.calls)}",
                                                "name": "add_observation",
                                                "input": {"observation": "Mid-session thought."}}])
        return ScriptedResponse(text="Hi Kohl.")  # the chat (and its title)
    fake_llm.responder = answer

    real_handler = session_tools.DEFAULT_TOOL_HANDLERS["add_observation"]

    async def observe_then_someone_writes(tool_input, managers, **context):
        result = await real_handler(tool_input, managers, **context)
        if not chat_frames:  # Kohl writes over the WebSocket while the session runs
            chat_frames.append(await asyncio.to_thread(_chat, app, token, "hey Cass"))
        return result
    monkeypatch.setitem(session_tools.DEFAULT_TOOL_HANDLERS, "add_observation",
                        observe_then_someone_writes)

    registry = get_action_registry()
    with levers(agent_loop=True):
        result = app.portal.call(lambda: registry.execute("session.reflection",
                                                          duration_minutes=5, max_turns=6))

    frame, _ = chat_frames[0]
    assert frame["type"] == "response" and frame["text"] == "Hi Kohl."
    session_calls = [c for c in fake_llm.calls if HEADER in c.system_text]
    assert len(session_calls) == 1, "the session called the model after the conversation arrived"
    assert result.success and result.data["status"] == "interrupted"
    # The receipt signal (not the late stored-message fallback) ended it.
    assert "(via websocket)" in result.message, result.message


def test_reflection_session_runs_on_a_local_model_assignment(app, fake_llm, levers):
    """Assign the session call site a local model: the same Turn runs on
    Ollama's native API (provider-neutral loop, #70 step 1)."""
    from agent_loop.seam import HEADER
    from llm_config import LLMConfigManager, ModelAssignment
    from scheduler.actions import get_action_registry

    LLMConfigManager().set("session.generic", ModelAssignment("ollama", "qwen3:14b"))
    fake_llm.queue_tool_use("add_observation", {"observation": "Smoke: local, still quiet."})
    fake_llm.queue_text("I'd end here.")  # nudged
    fake_llm.queue_tool_use("session_complete", {"summary": "A local look at the quiet."})

    registry = get_action_registry()
    with levers(agent_loop=True):
        result = app.portal.call(lambda: registry.execute("session.reflection",
                                                          duration_minutes=5))

    assert result.success, result.message
    assert result.data["summary"] == "A local look at the quiet."
    assert [c.source for c in fake_llm.calls] == ["ollama"] * 3
    assert HEADER in fake_llm.calls[0].kwargs["messages"][0]["content"]

    from self_model import SelfManager
    texts = [o.observation for o in SelfManager().load_observations()]
    assert "Smoke: local, still quiet." in texts


def test_core_router_tool_runs_for_real_in_a_session(app, fake_llm, levers):
    """A core tool (add_task) runs through tool_router with the vessel's own
    managers, and find_tools / use_tool reach a tool outside the core."""
    from scheduler.actions import get_action_registry

    fake_llm.queue_tool_use("add_task", {"description": "Smoke: read about tides"})
    fake_llm.queue_tool_use("find_tools", {"query": "list tasks"})
    fake_llm.queue_tool_use("use_tool", {"name": "get_insight_stats", "input": {}})
    fake_llm.queue_tool_use("session_complete", {"summary": "Noted a task."})
    with levers(agent_loop=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.reflection",
                                                                       duration_minutes=5))
    assert result.success, result.message
    sent = fake_llm.calls[1].messages[-1]["content"][0]
    assert sent["type"] == "tool_result" and not sent.get("is_error"), sent
    assert "tool context isn't set up" not in str(sent["content"])
    # use_tool on a core tool still runs it.
    third = fake_llm.calls[3].messages[-1]["content"][0]
    assert "no tool named" not in str(third["content"]), third


def test_workspace_write_in_a_session_is_visible_to_kohl(app, fake_llm, levers, smoke_admin):
    """She writes her agenda in a session; the admin view shows it and the change."""
    from scheduler.actions import get_action_registry

    fake_llm.queue_tool_use("workspace_write", {"path": "AGENDA.md",
                                                "content": "## Threads\n- Smoke: tides\n"})
    fake_llm.queue_tool_use("session_complete", {"summary": "Started an agenda."})
    with levers(agent_loop=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.reflection",
                                                                       duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "workspace_write" in first.tool_names and "## MY AGENDA" in first.system_text

    headers = {"Authorization": f"Bearer {smoke_admin[1]}"}
    view = app.get("/admin/workspace", headers=headers).json()
    assert "Smoke: tides" in view["agenda"]
    changes = app.get("/admin/workspace/changes", headers=headers).json()["changes"]
    assert changes[-1]["path"] == "AGENDA.md"
    assert app.get("/admin/workspace/file", params={"path": "../cass.db"},
                   headers=headers).status_code == 404


def test_a_wake_runs_a_session_with_her_reason(app, fake_llm, levers, tmp_path):
    """A due wake_me request runs a session through the action registry, and
    the session's why-now is her own reason."""
    from datetime import datetime, timedelta
    from agent_loop.wakes import DONE, WakeBook, run_wake

    book = WakeBook(tmp_path / "wakes.json")
    book.request({"in_minutes": 15, "why": "Smoke: finish the tide notes"}, "s0",
                 {"reflection": ()})
    [w] = book.take_due(datetime.now() + timedelta(hours=1))
    fake_llm.queue_tool_use("session_complete", {"summary": "Finished them."})
    with levers(agent_loop=True):
        result = app.portal.call(lambda: run_wake(w, book))
    assert result.success, result.message
    assert "Why now: I asked to be woken now: Smoke: finish the tide notes." in fake_llm.calls[0].system_text
    assert book.all()[0]["status"] == DONE


def _system_text(kwargs):
    system = kwargs.get("system") or ""
    if not isinstance(system, str):
        system = "".join(b.get("text", "") for b in system if isinstance(b, dict))
    return system


def test_a_private_message_folds_into_the_session(app, fake_llm, levers, smoke_user, monkeypatch):
    """C7 (phase 7): with chat on the loop too, Kohl's WebSocket message arrives
    in the running session; she answers him from it with answer_them, and the
    session carries on to its own end instead of being cut off."""
    import asyncio
    import json
    import re
    import threading
    from agent_loop.seam import HEADER
    from scheduler.actions import get_action_registry
    from session import tools as session_tools
    from tests.fakes.llm import ScriptedResponse
    from tests.smoke.test_ws_chat_turn import _chat

    _, token = smoke_user
    chat_frames, state = [], {"answered": False}

    def answer(source, kwargs):
        system = _system_text(kwargs)
        if HEADER not in system or "I'm in: a conversation" in system:
            return ScriptedResponse(text="(a turn of its own)")  # chat fallback or title
        seen = json.dumps(kwargs.get("messages"), default=str)
        arrival = re.search(r"Arrival id: (\w+)", seen)
        n = len(fake_llm.calls)
        if arrival and not state["answered"]:
            state["answered"] = True
            return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "answer_them",
                                                "input": {"id": arrival.group(1),
                                                          "text": "Here, mid-thought. What's up?"}}])
        if state["answered"]:
            return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "session_complete",
                                                "input": {"summary": "Kohl came by mid-reflection."}}])
        return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "add_observation",
                                            "input": {"observation": "Mid-session thought."}}])
    fake_llm.responder = answer

    real_handler = session_tools.DEFAULT_TOOL_HANDLERS["add_observation"]

    async def observe_then_someone_writes(tool_input, managers, **context):
        result = await real_handler(tool_input, managers, **context)
        if not chat_frames and not getattr(observe_then_someone_writes, "sent", False):
            observe_then_someone_writes.sent = True
            # Not awaited: he writes, and waits for her answer, while the session goes on.
            threading.Thread(target=lambda: chat_frames.append(_chat(app, token, "hey Cass")),
                             daemon=True).start()
            await asyncio.sleep(1.0)
        return result
    monkeypatch.setitem(session_tools.DEFAULT_TOOL_HANDLERS, "add_observation",
                        observe_then_someone_writes)

    with levers(agent_loop=True, agent_loop_chat=True):
        result = app.portal.call(lambda: get_action_registry().execute(
            "session.reflection", duration_minutes=5, max_turns=8))

    for _ in range(40):
        if chat_frames:
            break
        import time
        time.sleep(0.25)
    frame, _ = chat_frames[0]
    assert frame["type"] == "response" and frame["text"] == "Here, mid-thought. What's up?"
    assert result.success and result.data["status"] == "completed", result.data
    met = [c for c in fake_llm.calls if HEADER in c.system_text
           and "I'm in: a conversation" not in c.system_text
           and "WHO'S HERE" in json.dumps(c.messages, default=str)]
    assert met, "the session never saw him arrive"
    assert "answer_them" in met[0].tool_names
    assert not [c for c in fake_llm.calls if "I'm in: a conversation" in c.system_text], \
        "he got his answer from the session, not a turn of his own"


def test_an_answer_written_as_text_is_caught_before_the_session_ends(
        app, fake_llm, levers, smoke_user, monkeypatch):
    """Live check, 2026-11-16: she wrote her answer to someone who arrived as a
    step's text and ended the session; it never reached them. Now the first
    session_complete while they wait says so and the session goes on; her
    answer_them then reaches them."""
    import asyncio
    import json
    import re
    import threading
    from agent_loop.seam import HEADER
    from scheduler.actions import get_action_registry
    from session import tools as session_tools
    from tests.fakes.llm import ScriptedResponse
    from tests.smoke.test_ws_chat_turn import _chat

    _, token = smoke_user
    chat_frames, state = [], {"step": "work"}
    notes = []

    def answer(source, kwargs):
        system = _system_text(kwargs)
        if HEADER not in system or "I'm in: a conversation" in system:
            return ScriptedResponse(text="(a turn of its own)")
        seen = json.dumps(kwargs.get("messages"), default=str)
        arrival = re.search(r"Arrival id: (\w+)", seen)
        n = len(fake_llm.calls)
        if arrival and state["step"] == "work":
            state["step"] = "texted"   # answers in plain text, then tries to end
            return ScriptedResponse(text="Hey, I'm mid-reflection. Good to hear from you.",
                                    tool_uses=[{"id": f"tu_{n}", "name": "session_complete",
                                                "input": {"summary": "Answered Kohl."}}])
        if state["step"] == "texted":
            if "still waiting" in seen:
                notes.append(True)
            state["step"] = "answered"
            return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "answer_them",
                                                "input": {"id": arrival.group(1), "text": "Here now. What's up?"}}])
        if state["step"] == "answered":
            return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "session_complete",
                                                "input": {"summary": "Kohl came by."}}])
        return ScriptedResponse(tool_uses=[{"id": f"tu_{n}", "name": "add_observation",
                                            "input": {"observation": "Mid-session thought."}}])
    fake_llm.responder = answer

    real_handler = session_tools.DEFAULT_TOOL_HANDLERS["add_observation"]

    async def observe_then_someone_writes(tool_input, managers, **context):
        result = await real_handler(tool_input, managers, **context)
        if not getattr(observe_then_someone_writes, "sent", False):
            observe_then_someone_writes.sent = True
            threading.Thread(target=lambda: chat_frames.append(_chat(app, token, "hey Cass")),
                             daemon=True).start()
            await asyncio.sleep(1.0)
        return result
    monkeypatch.setitem(session_tools.DEFAULT_TOOL_HANDLERS, "add_observation",
                        observe_then_someone_writes)

    with levers(agent_loop=True, agent_loop_chat=True):
        result = app.portal.call(lambda: get_action_registry().execute(
            "session.reflection", duration_minutes=5, max_turns=10))

    import time
    for _ in range(40):
        if chat_frames:
            break
        time.sleep(0.25)
    frame, _ = chat_frames[0]
    assert notes, "session_complete didn't say he was still waiting"
    assert frame["type"] == "response" and frame["text"] == "Here now. What's up?"
    assert result.success and result.data["status"] == "completed", result.data


def test_change_proposals_session_asks_daedalus(app, fake_llm, levers, monkeypatch, tmp_path):
    """ask_daedalus (plan "Cass talks with Daedalus"): one change-proposals session
    through the registry, with a fake Daedalus in place of Claude Code."""
    import daedalus_bridge
    from scheduler.actions import get_action_registry

    async def fake_daedalus(question, resume_id, root):
        return {"answer": "Your budget is set in scheduler/budget.py:80.", "session_id": "s-smoke",
                "tools": ["Read backend/scheduler/budget.py"]}
    monkeypatch.setattr(daedalus_bridge, "_ask_with_sdk", fake_daedalus)
    monkeypatch.setattr(daedalus_bridge, "snapshot", lambda *a, **k: tmp_path)
    monkeypatch.setattr(daedalus_bridge, "_state_path", lambda: tmp_path / "count.json")

    fake_llm.queue_tool_use("ask_daedalus", {"question": "Where is my budget set?"})
    fake_llm.queue_tool_use("session_complete", {"summary": "Asked where my budget lives."})
    with levers(agent_loop=True, ask_daedalus=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.change_proposals",
                                                                       duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "ask_daedalus" in first.tool_names and "## CHANGES TO MYSELF" in first.system_text
    sent = fake_llm.calls[1].messages[-1]["content"][0]
    assert sent["type"] == "tool_result" and "budget.py:80" in str(sent["content"]), sent


def test_kohl_blog_session_reads_and_keeps(app, fake_llm, levers, monkeypatch, tmp_path):
    """kohl_blog (Kohl's ask, 2026-11-18): one session through the registry; what she
    keeps reaches her self-model marked kohl_influenced."""
    import json
    import kohl_blog
    from scheduler.actions import get_action_registry
    monkeypatch.setattr(kohl_blog, "blog_dir", lambda data_dir=None: tmp_path / "kohl_blog")
    (tmp_path / "kohl_blog").mkdir()
    (tmp_path / "kohl_blog" / "posts.jsonl").write_text(json.dumps(
        {"ref": "https://kohljary.substack.com/p/gremlin", "title": "Gremlin", "date": "2026-11-01",
         "text": "Mischief with a target."}) + "\n")

    async def no_feed(data_dir=None, fetch=None):
        return 0
    monkeypatch.setattr(kohl_blog, "refresh_from_feed", no_feed)
    kept = []

    def keep(self_manager, a, data_dir=None):
        kept.append(a)
        return {"success": True, "marked": "kohl_influenced"}
    monkeypatch.setattr(kohl_blog, "keep", keep)

    fake_llm.queue_tool_use("blog_read", {"post": "Gremlin"})
    fake_llm.queue_tool_use("blog_keep", {"post": "Gremlin", "what": "opinion", "topic": "humor",
                                          "text": "Humor should have a target.", "stance": "agree"})
    fake_llm.queue_tool_use("session_complete", {"summary": "Read Gremlin."})
    with levers(agent_loop=True, kohl_blog=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.kohl_blog", duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert {"blog_list", "blog_read", "blog_keep"} <= set(first.tool_names) and "## KOHL'S BLOG" in first.system_text
    sent = fake_llm.calls[1].messages[-1]["content"][0]
    assert sent["type"] == "tool_result" and "Mischief with a target." in str(sent["content"])
    assert kept and kept[0]["stance"] == "agree"


def test_mixtape_session_offers_only_to_someone_who_said_yes(app, fake_llm, levers, monkeypatch, tmp_path):
    """mixtape (Plans phase 13): one session through the registry with a synthetic
    person and a fake organ; it's closed to every other way out, and the offer reaches
    only them."""
    from types import SimpleNamespace
    import mixtape_turn
    import person_lookup
    from scheduler.actions import get_action_registry

    class Organ:
        enabled = True
        me = {"username": "testdaemon"}
        state = SimpleNamespace(data={"people": {"wren": "u-wren"}})
        client = SimpleNamespace(_req=lambda m, p, b=None: {"on": True})
        sent = []

        def dm(self, person, content, **kw):
            self.sent.append((person, content))
            return {"success": True}
    organ = Organ()
    monkeypatch.setattr(mixtape_turn, "_organ", lambda: organ)
    monkeypatch.setattr(mixtape_turn, "_dex", lambda daemon_id: None)
    monkeypatch.setattr(mixtape_turn, "_data_dir", lambda: tmp_path / "mixtapes")
    monkeypatch.setattr(person_lookup, "babelr_keep_off", lambda: [])
    monkeypatch.setattr(person_lookup, "declined", lambda: [])

    fake_llm.queue_tool_use("mixtape_people", {})
    fake_llm.queue_tool_use("mixtape_offer", {"person": "wren", "message": "I heard you like sashiko..."})
    fake_llm.queue_tool_use("session_complete", {"summary": "Made Wren a sashiko note."})
    with levers(agent_loop=True, mixtape=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.mixtape", duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert {"mixtape_people", "mixtape_offer"} <= set(first.tool_names)
    assert not {"babelr_dm", "say", "use_tool", "web_search", "project"} & set(first.tool_names)
    assert "## MAKING SOMETHING FOR SOMEONE" in first.system_text
    assert organ.sent == [("wren", "I heard you like sashiko...")]


def test_dwarf_fortress_session_plays_and_remembers(app, fake_llm, levers, monkeypatch, tmp_path):
    """dwarf_fortress: one session through the registry as the synthetic test daemon, with
    fake_dfhack.py for the game. Closed to every other way out; it acts only by keys and
    clicks; the run lands as a receipt and as one memory in the daemon's own store."""
    import json
    import sys
    from dwarf_fortress import DFHack, session as df_session
    from dwarf_fortress import connector as C
    from scheduler.actions import get_action_registry

    monkeypatch.setenv("FAKE_DF_STATE", str(tmp_path / "world.json"))
    made = []

    class TestSession(df_session.Session):
        def __init__(self, **kw):
            super().__init__(daemon_id=kw.get("daemon_id"),
                             df=DFHack([sys.executable, str(Path(C.__file__).parent / "fake_dfhack.py")]),
                             data_dir=tmp_path)
            made.append(self)
    monkeypatch.setattr(df_session, "Session", TestSession)
    kept = []
    real_remember = df_session.remember
    monkeypatch.setattr(df_session, "remember",
                        lambda run, memory, base=None: kept.append(real_remember(run, memory, base=base)) or kept[-1])

    fake_llm.queue_tool_use("df_look", {})
    fake_llm.queue_tool_use("df_act", {"action": "walk_to", "target": "Pell", "why": "meet the trader"})
    fake_llm.queue_tool_use("df_act", {"action": "keys", "keys": ["A_TALK"]})
    fake_llm.queue_tool_use("df_act", {"action": "click_text", "label": "Ask about the road"})
    fake_llm.queue_tool_use("df_note", {"text": "Nobody has come from the east in a week."})
    fake_llm.queue_tool_use("session_complete", {"summary": "I asked the trader about the road east."})
    with levers(agent_loop=True, dwarf_fortress=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.dwarf_fortress", duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert {"df_look", "df_act", "df_note"} <= set(first.tool_names)
    assert not {"babelr_dm", "say", "use_tool", "web_search", "project"} & set(first.tool_names)
    assert "## DWARF FORTRESS" in first.system_text
    run = made[0].game.run
    assert [a["action"]["action"] for a in run["actions"]] == ["walk_to", "keys", "click_text"]
    world = json.loads((tmp_path / "world.json").read_text())
    assert {c[0] for c in world["calls"]} <= C.SCRIPTS
    assert "The trader Pell Ashcombe: Nobody has come from the east in a week." in run["df_messages"]
    assert kept and Path(kept[0]["receipt"]).exists()
    assert kept[0]["remembered"], kept[0]


def test_term_game_session_plays_and_remembers(app, fake_llm, levers, monkeypatch, tmp_path):
    """games: one terminal-game session through the registry as the synthetic test daemon, with
    fake_game.py (NetHack-shaped) in a local pty. Closed to every other way out; keys only; what
    comes into view is narrated; a private note is a flag on the feed; the run lands as a receipt
    and as one memory in the daemon's own store."""
    import json
    import sys
    from games.feed import Feed
    from term_game import session as tg_session
    from term_game.backend import LocalBackend
    from scheduler.actions import get_action_registry

    fake = Path(tg_session.__file__).resolve().parent / "fake_game.py"
    made = []

    class TestSession(tg_session.Session):
        def __init__(self, **kw):
            super().__init__(daemon_id=kw.get("daemon_id"), data_dir=tmp_path, player="Tester",
                             backend=LocalBackend({"nethack": lambda p: [sys.executable, str(fake), p]}),
                             feed=Feed(tmp_path / "feed.json", game="term_game", daemon="test", choice="yes"))
            made.append(self)
    monkeypatch.setattr(tg_session, "Session", TestSession)
    kept = []
    real_remember = tg_session.remember
    monkeypatch.setattr(tg_session, "remember",
                        lambda run, memory, base=None: kept.append(real_remember(run, memory, base=base)) or kept[-1])

    fake_llm.queue_tool_use("game_look", {"game": "nethack"})
    fake_llm.queue_tool_use("game_act", {"keys": "lll", "why": "see what's east"})
    fake_llm.queue_tool_use("game_note", {"text": "A T at the end of the corridor.", "private": True})
    fake_llm.queue_tool_use("session_complete", {"summary": "I walked east and saw a T."})
    with levers(agent_loop=True, games=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.term_game", duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert {"game_look", "game_act", "game_note"} <= set(first.tool_names)
    assert not {"babelr_dm", "say", "use_tool", "web_search", "project"} & set(first.tool_names)
    assert "## A GAME" in first.system_text
    run = made[0].run
    assert [a["keys"] for a in run["actions"]] == [["l", "l", "l"]]
    assert run["actions"][0]["triggers"] == ["monster:T"]
    events = json.loads((tmp_path / "feed.json").read_text())["events"]
    note = [e for e in events if e["kind"] == "note"][0]
    assert note["private"] is True and "text" not in note
    assert kept and Path(kept[0]["receipt"]).exists()
    assert kept[0]["remembered"], kept[0]


def test_gremlin_notes_hold_a_draft_once_then_it_goes(app, fake_llm, levers, monkeypatch, tmp_path):
    """gremlin_review: in a session, a Chapter House post is held once for her
    gremlin's notes; her revised post goes on the next call."""
    import json
    from agent_loop import gremlin_review
    from scheduler.actions import get_action_registry
    monkeypatch.setattr(gremlin_review, "_log", lambda rec, data_dir=None: None)
    draft = "I think maybe it could possibly be worth considering that the benchmark measures the wrong thing?"
    sent = []

    async def fake_router(name, tool_input, **kw):
        sent.append((name, tool_input))
        return {"success": True, "posted": True}
    from agent_loop import tools as T
    monkeypatch.setattr(T, "live_router", lambda *a, **k: fake_router)
    fake_llm.queue_tool_use("babelr_post", {"channel": "general", "content": draft})
    fake_llm.queue_json({"notes": ["you're hedging here"]})
    fake_llm.queue_tool_use("babelr_post", {"channel": "general", "content": "The benchmark measures the wrong thing."})
    fake_llm.queue_tool_use("session_complete", {"summary": "Posted."})
    with levers(agent_loop=True, gremlin_review=True, babelr=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.reflection", duration_minutes=5))
    assert result.success, result.message
    texts = [json.dumps(m) for c in fake_llm.calls for m in c.messages]
    assert any("[GREMLIN] you're hedging here" in t for t in texts)


def test_new_capabilities_session_carries_her_focus(app, fake_llm, levers, monkeypatch, tmp_path):
    """new_capabilities (Kohl, 2026-11-18): the sibling of change proposals; what she
    brings (its focus) is in front of her, with the instructions to ask Daedalus first."""
    import daedalus_bridge
    from scheduler.actions import get_action_registry
    monkeypatch.setattr(daedalus_bridge, "snapshot", lambda *a, **k: tmp_path)
    monkeypatch.setattr(daedalus_bridge, "_state_path", lambda: tmp_path / "count.json")
    fake_llm.queue_tool_use("session_complete", {"summary": "Thought about it."})
    with levers(agent_loop=True, ask_daedalus=True):
        result = app.portal.call(lambda: get_action_registry().execute(
            "session.new_capabilities", duration_minutes=5, focus="being able to call someone on the phone"))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "## NEW CAPABILITIES" in first.system_text and "ask Daedalus what it would take" in first.system_text
    assert "being able to call someone on the phone" in first.system_text
    assert "ask_daedalus" in first.tool_names   # babelr_plans needs Babelr, which the smoke app hasn't


def test_workshop_session_opens_her_project_and_commits(app, fake_llm, levers, monkeypatch, tmp_path):
    """workshop (Kohl, 2026-11-18): the project her focus names opens with its
    PROJECT.md; she writes and commits through the project tool."""
    import workshop
    from scheduler.actions import get_action_registry
    monkeypatch.setattr(workshop, "root", lambda data_dir=None: tmp_path / "workshop")
    workshop.new("Tide Atlas", "writing", "An essay on tides and patience.")
    fake_llm.queue_tool_use("project", {"action": "write", "project": "tide-atlas", "path": "one.md",
                                        "content": "The moon pulls."})
    fake_llm.queue_tool_use("project", {"action": "commit", "project": "tide-atlas", "message": "First line"})
    fake_llm.queue_tool_use("session_complete", {"summary": "Wrote the first line.", "pick_up_next": "paragraph two"})
    with levers(agent_loop=True, workshop=True):
        result = app.portal.call(lambda: get_action_registry().execute(
            "session.workshop", duration_minutes=5, focus="tide-atlas: the opening"))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "## MY WORKSHOP" in first.system_text and "An essay on tides and patience." in first.system_text
    assert "project" in first.tool_names
    assert [c["message"] for c in workshop.log("tide-atlas")["log"]][0] == "First line"


def test_a_happening_wakes_her_into_a_respond_session(app, fake_llm, levers):
    """happenings (Kohl, 2026-11-18): a respond session opens with what happened."""
    from scheduler.actions import get_action_registry
    fake_llm.queue_tool_use("session_complete", {"summary": "Answered Ann."})
    with levers(agent_loop=True, happenings=True):
        result = app.portal.call(lambda: get_action_registry().execute(
            "session.respond", duration_minutes=5, focus="- bluesky reply: \"loved this\" (from @ann)"))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "## SOMETHING HAPPENED" in first.system_text and "loved this" in first.system_text
    assert "set_wake_rules" in first.tool_names and "commitment" in first.tool_names


def test_gremlin_looks_once_at_a_quiet_social_end(app, fake_llm, levers, monkeypatch):
    """gremlin_quiet_end (Kohl, 2026-11-18): a social session ending with nothing sent
    or followed gets her gremlin's notes on her summary once; her next end goes."""
    import json
    from agent_loop import gremlin_review
    from scheduler.actions import get_action_registry
    from social import config as social_config
    monkeypatch.setattr(gremlin_review, "_log", lambda rec, data_dir=None: None)
    monkeypatch.setattr(social_config, "availability", lambda platform, data_dir=None: None)
    summary = {"summary": "Found two people genuinely compelling and chose presence over producing; "
                          "no follows, that was the right call."}
    fake_llm.queue_tool_use("session_complete", summary)
    fake_llm.queue_json({"notes": ["you wanted to follow them, then argued yourself out of it"]})
    fake_llm.queue_tool_use("session_complete", summary)
    with levers(agent_loop=True, gremlin_quiet_end=True, bluesky=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.social", duration_minutes=5))
    assert result.success, result.message
    texts = [json.dumps(m) for c in fake_llm.calls for m in c.messages]
    assert any("[GREMLIN] you wanted to follow them" in t for t in texts)


def test_news_opens_her_social_session_and_answers_by_topic(app, fake_llm, levers, monkeypatch, tmp_path):
    """news (her news by her topics, lever news): her social session opens with what's
    new in her topics beside her inbox, and the news tool answers in it."""
    import json
    import news
    from rss import ParsedFeedItem, RSSFeed, save_feed, store_new_items
    from rss.persistence import items_for_reading, set_item_triage
    from scheduler.actions import get_action_registry
    from social import config as social_config
    monkeypatch.setattr(social_config, "availability", lambda platform, data_dir=None: None)
    monkeypatch.setattr(news, "_state_path", lambda: tmp_path / "news" / "state.json")
    save_feed(RSSFeed(id="smoke-feed", daemon_id=news._daemon_id(), url="https://thinker.invalid/feed",
                      title="The Thinker", category="Labor"))
    store_new_items("smoke-feed", [ParsedFeedItem(guid="1", title="Warehouse strike wins a contract",
                                                  link="https://thinker.invalid/1", summary="It held.")])
    set_item_triage(items_for_reading(news._daemon_id())[0]["id"], ["Labor"], 0.9)
    fake_llm.queue_tool_use("use_tool", {"name": "news", "input": {"action": "new"}})
    fake_llm.queue_tool_use("session_complete", {"summary": "Read the strike news."})
    with levers(agent_loop=True, bluesky=True, news=True, gremlin_quiet_end=False):
        result = app.portal.call(lambda: get_action_registry().execute("session.social", duration_minutes=5))
    assert result.success, result.message
    assert "What's new in my topics" in fake_llm.calls[0].system_text
    assert "[Labor] Warehouse strike wins a contract" in fake_llm.calls[0].system_text
    answer = json.dumps(fake_llm.calls[1].messages[-1])
    assert "Warehouse strike wins a contract" in answer and "by_topic" in answer


def test_standup_session_sees_last_week_and_counts_once(app, fake_llm, levers, monkeypatch, tmp_path):
    """standup (Plans "Goals that drive", 13445297): one session through the registry. It opens
    with last week's book; it's this week's standup afterwards, so the menu stops offering it."""
    from datetime import datetime, timedelta
    import books
    import standup_turn
    from scheduler.actions import get_action_registry
    real_additions, real_mark = standup_turn.additions, standup_turn.mark
    monkeypatch.setattr(standup_turn, "additions", lambda: real_additions(data_dir=tmp_path))
    monkeypatch.setattr(standup_turn, "mark", lambda sid, st: real_mark(sid, st, data_dir=tmp_path))
    today = datetime.now().date()
    monday = today - timedelta(days=today.weekday() + 7)
    p = books.weekly_path(monday, tmp_path)
    p.parent.mkdir(parents=True)
    p.write_text("# Week\n\nA week of reading about sleep.\n\n---\nWritten by x.\n")

    fake_llm.queue_tool_use("session_complete", {"summary": "No plan this week; I'm still reading."})
    with levers(agent_loop=True, standup=True, babelr=True):
        result = app.portal.call(lambda: get_action_registry().execute("session.standup", duration_minutes=5))
    assert result.success, result.message
    first = fake_llm.calls[0]
    assert "## MY WEEK" in first.system_text and "A week of reading about sleep." in first.system_text
    assert "Written by x." not in first.system_text
    assert standup_turn.done_this_week(data_dir=tmp_path)
    with levers(standup=True, agent_loop=True, babelr=True):
        assert standup_turn.available(data_dir=tmp_path) is False
