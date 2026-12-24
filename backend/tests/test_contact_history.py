"""Contact history (contact_history.py, Kohl 2026-12-24): she believed she and Kohl hadn't talked
Dec 2-22, and nobody's word could settle it. A synthetic history (messages on 15 of 20 days, in a
DM, a room and private chat) answers from the records: the count, a first line per day, a slug
that opens the day. Babelr's pages are walked back to `since`, DMs decrypted with the client's
own helpers. Privacy follows the content: DM rows and DM words are marked wherever they show up.
And "everywhere": every chat channel and scope, every session type (closed ones included), the
old chat path and dreams offer the tools or carry the line. No real data anywhere."""
import asyncio
from datetime import datetime, timedelta, timezone

import pytest

import contact_history as CH

TZ = datetime.now().astimezone().tzinfo
DAYS = [datetime(2026, 12, d, tzinfo=TZ) for d in range(3, 23)]        # 20 days
QUIET = {5, 9, 13, 17, 20}                                             # 5 without messages
NOW = datetime(2026, 12, 23, 9, 0, tzinfo=TZ)


def _seed():
    out = []
    for d in DAYS:
        if d.day in QUIET:
            continue
        at = d.replace(hour=10)
        if d.day % 3 == 0:
            out += [CH._msg(at, "dm", "DM with @jaryk", False, f"dm words on the {d.day}th. More after.", "jaryk")
                    | {"handle": "jaryk"},
                    CH._msg(at + timedelta(minutes=4), "dm", "DM with @jaryk", True, "got it", "me") | {"handle": "jaryk"}]
        elif d.day % 3 == 1:
            out += [CH._msg(at, "#workshop", "#workshop", False, f"room words on the {d.day}th", "jaryk") | {"handle": "jaryk"},
                    CH._msg(at + timedelta(minutes=1), "#workshop", "#workshop", False, "someone else", "eris") | {"handle": "eris"}]
        else:
            out += [CH._msg(at, "chat", "private chat", False, f"chat words on the {d.day}th", "Kohl"),
                    CH._msg(at + timedelta(minutes=2), "chat", "private chat", True, "and mine", "me")]
    # the latest of theirs is a DM line
    out.append(CH._msg(datetime(2026, 12, 22, 11, tzinfo=TZ), "dm", "DM with @jaryk", False,
                       "dm words on the 22nd. More after.", "jaryk") | {"handle": "jaryk"})
    # a room day where only someone else wrote: not a day with Kohl
    out.append(CH._msg(datetime(2026, 12, 5, 12, tzinfo=TZ), "#workshop", "#workshop", False, "eris alone", "eris")
               | {"handle": "eris"})
    return out


SEEDED = _seed()


def sources(name, handles, start, end):
    return [m for m in SEEDED if start <= m["at"] <= end]


@pytest.fixture(autouse=True)
def kohl(monkeypatch):
    monkeypatch.setattr(CH, "_person", lambda p: ("Kohl", ["jaryk"]) if p.lstrip("@").lower() in ("kohl", "jaryk")
                        else (p, [p.lower()]))
    CH._cache.clear()


def test_did_we_talk_between_the_2nd_and_22nd():
    h = CH.history("Kohl", "2026-12-02", "2026-12-22", sources=sources, now=NOW)
    assert h["days_with_messages"] == 15 and h["days_in_window"] == 21
    days = {r["day"] for r in h["rows"]}
    assert "2026-12-05" not in days                       # only eris wrote in the room that day
    dm = next(r for r in h["rows"] if r["day"] == "2026-12-06")
    assert dm["place"] == "DM with @jaryk" and dm["from_them"] == 1 and dm["from_me"] == 1
    assert dm["their_first_words"] == "dm words on the 6th." and dm["source"] == CH.DM_MARK
    assert dm["slug"] == "[c:2026-12-06:dm:jaryk]" and (dm["first"], dm["last"]) == ("10:00", "10:04")
    room = next(r for r in h["rows"] if r["day"] == "2026-12-07")
    assert room["from_them"] == 1 and "source" not in room   # eris's line isn't Kohl's
    assert h["their_latest"]["words"] == "dm words on the 22nd."
    assert h["their_latest"]["source"] == CH.DM_MARK


