"""ollama_raw asks for no hidden thinking (qwen3 thinks by default on /api/chat,
and a reply that spends num_predict thinking comes back empty: Eris's Babelr
replies, 2026-11-24)."""
import asyncio

import llm_caller


def _capture(monkeypatch):
    seen = {}

    async def fake(url, endpoint, body, timeout):
        seen.update(body)
        return {"message": {"content": "hi"}, "prompt_eval_count": 1, "eval_count": 1}

    monkeypatch.setattr(llm_caller, "_ollama_request", fake)
    monkeypatch.setattr(llm_caller, "_record_response", lambda *a, **k: None)
    return seen


def test_no_hidden_thinking_by_default(monkeypatch):
    seen = _capture(monkeypatch)
    asyncio.run(llm_caller.ollama_raw("session.generic", {"model": "qwen3:14b", "messages": []},
                                      default_model="qwen3:14b"))
    assert seen["think"] is False


def test_a_caller_can_still_ask_for_thinking(monkeypatch):
    seen = _capture(monkeypatch)
    asyncio.run(llm_caller.ollama_raw("session.generic", {"model": "qwen3:14b", "messages": [], "think": True},
                                      default_model="qwen3:14b"))
    assert seen["think"] is True


def test_shared_context_size_unless_the_caller_sets_one(monkeypatch):
    """A different num_ctx rebuilds Ollama's runner, so native calls ask for the shared size
    (12-17: summaries and the broker's resident model kept evicting each other)."""
    from llm_config import ollama_num_ctx
    seen = _capture(monkeypatch)
    asyncio.run(llm_caller.ollama_raw("session.generic", {"model": "qwen3:14b", "messages": [],
                                                          "options": {"temperature": 0.2}},
                                      default_model="qwen3:14b"))
    assert seen["options"] == {"temperature": 0.2, "num_ctx": ollama_num_ctx()}
    seen = _capture(monkeypatch)
    asyncio.run(llm_caller.ollama_raw("session.generic", {"model": "qwen3:14b", "messages": [],
                                                          "options": {"num_ctx": 4096}},
                                      default_model="qwen3:14b"))
    assert seen["options"]["num_ctx"] == 4096


def test_one_local_model_unless_a_setting_says_otherwise(monkeypatch):
    """Sessions' local model follows OLLAMA_MODEL; it used to fall back to llama3.1 on its own."""
    import importlib
    import config
    monkeypatch.setenv("OLLAMA_MODEL", "qwen3:14b")
    monkeypatch.delenv("OLLAMA_CHAT_MODEL", raising=False)
    try:
        importlib.reload(config)
        assert config.OLLAMA_CHAT_MODEL == "qwen3:14b"
        from capability_registry import CapabilityRegistry
        assert CapabilityRegistry.__init__.__defaults__ is None or \
            "llama3.1:8b" not in (CapabilityRegistry.__init__.__defaults__ or ())
    finally:
        monkeypatch.undo()
        importlib.reload(config)
