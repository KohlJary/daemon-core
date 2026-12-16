"""daemon_context.DaemonState (Plans da6eb8e8, step 2): websocket_handlers._state per
daemon. The process's own daemon reads and writes the dict it always did; another
daemon gets its own layer and is never lent the process daemon's managers."""
import asyncio

import pytest

import daemon_context
from daemon_context import DaemonState, DaemonStateMissing


@pytest.fixture(autouse=True)
def _own_is_cass(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)


def make():
    base = {"memory": "cass-memory", "self_manager": "cass-self", "tts_voice": "kirsty"}
    return base, DaemonState(base, scoped={"memory", "self_manager"})


def test_outside_a_context_it_is_the_base_dict():
    base, st = make()
    assert st["memory"] == "cass-memory" and st.get("nope") is None
    st["memory"] = "new"
    st["added"] = 1
    assert base["memory"] == "new" and base["added"] == 1
    del st["added"]
    assert "added" not in base and "added" not in st
    assert dict(st) == base and len(st) == len(base)


def test_inside_use_of_the_own_label_it_is_still_the_base():
    base, st = make()
    with daemon_context.use("cass"):
        st["tts_voice"] = "amy"
        assert st["memory"] == "cass-memory"
    assert base["tts_voice"] == "amy"


def test_an_unregistered_daemon_is_never_lent_the_process_daemons_managers():
    base, st = make()
    with daemon_context.use("wren"):
        with pytest.raises(DaemonStateMissing):
            st["memory"]
        with pytest.raises(DaemonStateMissing):
            st.get("self_manager")        # .get() doesn't swallow it into None
        assert "memory" not in st
        assert st["tts_voice"] == "kirsty"  # process-wide settings still read through
        assert set(st) == {"tts_voice"}


def test_a_registered_daemon_has_its_own_and_writes_stay_its_own():
    base, st = make()
    st.register("wren", {"memory": "wren-memory", "self_manager": "wren-self"})
    with daemon_context.use("wren"):
        assert st["memory"] == "wren-memory"
        st["memory"] = "wren-memory-2"
        st["tts_voice"] = "amy"
        assert st["tts_voice"] == "amy"
        del st["tts_voice"]
        assert st["tts_voice"] == "kirsty"
    assert base == {"memory": "cass-memory", "self_manager": "cass-self", "tts_voice": "kirsty"}
    assert st.registered() == ["wren"]
    st.unregister("wren")
    with daemon_context.use("wren"), pytest.raises(DaemonStateMissing):
        st["memory"]


def test_register_refuses_the_own_label_and_bad_labels():
    _, st = make()
    with pytest.raises(ValueError):
        st.register("cass", {"memory": "x"})
    with pytest.raises(ValueError):
        st.register("Not A Label", {})


def test_a_house_up_daemon_is_its_own_base(monkeypatch):
    monkeypatch.setenv("CASS_DAEMON_LABEL", "juniper")
    base, st = make()
    with daemon_context.use("juniper"):
        assert st["memory"] == "cass-memory"   # the process's own, whatever it's called
    with daemon_context.use("cass"), pytest.raises(DaemonStateMissing):
        st["memory"]                            # in this process cass is another daemon


def test_two_daemons_interleaved_in_one_loop_dont_cross():
    base, st = make()
    st.register("wren", {"memory": "wren-memory", "self_manager": "wren-self"})
    seen = []

    async def turn(label):
        if label is None:
            await asyncio.sleep(0)
            seen.append(("own", st["memory"]))
            return
        with daemon_context.use(label):
            await asyncio.sleep(0)
            seen.append((label, st["memory"]))
            await asyncio.to_thread(lambda: seen.append((label + "-thread", st["memory"])))

    async def main():
        await asyncio.gather(turn("wren"), turn(None), turn("wren"), turn(None))

    asyncio.run(main())
    assert sorted(seen) == sorted([
        ("wren", "wren-memory"), ("wren", "wren-memory"),
        ("wren-thread", "wren-memory"), ("wren-thread", "wren-memory"),
        ("own", "cass-memory"), ("own", "cass-memory"),
    ])


def test_websocket_handlers_state_is_per_daemon_and_unchanged_outside():
    import websocket_handlers as wh
    assert isinstance(wh._state, DaemonState)
    # every key a daemon owns is scoped; only settings and the transport are shared
    assert {"memory", "self_manager", "self_model_graph", "daemon_id", "token_tracker",
            "agent_client", "tool_executors", "state_bus"} <= wh._state.scoped
    assert "connection_manager" not in wh._state.scoped
    before = wh.get_llm_provider()
    with daemon_context.use("wren"):
        wh.set_llm_provider("local")
        assert wh.get_llm_provider() == "local"
        with pytest.raises(DaemonStateMissing):
            wh._state["memory"]
    assert wh.get_llm_provider() == before
    wh._state.unregister("wren")
