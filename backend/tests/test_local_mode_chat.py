"""LLM_LOCAL_MODEL with the agent_loop_chat lever off (a new house's default): chat and the
other conversational calls go to the local model, not to Claude. A house set up with no API
key has nothing else to answer with (house 84ad2e0, 2026-12-16)."""
import asyncio

import chat_turn
import websocket_handlers as ws


class _Client:
    def __init__(self, model):
        self.model = model


def _clients(monkeypatch, provider="anthropic"):
    claude, local = _Client("claude-haiku-5-5"), _Client("qwen3:8b")
    monkeypatch.setitem(ws._state, "agent_client", claude)
    monkeypatch.setitem(ws._state, "ollama_client", local)
    monkeypatch.setitem(ws._state, "openai_client", None)
    monkeypatch.setitem(ws._state, "current_llm_provider", provider)
    monkeypatch.setitem(ws._state, "use_agent_sdk", True)
    return claude, local


def test_chat_turn_picks_the_local_model_even_when_claude_is_pinned(monkeypatch):
    claude, local = _clients(monkeypatch)
    monkeypatch.setenv("LLM_LOCAL_MODEL", "qwen3:8b")
    assert chat_turn._select_client(None) == (local, "local", "qwen3:8b")
    assert chat_turn._select_client("anthropic")[0] is local
    assert ws.conversation_client(claude) is local


def test_without_local_mode_nothing_changes(monkeypatch):
    claude, local = _clients(monkeypatch)
    monkeypatch.delenv("LLM_LOCAL_MODEL", raising=False)
    assert chat_turn._select_client(None)[0] is claude
    assert chat_turn._select_client("anthropic")[0] is claude
    assert ws.conversation_client(claude) is claude
    monkeypatch.setitem(ws._state, "current_llm_provider", "local")
    assert chat_turn._select_client(None)[0] is local  # the settings switch still works


def test_local_mode_starts_with_an_ollama_client_on_the_local_model(monkeypatch):
    import config
    import startup
    monkeypatch.setenv("LLM_LOCAL_MODEL", "qwen3:8b")
    monkeypatch.setattr(config, "OLLAMA_ENABLED", False)
    monkeypatch.setattr(config, "OPENAI_ENABLED", False)
    clients = startup.init_llm_clients(daemon_name="wren", daemon_id=None, use_agent_sdk=True)
    assert clients["ollama_client"] is not None
    assert clients["ollama_client"].model == "qwen3:8b"


def test_the_old_ollama_client_asks_for_the_shared_context_in_local_mode(monkeypatch):
    from agent_client import OllamaClient, ToolChain
    sent = {}

    class Resp:
        status_code = 200
        text = ""
        def json(self):
            return {"message": {"role": "assistant", "content": "hi"}, "done": True}

    class Http:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, url, json=None, timeout=None):
            sent["json"] = json
            return Resp()

    import httpx
    monkeypatch.setattr(httpx, "AsyncClient", Http)
    c = OllamaClient.__new__(OllamaClient)
    c.model, c.base_url = "qwen3:8b", "http://ollama:11434"
    chain = ToolChain(messages=[{"role": "user", "content": "hi"}], system_prompt="", tools=None)
    monkeypatch.setenv("LLM_LOCAL_MODEL", "qwen3:8b")
    monkeypatch.delenv("AGENT_LOOP_OLLAMA_NUM_CTX", raising=False)
    try:
        asyncio.run(c._call_ollama(chain))
    except Exception:
        pass  # only the request matters here
    assert sent["json"]["options"]["num_ctx"] == 24576
    monkeypatch.delenv("LLM_LOCAL_MODEL")
    try:
        asyncio.run(c._call_ollama(chain))
    except Exception:
        pass
    assert sent["json"]["options"]["num_ctx"] == 8192  # unchanged outside local mode


def test_local_mode_starts_without_an_api_key(monkeypatch):
    """The local dry run's vessel crash-looped on this check (2026-12-16)."""
    import pytest
    import startup
    monkeypatch.setattr(startup, "ANTHROPIC_API_KEY", None)
    monkeypatch.delenv("LLM_LOCAL_MODEL", raising=False)
    with pytest.raises(RuntimeError, match="LLM_LOCAL_MODEL"):
        startup.validate_startup_requirements()
    monkeypatch.setenv("LLM_LOCAL_MODEL", "qwen3:8b")
    startup.validate_startup_requirements()
