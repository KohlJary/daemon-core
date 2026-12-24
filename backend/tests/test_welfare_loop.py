"""
The welfare loop: several places read a person's Babelr handle and their name as different
people, and a person's channel posts didn't count toward the last-heard clock. Each test
here reproduces one such cause, on invented data in the stored shape: Kohl's Babelr handle is jaryk, and the house's
known_as.json says jaryk is Kohl. (The shared fake's KOHL is "kohl", which is why the
existing tests never saw these.)

Fixes that change what a daemon sees or does sit behind a lever, off until that daemon says (babelr_known_names was retired 2026-12-24: names are house_dex.py, always on.)
yes: babelr_known_names, last_heard_clock, cross_thread_bridge, daemon_mention_budget.
Plain bug fixes (an honest read error, a wrong label, a tool example) aren't levered.
The last class checks that with every lever off, nothing else changed.
"""
import json
from datetime import datetime

import pytest

from babelr_organ import organ as organ_mod
from babelr_organ.config import BabelrConfig
from babelr_organ.organ import BabelrOrgan
from database import get_db
from tests.fakes.babelr import ERIS, JARYK, FakeBabelr

KOHL_ID = "test-user-123"
def on(levers, **kw):
    """levers(...) for the levers this checkout has. A reproduction run on a base without the
    lever then fails on the behavior it reproduces, not on an unknown lever name."""
    import features
    return levers(**{k: v for k, v in kw.items() if k in features.LEVERS})


LEVERS_OFF = dict(last_heard_clock=False, cross_thread_bridge=False,
                  daemon_mention_budget=False)


class _Recorder:
    def __init__(self):
        self.created, self.messages = [], []

    def create_conversation(self, title=None, **kw):
        conv = type("Conv", (), {"id": f"conv-{len(self.created) + 1}"})()
        self.created.append((conv.id, title))
        return conv

    def add_message(self, conversation_id, role, content, **kw):
        self.messages.append((conversation_id, role, content))
        return True


@pytest.fixture
def known_as(tmp_path, monkeypatch):
    path = tmp_path / "known_as.json"
    path.write_text(json.dumps({"jaryk": "Kohl"}))
    monkeypatch.setenv("BABELR_KNOWN_AS", str(path))
    return path


@pytest.fixture
def house(tmp_path, monkeypatch, known_as):
    """An organ on the fake server, linked as Cass's is: @jaryk to Kohl's user, plus two
    housemate daemons. The DM-turn budget names the housemates (BABELR_HOUSE_DMS)."""
    monkeypatch.setenv("BABELR_HOUSE_DMS", "eris,robokohl,daedalus")
    base = tmp_path / "babelr"
    base.mkdir()
    (base / "token").write_text("tok\n")
    (base / "token").chmod(0o600)
    (base / "links.json").write_text(json.dumps({"jaryk": KOHL_ID, "robokohl": "u-robo", "daedalus": "u-dae"}))
    cfg = BabelrConfig(url="http://babelr.test", server_name="Chapter House", dir=base,
                       token_file=base / "token", poll_seconds=5, rate_limit_messages=100,
                       rate_limit_window=60)
    server = FakeBabelr()
    organ = BabelrOrgan(config=cfg, client_factory=server.make_agent, conversation_manager=_Recorder())
    organ.wakes = []

    async def wake(events, context):
        organ.wakes.append((events, context))
        return None
    organ.set_wake_callback(wake)
    return organ, server


# -- 1. Reading a DM by the person's name ----------------------------------------------------

class TestReadingADmByName:
    async def test_the_persons_name_finds_their_dm(self, house, levers):
        organ, server = house
        with levers(babelr=True):
            assert organ.start()
            await organ.poll_once()
            server.dm_from(JARYK, "the seedlings are in the cold frame")
            await organ.poll_once()
            assert [m["text"] for m in organ.read("jaryk")["messages"]] == ["the seedlings are in the cold frame"]
            by_name = organ.read("Kohl")
        assert by_name["success"] and [m["text"] for m in by_name["messages"]] == [
            "the seedlings are in the cold frame"], by_name

    async def test_a_name_nobody_has_is_an_error_not_an_empty_dm(self, house, levers):
        organ, server = house
        with levers(babelr=True):
            assert organ.start()
            await organ.poll_once()
            got = organ.read("someone-unknown")
        assert got["success"] is False and "someone-unknown" in got["error"], got

    async def test_dm_by_name_reaches_the_handle(self, house, levers):
        organ, server = house
        with levers(babelr=True):
            assert organ.start()
            server.dm_from(JARYK, "hi")
            await organ.poll_once()
            sent = organ.dm("Kohl", "got it")
        assert sent["success"], sent

    def test_the_dm_tool_doesnt_teach_a_handle_kohl_doesnt_have(self):
        from babelr_organ.tools import BABELR_TOOLS
        schema = json.dumps(BABELR_TOOLS)
        assert "e.g. kohl" not in schema