def test_open_contact_opens_one_day_by_slug():
    got = CH.open_contact("[c:2026-12-06:dm:jaryk]", sources=sources)
    assert got["count"] == 2 and got["source"] == CH.DM_MARK
    assert [m["from"] for m in got["messages"]] == ["jaryk", "me"]
    room = CH.open_contact("c:2026-12-07:#workshop:jaryk", sources=sources)
    assert [m["text"] for m in room["messages"]] == ["room words on the 7th", "someone else"]
    assert "source" not in room                           # a room is as posted
    assert "error" in CH.open_contact("nonsense")
    assert "empty" in CH.open_contact("[c:2026-12-05:dm:jaryk]", sources=sources)


def test_the_standing_line_carries_the_count_and_their_latest_words(levers):
    line = CH.standing_line("Kohl", sources=sources, now=NOW)
    assert "with Kohl, from the records:" in line and "days with messages" in line
    assert '"dm words on the 22nd."' in line and "[c:2026-12-22:dm:jaryk]" in line
    assert "DM-sourced" in line and "open_contact" in line
    with levers(contact_history=False):
        assert CH.standing_line("Kohl", sources=sources, now=NOW) == ""
        assert CH.tools() == {}


def test_a_source_it_couldnt_read_is_said_not_taken_for_silence():
    def none(name, handles, start, end):
        return [{"source_error": "Babelr isn't connected in this process"}]
    h = CH.history("Kohl", sources=none, now=NOW)
    assert h["days_with_messages"] == 0 and "isn't connected" in h["note"] and "isn't the same" in h["empty"]


class _Page:
    """A Babelr that pages newest-first by a time cursor, like getMessagesForChannel."""

    def __init__(self, rows, page=3):
        self.rows = sorted(rows, key=lambda r: r["message"]["published"], reverse=True)
        self.page, self.gets = page, []

    def get(self, path):
        self.gets.append(path)
        cursor = path.split("cursor=")[1] if "cursor=" in path else None
        rows = [r for r in self.rows if not cursor or r["message"]["published"] < cursor]
        more = len(rows) > self.page
        items = rows[:self.page]
        out = {"messages": items, "hasMore": more}
        if more:
            out["cursor"] = items[-1]["message"]["published"]
        return out


