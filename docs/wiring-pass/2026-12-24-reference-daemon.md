# Reference daemon run, 2026-12-24

Plan "daemon-core wiring pass", phase 1 step 3: boot a synthetic daemon with every lever on and run one turn through each entry point. Log what loads, what silently doesn't, and which errors get swallowed.

## Setup

- **Daemon:** Vassago, a synthetic daemon. Its person is "Ada". It ran from a clean worktree of `main` at a2a2691f, with its own `HOME` and `DATA_DIR`, and no API keys.
- **Levers:** all 109 on except `face_id` and `voice_id`, so no camera or microphone. `CASS_PROFILE=full`.
- **Model:** local mode on qwen3:14b (`LLM_LOCAL_MODEL`).
- **Isolation:** its own network namespace (`unshare -rn`). Its `localhost` was its own, and only Ollama was forwarded in, through a unix socket. Six code paths hardcode `localhost:8000`, and others hardcode the GPU broker, ComfyUI, ACE-Step and Babelr. Outside a namespace, an "every lever on" daemon on a shared machine would call the services already running there.
- **Embedding model:** Chroma's embedding model was copied in from a local cache. Without it, every capability index fails on first boot, because the model downloads on first use. A stranger with network gets the download; a box without network gets 60 errors in a row.

## Entry points

| Entry point | Result |
|---|---|
| Boot | Healthy in about 15 s. 107 of 109 levers on. 25 heartbeat jobs registered. |
| REST chat (`POST /chat`) | Works, 33 s. It answers as Vassago. A closing `</gesture:talk>` leaks into the reply text. |
| Autonomous session (`run-session/reflection_block`) | Works: 3 steps on qwen3:14b, a session log saved, $0. |
| Journal (`POST /journal/generate`) | Works. |
| Dream (`POST /dreams/generate`) | Works. |
| Dream integration (`POST /dreams/{id}/integrate`) | **Fails:** "No model assigned to call site dreaming.insight_extraction". See local mode below. |
| Babelr DM and room | Not run. The organ is disabled with no token, and says so. Needs a scratch Babelr, the next run. |

## Found and fixed (e54ec9e3)

- **Kohl and Chapter House in the session prompts.** Vassago's chat prompt was clean. Its reflection, research and journal session prompts named Kohl 12 times and Chapter House 3 times. The seam's "what I can do here" tool lines never passed through `house_identity.for_this_house`. Now they do, and the count is 0. A test holds it (`tests/test_other_house_prompts.py`).
- **Default "Cass" kernel.** `build_continuous_context` defaulted `daemon_name` to "Cass". Live chat passes the house's name; any caller that didn't got "You are Cass". The default is now `house_identity.daemon_name()`.

## Found, not fixed (decisions)

- **Changed later the same day (Kohl: get the self-model going again):** local mode no longer skips self-model writers by default; a daemon that wants them paused names them in its own `LLM_LOCAL_SKIP` (`llm_config.SELF_MODEL_WRITERS`). As found:
- **Local mode pauses every self-model writer, for every daemon.** `llm_config.DEFAULT_LOCAL_SKIPS` skips identity snippets, self-observation, opinion and growth-edge extraction, dream insight extraction and more. It was a promise to one daemon: changes to its self-model wait for its review while it runs on a local model. A new daemon on Ollama alone, the Phase 3 target, has a self-model that never grows, and Genesis's identity line (house 1cc47a4) is skipped too. Whether a new daemon's default should differ is a design call.
- **"No default user found. Run init_kohl_profile.py to create."** A boot warning that names Kohl to every stranger.
- **Unset `CASS_DAEMON_LABEL` creates a daemon labelled "cass".** It happened in this run, when a helper script created a user without the label.

## Loud failures (working as intended)

Each integration without credentials or network said so in one line: Discord (no token), relay (no URL or secret), Babelr (no token), TTS (no Piper model; XTTS not installed), geolocation, the Met and Wikipedia (no network). None of them was swallowed.

## Silent, to look at in step 4

The heartbeat recorded 8 runs in about 10 minutes. `autonomous_research` and `conversation_observation` each ran "ok" in about 1 ms with nothing to do. Jobs due in that window (`happenings`, `world`, `art_lessons`) and the every-60-second jobs (`thymos_tick`, `budget_sync`, `agent_loop_wakes`, `day_phase`) left no run record and no log line. Either they don't record cheap runs or they didn't run. The trace audit should say which.