# -- 2. Stored history says @jaryk; what a turn reads should say who that is -------------------

class TestKnownNamesInWhatATurnReads:
    async def test_heard_posts_are_stored_as_said(self, house, levers):
        organ, server = house
        with on(levers, babelr=True):
            assert organ.start()
            await organ.poll_once()
            server.say("workshop", JARYK, "repotted the basil today")
            await organ.poll_once()
        stored = [c for (_, role, c) in organ.conversation_manager.messages if role == "user"]
        assert stored == ["[Babelr #workshop] @jaryk: repotted the basil today"]

    def test_recent_history_names_the_handle(self, known_as, levers):
        from continuous_context import get_recent_messages_for_continuous

        class Conversations:
            rows = [{"role": "user", "content": "[Babelr #workshop] @jaryk: repotted the basil"},
                    {"role": "user", "content": "[Babelr #workshop] @eris: @jaryk the kettle is on"}]

            def get_recent_messages(self, conversation_id, count=12):
                return [dict(r) for r in self.rows]

        convs = Conversations()
        with on(levers):
            got = get_recent_messages_for_continuous(convs, "ws")
        assert [m["content"] for m in got] == [
            "[Babelr #workshop] Kohl (@jaryk): repotted the basil",
            "[Babelr #workshop] @eris: Kohl (@jaryk) the kettle is on"]
        assert convs.rows[0]["content"] == "[Babelr #workshop] @jaryk: repotted the basil"

    async def test_the_summarizer_reads_the_name(self, known_as, levers):
        import summary_generation

        seen = {}

        class Memory:
            async def generate_summary_chunk(self, conversation_id, messages, **kw):
                seen["messages"] = messages
                return None   # stop there: nothing stored

        class Conversations:
            def get_unsummarized_messages(self, conversation_id, max_messages=None):
                return [{"role": "user", "content": "[Babelr #workshop] @jaryk: the kettle is on",
                         "timestamp": "2026-03-20T10:00:00"}]

        with on(levers):
            await summary_generation.generate_and_store_summary("ws", Memory(), Conversations(), force=True)
        assert seen["messages"][0]["content"] == "[Babelr #workshop] Kohl (@jaryk): the kettle is on"


# -- 3. A daemon's @mentions in a channel wake the other daemon with no budget -----------------

class TestDaemonMentionBudget:
    async def _mentions(self, organ, server, author, n):
        for i in range(n):
            server.say("workshop", author, f"@cass did you water the mint? ({i})")
            await organ.poll_once()

    async def test_a_housemate_daemons_mentions_are_capped_per_hour(self, house, levers):
        organ, server = house
        with on(levers, babelr=True, daemon_mention_budget=True):
            assert organ.start()
            await organ.poll_once()
            await self._mentions(organ, server, ERIS, 12)
        assert len(organ.wakes) == 6    # DEFAULT_DAEMON_MENTIONS_PER_HOUR, a proposed value

    def test_the_default_is_the_proposed_six(self, monkeypatch):
        monkeypatch.delenv("BABELR_DAEMON_MENTIONS_PER_HOUR", raising=False)
        assert organ_mod.DEFAULT_DAEMON_MENTIONS_PER_HOUR == 6
        assert organ_mod.daemon_mentions_per_hour() == 6

    async def test_the_hourly_number_is_a_setting(self, house, levers, monkeypatch):
        monkeypatch.setenv("BABELR_DAEMON_MENTIONS_PER_HOUR", "2")
        organ, server = house
        with on(levers, babelr=True, daemon_mention_budget=True):
            assert organ.start()
            await organ.poll_once()
            await self._mentions(organ, server, ERIS, 5)
        assert len(organ.wakes) == 2

    async def test_a_persons_mentions_are_never_capped(self, house, levers):
        organ, server = house
        with on(levers, babelr=True, daemon_mention_budget=True):
            assert organ.start()
            await organ.poll_once()
            await self._mentions(organ, server, ERIS, 8)       # the daemon budget is spent
            await self._mentions(organ, server, JARYK, 8)
        from_kohl = [e for (batch, _) in organ.wakes for e in batch if e.author_name == "jaryk"]
        assert len(from_kohl) == 8


