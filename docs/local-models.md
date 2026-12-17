# Running a daemon on a local model

One switch moves every model call the vessel makes to a model on your own machine:
`LLM_LOCAL_MODEL` (in `backend/.env`, or house.env for a house made by `./house up`, which
writes it when you type `local` at the key question). Set it to an Ollama model you've pulled,
say `qwen3:8b`, with `OLLAMA_BASE_URL` pointing at the server. Unset it and everything is as
it was.

## What runs local

Everything the daemon does with a model, through one router (`backend/llm_config.py`, which
`llm_caller` and the agent loop's model clients ask before every call):

- **Chat**, on every entry point. The agent loop's chat (lever `agent_loop_chat`) already did;
  since 2026-12-16 the older chat path, which a new house runs by default, does too, and so do
  the Babelr turns that keep nothing and the admin app's onboarding hello (they used to go to
  Claude regardless).
- **The agent loop and autonomous sessions**, when their levers are on.
- **Internal work**: summaries, journals, dreams, extraction, the rest of the call sites listed in
  `llm_config.CALL_SITES`. A call pinned to a particular Claude model runs on the local one too;
  nothing falls back to a hosted model.
- **The naming conversation** in `./house up` (the house's own `genesis_talk.py`).

`backend/tests/test_model_calls_route.py` fails if new code calls a provider without going through
the router, so this list doesn't quietly go stale.

## What's paused on a local model

Some of what writes to the daemon's self-model is skipped while local (its observations,
opinions, growth edges, identity snippet and the like): a small model's guesses about who the
daemon is shouldn't become who it is without review. The list is `DEFAULT_LOCAL_SKIPS` in
`llm_config.py`; `LLM_LOCAL_SKIP` replaces it (`none` skips nothing). Each skipped call has a
no-model fallback, so nothing breaks; the daemon just doesn't change its self-model on its own.

## What still needs Claude

- **`ask_daedalus`** (lever, off by default): in planning and change-proposal sessions the daemon
  can question Daedalus, a Claude Code agent on the vessel's own source, through the Claude Agent
  SDK. Off on a local model unless you have Claude Code and a key.
- **Benchmarks and research tools** (`benchmarks/`, `llm_bench/`, `scripts/`): not the daemon's
  runtime, and some call Anthropic directly.
- **The familiars in Kohl's house.** Daedalus, RoboKohl and the agents on Pandemonium run on
  Claude Code. They aren't part of daemon-core, and `./house up` doesn't make them.

## What isn't measured

That it works on a small model is tested (the setup, the naming conversation on qwen3:8b). How
well a daemon holds together over weeks on one, and what a small model does with the loop's
tools (wake_me, fold, hold) and the voice guard, hasn't been measured yet.

Only Ollama for now. llama.cpp's and LM Studio's OpenAI-style servers aren't something local
mode speaks.
