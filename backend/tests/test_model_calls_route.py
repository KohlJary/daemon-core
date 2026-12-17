"""Every model call in the daemon's runtime goes through llm_config (llm_caller, the agent
loop's model clients), so LLM_LOCAL_MODEL can move all of it to a local model. The few places
that call a provider directly are listed here, each with why. A new direct call fails this test:
route it through llm_caller.create_message / call_llm, or add it here with its reason, and to
docs/local-models.md if it means something needs Claude."""
import re
import subprocess
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
# Research and one-off code, not the daemon's runtime.
NOT_RUNTIME = ("venv", "tests", "benchmarks", "llm_bench", "scripts", "spikes")
DIRECT = re.compile(r"\.messages\.(create|stream)\(|api\.anthropic\.com|claude_agent_sdk|"
                    r"chat\.completions\.create\(")

KNOWN = {
    "llm_caller.py": "the router itself: sends what llm_config resolved",
    "agent_client.py": "CassAgentClient, the Anthropic chat client; local mode chooses OllamaClient "
                       "instead (chat_turn._select_client, websocket_handlers.conversation_client)",
    "openai_client.py": "the OpenAI chat provider, chosen only when OPENAI_ENABLED and switched to",
    "token_tracker.py": "docstring examples only",
    "daedalus_bridge.py": "ask_daedalus (lever, off by default): Claude Code through the Claude "
                          "Agent SDK. Needs Claude; listed in docs/local-models.md",
}


def _sources():
    """The backend's own Python files: tracked ones when git is there (no virtualenvs)."""
    try:
        out = subprocess.run(["git", "ls-files", "*.py"], cwd=BACKEND, capture_output=True,
                             text=True, check=True).stdout.split()
        return [Path(f) for f in out]
    except (OSError, subprocess.CalledProcessError):
        return [p.relative_to(BACKEND) for p in BACKEND.rglob("*.py")
                if not any(part in ("venv", ".venv", "site-packages", "node_modules") for part in p.parts)]


def _direct_callers():
    found = set()
    for rel in _sources():
        if rel.parts[0] in NOT_RUNTIME or "site-packages" in rel.parts:
            continue
        path = BACKEND / rel
        if path.exists() and DIRECT.search(path.read_text(errors="ignore")):
            found.add(rel.as_posix())
    return found


def test_no_new_model_call_skips_llm_config():
    unknown = _direct_callers() - set(KNOWN)
    assert not unknown, (f"Direct model calls outside llm_config: {sorted(unknown)}. Route them through "
                         "llm_caller, or list them in KNOWN with why.")


def test_the_list_has_nothing_stale():
    gone = set(KNOWN) - _direct_callers()
    assert not gone, f"No longer call a provider directly, take them off KNOWN: {sorted(gone)}"