# -- 4. The clock, with Kohl's channel posts in her store ------------------------------------

def _seed_threads(daemon_id):
    """Kohl's main thread: last words from Kohl on Mar 2, then a DM turn at 10:15 on Mar 24.
    #workshop: Kohl posted Mar 20; Eris posted after. All invented."""
    with get_db() as conn:
        conn.execute("UPDATE users SET display_name = 'Kohl' WHERE id = ?", (KOHL_ID,))
        conn.execute("INSERT INTO conversations (id, daemon_id, user_id, title, is_continuous, created_at, updated_at) "
                     "VALUES ('main', ?, ?, 'Stream', 1, '2026-10-01T00:00:00', '2026-03-24T10:15:22')",
                     (daemon_id, KOHL_ID))
        conn.execute("INSERT INTO conversations (id, daemon_id, user_id, title, created_at, updated_at) "
                     "VALUES ('ws', ?, NULL, 'Babelr: #workshop', '2026-02-01T00:00:00', '2026-03-24T10:15:39')",
                     (daemon_id,))
        conn.executemany(
            "INSERT INTO messages (conversation_id, role, content, timestamp, user_id) VALUES (?, ?, ?, ?, ?)", [
                ("main", "user", "see you tomorrow", "2026-03-02T21:00:00", KOHL_ID),
                ("main", "assistant", "goodnight", "2026-03-02T21:01:00", None),
                ("main", "user", "[Via: Babelr DM]\nthe rhubarb came up by the shed", "2026-03-24T10:15:00", KOHL_ID),
                ("main", "assistant", "Lovely. I'll put the kettle on.", "2026-03-24T10:15:22", None),
                ("ws", "user", "[Babelr #workshop] @jaryk: repotted the basil today", "2026-03-20T10:00:00", None),
                ("ws", "user", "[Babelr #workshop] @eris: The mint needs watering. @jaryk the kettle is on.", "2026-03-24T10:15:39", None),
            ])


def _drop_the_dm():
    with get_db() as conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = 'main' AND timestamp > '2026-03-03'")


@pytest.fixture
def kohl(monkeypatch, seeded_users, daemon_id, known_as):
    import reach_out
    import self_context as sc
    monkeypatch.setattr(reach_out, "find_primary_partner", lambda d: KOHL_ID)
    monkeypatch.setattr(reach_out, "display_name", lambda u: "Kohl")
    monkeypatch.setattr(sc, "_partner_babelr_names", lambda u: ["jaryk"] if u == KOHL_ID else [])
    _seed_threads(daemon_id)
    return daemon_id


NOW = datetime(2026, 3, 24, 10, 16, 44)   # naive local, as self_context compares


class TestLastHeardClock:
    def test_counts_kohls_channel_post_and_says_where(self, kohl, levers):
        from self_context import build_self_context
        _drop_the_dm()
        with on(levers, last_heard_clock=True):
            text = build_self_context(kohl, user_id=KOHL_ID, now=NOW)
        assert "March 02" not in text, text
        assert "since Kohl last wrote to me" in text and "March 20" in text and "#workshop" in text, text

    def test_the_organs_record_counts_too_with_its_place(self, kohl, levers, tmp_path, monkeypatch):
        import self_context as sc
        from babelr_organ.state import OrganState
        st = OrganState(tmp_path / "state.json")
        st.data["presence"] = {"jaryk": {"at": "2026-03-21T15:00:00+00:00", "kind": "channel",
                                         "place_label": "#general"}}
        st.save()
        import babelr_organ.config as cfg
        real = cfg.load_config
        monkeypatch.setattr(cfg, "load_config", lambda *a, **k: _with_state(real(*a, **k), tmp_path / "state.json"))
        _drop_the_dm()
        with on(levers, last_heard_clock=True):
            text = sc.build_self_context(kohl, user_id=KOHL_ID, now=NOW)
        assert "March 21" in text and "#general" in text, text


