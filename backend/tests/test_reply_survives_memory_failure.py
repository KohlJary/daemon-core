"""A reply the model already gave is delivered even when saving it to memory fails.

finalize_chat_turn stored the exchange in ChromaDB before the conversation
itself; when the store raised (offline, no embedding model cached), the error
reached the entry point and the reply was dropped (POST /chat: 500; a Babelr
wake: marked failed). Now the turn goes on, the failure is logged, and the
exchange is kept in DATA_DIR/memory_unsaved so it can be saved later."""
import asyncio
import json
from types import SimpleNamespace

import pytest

import websocket_handlers as wh


class FailingMemory:
    def __init__(self):
        self.calls = 0

    async def store_conversation(self, **kw):
        self.calls += 1
        raise RuntimeError("embedding model unavailable (test)")


class OkMemory:
    def __init__(self):
        self.stored = []

    async def store_conversation(self, **kw):
        self.stored.append(kw)
        return "id"


class Conversations:
    def __init__(self):
        self.messages = []

    def add_message(self, **kw):
        self.messages.append(kw)

    def get_message_count(self, cid):
        return len(self.messages)

    def needs_auto_summary(self, cid, n):
        return False


@pytest.fixture
def turn(monkeypatch, tmp_path):
    convs = Conversations()

    async def tags(**kw):
        return {"text": kw["text"], **{k: [] for k in (
            "self_observations", "user_observations", "holds", "notes", "intentions",
            "stakes", "tests", "narrations", "milestones", "feels")}}

    state = {
        "memory": FailingMemory(), "conversation_manager": convs, "marker_store": None,
        "token_tracker": SimpleNamespace(record=lambda **kw: None), "daemon_id": None,
        "process_inline_tags": tags, "get_narration_metrics": lambda t: None,
        "generate_conversation_title": None, "generate_and_store_summary": None,
        "auto_summary_interval": 10, "state_bus": None,
    }
    for k, v in state.items():
        monkeypatch.setitem(wh._state, k, v)
    import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return SimpleNamespace(convs=convs, data=tmp_path)


def run(**kw):
    args = dict(user_message="hello there", raw_response="Hi.", clean_text="Hi.", animations=[],
                conversation_id="conv-1", user_id="u1", input_tokens=1, output_tokens=1,
                provider="local", model="fake", tool_iterations=0, summarize_requested=False,
                generate_title=False)
    args.update(kw)
    return asyncio.run(wh.finalize_chat_turn(**args))


def test_a_failed_memory_save_does_not_lose_the_reply(turn):
    out = run()
    assert out["clean_text"] == "Hi."
    assert [m["role"] for m in turn.convs.messages] == ["user", "assistant"]


def test_a_failed_memory_save_keeps_the_exchange_to_save_later(turn):
    run(memory_metadata={"source": "babelr"})
    files = list((turn.data / "memory_unsaved").glob("*.json"))
    assert len(files) == 1
    kept = json.loads(files[0].read_text())
    assert kept["user_message"] == "hello there"
    assert kept["assistant_response"] == "Hi."
    assert kept["conversation_id"] == "conv-1"
    assert kept["metadata"] == {"source": "babelr"}
    assert "embedding model unavailable" in kept["error"]


def test_a_failed_memory_save_is_logged(turn, caplog):
    with caplog.at_level("ERROR"):
        run()
    assert any("memory" in r.getMessage().lower() and r.levelname == "ERROR" for r in caplog.records)


def test_a_working_memory_save_is_unchanged(turn, monkeypatch):
    ok = OkMemory()
    monkeypatch.setitem(wh._state, "memory", ok)
    out = run()
    assert out["clean_text"] == "Hi."
    assert len(ok.stored) == 1
    assert not (turn.data / "memory_unsaved").exists()
