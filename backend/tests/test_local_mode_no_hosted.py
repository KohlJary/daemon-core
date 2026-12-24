"""Local mode (LLM_LOCAL_MODEL) never sends a request to a hosted model.

A Messages-API request with tools or images can't run on Ollama through
create_message, and used to fall back to the call site's hosted default
(claude-haiku-4-5), logged only as a warning. In local mode it now fails with a
clear reason instead, and nothing hosted is called."""
import asyncio

import pytest

import llm_caller
from llm_config import LLMConfigManager, ModelAssignment

HAIKU = "claude-haiku-4-5-20251001"
TOOLS = [{"name": "t", "description": "d", "input_schema": {"type": "object"}}]
IMAGE_MESSAGES = [{"role": "user", "content": [
    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AA=="}},
    {"type": "text", "text": "what is this"}]}]
TEXT = [{"role": "user", "content": "go"}]


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setenv("LLM_LOCAL_MODEL", "qwen3:14b")
    monkeypatch.delenv("LLM_LOCAL_SKIP", raising=False)


def hosted(fake_llm):
    return [c for c in fake_llm.calls if c.source.startswith(("anthropic", "openai"))]


def test_a_tool_request_in_local_mode_fails_instead_of_running_hosted_claude(local, fake_llm):
    fake_llm.queue_text("hosted answer")
    with pytest.raises(RuntimeError, match="local mode"):
        asyncio.run(llm_caller.create_message(
            "session.generic", model=HAIKU, max_tokens=50, tools=TOOLS, messages=TEXT))
    assert hosted(fake_llm) == []


def test_the_sync_caller_does_the_same(local, fake_llm):
    fake_llm.queue_text("hosted answer")
    with pytest.raises(RuntimeError, match="local mode"):
        llm_caller.create_message_sync(
            "session.generic", model=HAIKU, max_tokens=50, tools=TOOLS, messages=TEXT)
    assert hosted(fake_llm) == []


def test_an_image_request_in_local_mode_fails_instead_of_running_hosted_claude(local, fake_llm):
    fake_llm.queue_text("hosted answer")
    with pytest.raises(RuntimeError, match="local mode"):
        asyncio.run(llm_caller.create_message(
            "session.generic", model=HAIKU, max_tokens=50, messages=IMAGE_MESSAGES))
    assert hosted(fake_llm) == []


def test_the_refusal_is_recorded_where_failures_are_read(local, fake_llm):
    with pytest.raises(RuntimeError):
        asyncio.run(llm_caller.create_message(
            "session.generic", model=HAIKU, max_tokens=50, tools=TOOLS, messages=TEXT))
    from token_tracker import TokenUsageTracker
    summary = TokenUsageTracker().get_failure_summary()
    assert "session.generic" in str(summary), summary


def test_a_text_request_in_local_mode_still_runs_on_the_local_model(local, fake_llm):
    fake_llm.queue_text("local answer")
    msg = asyncio.run(llm_caller.create_message(
        "session.generic", model=HAIKU, max_tokens=50, messages=TEXT))
    assert msg.content[0].text == "local answer"
    assert fake_llm.calls[-1].source == "ollama"
    assert hosted(fake_llm) == []


def test_a_site_skipped_in_local_mode_stays_skipped(local, fake_llm):
    with pytest.raises(RuntimeError, match="No model assigned"):
        asyncio.run(llm_caller.create_message(
            "capability.summary", max_tokens=50, tools=TOOLS, messages=TEXT))
    assert fake_llm.calls == []


def test_outside_local_mode_tool_requests_still_stay_on_claude(monkeypatch, fake_llm):
    monkeypatch.delenv("LLM_LOCAL_MODEL", raising=False)
    LLMConfigManager().set("session.generic", ModelAssignment("ollama", "qwen2.5:14b"))
    fake_llm.queue_text("ok")
    asyncio.run(llm_caller.create_message(
        "session.generic", model=HAIKU, max_tokens=50, tools=TOOLS, messages=TEXT))
    assert fake_llm.calls[-1].source == "anthropic.async"


def test_an_openai_native_request_in_local_mode_never_runs_hosted_openai(local, fake_llm):
    fake_llm.queue_text("hosted answer")
    with pytest.raises(RuntimeError, match="local mode"):
        asyncio.run(llm_caller.openai_raw(
            "session.generic", {"model": "gpt-4o-mini", "messages": TEXT}))
    assert hosted(fake_llm) == []