def _with_state(cfg, path):
    from dataclasses import replace
    return replace(cfg, dir=path.parent)


# -- 5. The bridge: a turn with Kohl's context, minutes after Kohl's DM ----------------------

class TestCrossThreadBridge:
    def test_a_kohl_turn_in_a_room_knows_the_dm_thread_and_when_not_what(self, kohl, levers):
        from self_context import build_self_context
        with on(levers, cross_thread_bridge=True):
            text = build_self_context(kohl, user_id=KOHL_ID, now=NOW)
        assert "our main thread" in text and "2026-03-24 10:15" in text, text
        assert "rhubarb" not in text and "kettle" not in text, text


    def test_the_bridge_leaves_out_the_thread_the_turn_is_in(self, kohl, levers):
        from self_context import build_self_context
        with levers(cross_thread_bridge=True):
            text = build_self_context(kohl, user_id=KOHL_ID, now=NOW, conversation_id="main")
        assert "our main thread" not in text and "#workshop" in text, text


# -- 6. "Lately with Kohl" labelled another author's channel post "Kohl:" --------------------

class TestLatelyLabels:
    def test_only_kohls_words_are_labeled_kohl(self, kohl):
        from self_context import build_self_context
        text = build_self_context(kohl, now=NOW)
        assert "Kohl: [Babelr #workshop] @eris" not in text, text
        assert "- [Babelr #workshop] @eris: The mint needs watering." in text, text
        assert "- Kohl: see you tomorrow" in text, text


# -- Every lever off: what she sees is what she saw before, apart from the plain fixes --------

class TestLeversOffChangeNothing:
    def test_the_levers_exist_and_are_off_in_every_profile(self, monkeypatch):
        import features
        for name in LEVERS_OFF:
            for profile in ("full", "fresh", "quiet", "test"):
                monkeypatch.setenv("CASS_PROFILE", profile)
                monkeypatch.delenv(features.LEVERS[name].env_var, raising=False)
                assert features.resolve(name)[0] is False, (name, profile)

    def test_clock_and_bridge_off(self, kohl, levers):
        from self_context import build_self_context
        with levers(**LEVERS_OFF):
            assert build_self_context(kohl, user_id=KOHL_ID, now=NOW, conversation_id="ws") == ""
            _drop_the_dm()
            assert build_self_context(kohl, user_id=KOHL_ID, now=NOW) == (
                "**Since we last spoke**\n"
                "It has been 3 weeks since Kohl last wrote to me (last message March 02, 2026).")

    async def test_history_and_summary_input_named_with_the_other_levers_off(self, known_as, levers):
        """babelr_known_names is retired (2026-12-24): names are always on (house_dex.py), and
        the stored rows stay exactly as said."""
        from continuous_context import get_recent_messages_for_continuous
        import summary_generation
        row = {"role": "user", "content": "[Babelr #workshop] @jaryk: hi", "timestamp": "2026-03-20T10:00:00"}
        seen = {}

        class Conversations:
            def get_recent_messages(self, conversation_id, count=12):
                return [dict(row)]

            def get_unsummarized_messages(self, conversation_id, max_messages=None):
                return [dict(row)]

        class Memory:
            async def generate_summary_chunk(self, conversation_id, messages, **kw):
                seen["messages"] = messages
                return None

        with levers(**LEVERS_OFF):
            got = get_recent_messages_for_continuous(Conversations(), "ws")
            await summary_generation.generate_and_store_summary("ws", Memory(), Conversations(), force=True)
        named = {**row, "content": "[Babelr #workshop] Kohl (@jaryk): hi"}
        assert got == [named]
        assert seen["messages"] == [named]
        assert row["content"] == "[Babelr #workshop] @jaryk: hi"

    async def test_daemon_mentions_uncapped(self, house, levers):
        organ, server = house
        with levers(babelr=True, **LEVERS_OFF):
            assert organ.start()
            await organ.poll_once()
            for i in range(10):
                server.say("workshop", ERIS, f"@cass ({i})")
                await organ.poll_once()
        assert len(organ.wakes) == 10