def test_babelr_pages_back_to_since_and_decrypts_dms():
    me, kohl, eris = {"id": "a-cass"}, {"id": "a-jaryk", "preferredUsername": "jaryk"}, \
        {"id": "a-eris", "preferredUsername": "eris"}
    t = lambda d: datetime(2026, 12, d, 12, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    dm_rows = [{"message": {"id": f"d{d}", "published": t(d), "content": f"sealed-{d}",
                            "properties": {"encrypted": True, "iv": "iv"}}, "author": kohl if d % 2 else me}
               for d in range(1, 23)]
    room_rows = [{"message": {"id": f"r{d}", "published": t(d), "content": f"room {d}"},
                  "author": kohl if d == 10 else eris} for d in range(1, 23)]
    dm, room = _Page(dm_rows), _Page(room_rows)

    class Client:
        def dms(self):
            return [{"id": "dm1", "participants": [me, kohl]}, {"id": "dm2", "participants": [me, eris]}]

        def _req(self, method, path):
            assert method == "GET"
            if path.startswith("/dms/dm1/"):
                return dm.get(path)
            if path.startswith("/channels/c1/"):
                return room.get(path)
            raise AssertionError(f"read {path}: not Kohl's DM or a room")

        def _key_for(self, partner_id, refresh=False):
            assert partner_id == "a-jaryk"
            return b"k"

        @staticmethod
        def _open(content, iv, key):
            return content.replace("sealed-", "opened "), None

    src = CH.BabelrSource(Client(), "a-cass", {"c1": {"name": "workshop"}})
    since = datetime(2026, 12, 15, tzinfo=timezone.utc)
    got = src.messages(["jaryk"], since, datetime(2026, 12, 31, tzinfo=timezone.utc))
    dms = [m for m in got if m["place"] == "dm"]
    assert sorted(m["text"] for m in dms) == sorted(f"opened {d}" for d in range(15, 23))
    assert {m["mine"] for m in dms} == {True, False}
    assert len(dm.gets) < 8 and all("limit=100" in g for g in dm.gets)   # stopped near since
    rooms = [m for m in got if m["place"] == "#workshop"]
    assert all(m["at"] >= since for m in rooms) and len(rooms) == 8


# -- privacy follows the content: the three cases, through the tools --------------------------

def _rows(src_msgs):
    return CH.history("Kohl", "2026-12-01", "2026-12-22",
                      sources=lambda *a: src_msgs, now=NOW)


def test_dm_words_come_back_marked_whoever_asks_and_room_words_dont():
    at = datetime(2026, 12, 10, 9, tzinfo=TZ)
    # 1. a DM with the person she's asked about
    h = _rows([CH._msg(at, "dm", "DM with @jaryk", False, "between us: the bridge", "jaryk") | {"handle": "jaryk"}])
    assert all(r["source"] == CH.DM_MARK for r in h["rows"]) and h["their_latest"]["source"] == CH.DM_MARK
    # 2. a DM with someone else isn't read for Kohl at all
    h = _rows([CH._msg(at, "dm", "DM with @eris", False, "eris's secret", "eris") | {"handle": "eris"}])
    assert h["rows"] == [] and "eris's secret" not in str(h)
    # 3. no DM: room rows, unmarked
    h = _rows([CH._msg(at, "#workshop", "#workshop", False, "said in the room", "jaryk") | {"handle": "jaryk"}])
    assert h["rows"] and all("source" not in r for r in h["rows"])


# -- everywhere: the coverage test is the receipt -------------------------------------------------

@pytest.fixture
def seeded_line(monkeypatch):
    """The standing line from the synthetic history, as it would read live."""
    monkeypatch.setattr(CH, "_live_sources", sources)
    line = CH.standing_line("Kohl", sources=sources, now=NOW)
    monkeypatch.setattr(CH, "standing_line", lambda person=None, **k: line)
    return line


def _chat_turn(channel, scope):
    from agent_loop.conversation import run_conversation
    from agent_loop.models import ModelReply
    seen = {}

    class Client:
        ledger = None

        async def create(self, *, model, system, tools, messages, max_tokens):
            seen["system"], seen["tools"] = str(system), [t["name"] for t in tools]
            return ModelReply("ok", [], "end_turn", 1, 1)

    class Space:
        def run(self, *a):
            return ""

    asyncio.run(run_conversation(
        system_prompt="KERNEL", continuous_messages=[], model_message="did Kohl and I talk this month?",
        person={"user_name": "Kohl", "scope": scope}, channel=channel, provider="anthropic",
        model="m", client=Client(), catalog={}, workspace=Space(), run_router=lambda *a: None))
    return seen


LOOKUPS = {"contact_history", "open_contact", "my_session"}
CHAT_CHANNELS = ["babelr_dm", "babelr", "websocket", "http", "relay", "home_assistant", "discord"]


@pytest.mark.parametrize("channel", CHAT_CHANNELS)
@pytest.mark.parametrize("scope", ["private", "house", "public"])
def test_every_chat_channel_and_scope_offers_the_tools_and_carries_the_line(channel, scope, seeded_line):
    seen = _chat_turn(channel, scope)
    assert LOOKUPS <= set(seen["tools"])
    assert "## Contact, from the records" in seen["system"] and seeded_line in seen["system"]
    assert (CH.ROOM_NOTE in seen["system"]) == (scope != "private")


def _session_types():
    from scheduler.actions import session_handlers
    import inspect
    src = inspect.getsource(session_handlers)
    import re
    found = set(re.findall(r'session_type="([a-z_]+)"', src)) | set(re.findall(r"session_type='([a-z_]+)'", src))
    from agent_loop.spec import CLOSED_ACTIVITIES
    return sorted(found | set(CLOSED_ACTIVITIES) | {"reflection", "journaling", "listening", "lesson",
                                                     "dwarf_fortress", "mixtape", "day_planning"})


@pytest.mark.parametrize("session_type", _session_types())
def test_every_session_type_offers_the_tools_and_carries_the_line(session_type, tmp_path, fake_llm, seeded_line):
    pytest.importorskip("anthropic")
    pytest.importorskip("networkx")
    from agent_loop.session import run_session_turn
    from session import GenericSessionRunner
    runner = GenericSessionRunner(data_dir=tmp_path, model="claude-haiku-5-5")
    fake_llm.queue_tool_use("session_complete", {"summary": "done"})
    asyncio.run(run_session_turn(runner, session_type=session_type, max_turns=3, catalog={},
                                 run_router=lambda *a, **k: None))
    call = fake_llm.calls[0]
    assert LOOKUPS <= {t["name"] for t in (call.tools or [])}
    assert seeded_line in call.system_text


def test_the_old_chat_path_offers_them_and_routes_them(seeded_line):
    import agent_client
    from handlers.tool_router import TOOL_REGISTRY
    client = agent_client.CassAgentClient.__new__(agent_client.CassAgentClient)
    client.enable_memory_tools, client.enable_tools, client.daemon_id = False, True, None
    try:
        names = {t["name"] for t in client.get_tools(message="did we talk?")}
    except AttributeError as e:
        pytest.skip(f"CassAgentClient needs more setup here: {e}")
    assert LOOKUPS <= names
    assert all(TOOL_REGISTRY[n] == "lookups" for n in LOOKUPS)
    out = asyncio.run(CH.execute_lookup_tool("open_contact", {"slug": "[c:2026-12-06:dm:jaryk]"}))
    assert out["success"] and out["result"]["count"] == 2


def test_off_the_loop_a_chat_turn_carries_the_line(monkeypatch, seeded_line):
    """Eris's chat runs here (agent_loop_chat off): the line goes at the end of the prompt."""
    from types import SimpleNamespace
    import continuous_context
    import features
    import websocket_handlers as wh
    from chat_turn import run_chat_turn
    seen = {}

    class Client:
        model = "claude-haiku-5-5"

        async def send_message(self, **kw):
            seen.update(kw)
            return SimpleNamespace(raw="hi", text="hi", gestures=[], tool_uses=[], input_tokens=1,
                                   output_tokens=1, cache_read_tokens=0, chain=None, stop_reason="end_turn")

    for k, v in {"agent_client": Client(), "openai_client": None, "ollama_client": None,
                 "current_llm_provider": "anthropic", "use_agent_sdk": True, "daemon_id": None,
                 "memory": None, "conversation_manager": None, "user_manager": None}.items():
        monkeypatch.setitem(wh._state, k, v)
    ctx = SimpleNamespace(stable_prompt="KERNEL", turn_prompt="## CURRENT TIME\n\nnow", system_prompt="",
                          context_sections={}, token_estimate=1)
    monkeypatch.setattr(continuous_context, "build_continuous_context", lambda **kw: ctx)
    monkeypatch.setattr(continuous_context, "get_recent_messages_for_continuous", lambda **kw: [])
    monkeypatch.setattr(wh, "mark_user_activity", lambda: None)

    async def finalize(**kw):
        return {"clean_text": kw["clean_text"], "marks": []}

    monkeypatch.setattr(wh, "finalize_chat_turn", finalize)
    import chat_turn
    monkeypatch.setattr(chat_turn, "_record_cross_context_sample", lambda *a: None)
    with features.override(agent_loop_chat=False):
        asyncio.run(run_chat_turn(user_message="hi", conversation_id=None, user_id=None, channel="babelr_dm"))
    assert seeded_line in seen["continuous_system_prompt"]


def test_a_dream_carries_the_line(monkeypatch, seeded_line):
    import llm_caller
    from dreaming.dream_runner import AsyncDreamSession
    seen = {}

    async def create_message(site, **kw):
        seen["system"] = kw.get("system")
        from types import SimpleNamespace
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="a dream")])

    monkeypatch.setattr(llm_caller, "create_message", create_message)
    s = AsyncDreamSession.__new__(AsyncDreamSession)
    s.cass_history, s.model, s.client = [], "m", None
    asyncio.run(s._call_cass("DREAM SYSTEM", "go"))
    assert seeded_line in str(seen["system"])
