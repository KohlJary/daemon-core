# The map: what the vessel is now

Plans ed221e7f ("Babelr as the daemon frontend", phase 6). The operator tool gets rewritten from
this, not from the sprawl (spec/babelr-daemon-frontend.md). It's drawn from the code on
2026-12-16 (daemon-core 9cc9fab8), every edge traced to a file and line; nothing in it was read
from anyone's data. One daemon runs per process today: the per-daemon context exists
(daemon_context.py) but only tests and the stores' folder lookups use it yet (Plans da6eb8e8,
ca1eb782, 73e9c66e).

`[name]` is a lever: `is_enabled("name")` in features.py, set by `CASS_FEATURE_<NAME>` or the
profile. Ask features.py for a lever's default; under the default `fresh` profile, anything in the
background or that calls a model is off.

## 1. The whole

A message comes in, becomes one chat turn, and the turn reads and writes the stores. With
nobody talking, the rhythm writes the same stores. Governance holds what runs on its own.

```oph
┌─ Ways in (main_sdk.py, babelr_organ/, discord_bot/, routes/) ──────────────────────────────────┐
│ WebSocket /ws; POST /chat; Babelr DMs and channels [babelr]; Discord @mention [discord];       │
│ Home Assistant voice [home_assistant]; the mobile relay [relay]                                │
│ All behind the route guard: default deny; token roles user, admin, daedalus, plugin, door,     │
│ companion_intake; record and room tokens checked by their own routes; localhost bypass on      │
│ Apart: the visitor door [visitor_door] is one plain call: public self, no tools, no memory     │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  every way in above ends at run_chat_turn
                                                 ▼
┌─ A chat turn (chat_turn.py) ───────────────────────────────────────────────────────────────────┐
│ 1. the context builder writes the prompt (continuous_context.py): kernel + her life            │
│ 2. _select_client picks Anthropic, OpenAI or Ollama (POST /chat is pinned to Anthropic)        │
│ 3. the model answers; its tools go through handlers/tool_router.py to the organs; with         │
│    [agent_loop] + [agent_loop_chat] the whole turn runs on the agent loop instead              │
│ 4. finalize (websocket_handlers.py) stores the turn, routes inline tags (self-observations,    │
│    <feel:...> to Thymos, facts about people), runs the summarizer every N messages             │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  reads and writes
                                                 ▼
┌─ Inner stores (drawing 3) ─────────────────────────────────────────────────────────────────────┐
│ SQLite (database/schema.py): conversations, messages, the self-model tables, journals,         │
│ dreams, thymos_state, people, threads, open questions; ChromaDB cass_memory (one               │
│ collection, many types); the self-model graph (JSON + its own collection); DATA_DIR files      │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 ▲
                                                 │  also written, unasked, by
┌─ Rhythm (drawing 2) ───────────────────────────┴───────────────────────────────────────────────┐
│ Synkratos or Heartbeat (a clock with a budget gate); Thymos (needs and affects, 60 s);         │
│ Grimoire spells (on a day phase, a need, a timer); the phase queue; autonomous sessions        │
│ (11 kinds); nightly at 00:05: journals, the dream, the identity snippet, reach-outs            │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  what it does on its own, under
                                                 ▼
┌─ Governance (features.py, autonomy.py, scheduler/budget.py) ───────────────────────────────────┐
│ levers: CASS_FEATURE_<NAME>, then CASS_PROFILE (fresh by default: nothing in the               │
│ background, nothing that calls a model; full keeps each lever's own default)                   │
│ autonomy: a STOP file kill switch, calls per piece per hour (60; none under full), a log       │
│ budget: DAILY_BUDGET_USD split by category. A model call through llm_caller inside             │
│ autonomous work asks autonomy first; a turn someone started is never refused (llm_caller.py)   │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 2. The rhythm: what runs with nobody talking

Clocks wake triggers; triggers fire spells; spells queue work for a day phase or run an action;
actions start sessions. Some jobs skip all that and sit on the clock directly.

```oph
┌─ Clocks, started at startup (main_sdk.py startup_event, start_deferred_tasks) ─────────────────┐
│ Synkratos [scheduler]: 1 s tick, system jobs and a category queue (scheduler/core.py)          │
│ Heartbeat [heartbeat, off by default]: 1 s tick, work registry, budget gate, run log           │
│   (heartbeat/). When on, it adopts the jobs, Thymos's tick and the spells; the others stand    │
│   down. When off, each runs on its own loop. Same work either way, two paths                   │
│ Thymos [thymos]: 60 s tick; needs decay, affects drift to baseline (thymos/shadow_runner.py)   │
│ DayPhaseTracker: every 60 s, emits day_phase.morning/afternoon/evening/night                   │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  ticks, needs, day phases, timers
                                                 ▼
┌─ Grimoire: 15 spells in spells/*.spell (grimoire/; DSL in docs/GRIMOIRE_DSL.md) ───────────────┐
│ ON event.day_phase.*: the four phase spells                                                    │
│ ON need.X < n: 7 care spells [grimoire_need_spells]                                            │
│ ON TIMER EVERY n: goal_executor, rss_monitor, art_study [grimoire_timer_spells]                │
│ ON MANUAL: research_synthesis (the three timer spells can be run by hand too)                  │
│ QUEUE puts work on the phase queue (scheduling/phase_queue.py); TASK runs an action now;       │
│ each spell runs as autonomy piece spell:*                                                      │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  QUEUE waits for its phase, then
                                                 ▼
┌─ Action registry (scheduler/actions/): research.*, session.*, goals.*, journal ... ────────────┐
│ session.* runs an autonomous session: reflection, research, synthesis, meta_reflection,        │
│ consolidation, growth_edge, curiosity, world_state, creative, writing, knowledge_building      │
│ on session/generic_runner.py, or agent_loop/session.py when [agent_loop] is on                 │
│ Sessions also start from chat tools (solo reflection, research) and admin routes               │
└────────────────────────────────────────────────┬───────────────────────────────────────────────┘
                                                 │  writes
                                                 ▼
┌─ Session logs (logs_dir/<type>/<date>) and the inner stores ───────────────────────────────────┐
│ each session's own tools write journals, the self-model, research notes, the wiki              │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

┌─ Jobs straight on the clock (scheduler/system_tasks.py, heartbeat/wiring.py) ──────────────────┐
│ github_metrics 6 h; idle_summarization 1 h when idle; place_days 1 h; autonomous_research      │
│ 5 min (wiki batch, approved research requests); goal_refinement 09:00                          │
│ Heartbeat only: conversation_observation 30 min, agent_loop_wakes 60 s, happenings 10 min,     │
│ world 5 min, social_watch 5 min, budget_sync 60 s, runlog_prune 03:30                          │
│ daily_journal 00:05 [job_daily_journal]: the day's journals, then the nightly dream, the       │
│ identity snippet, and nightly_reach_out [reach_out], which can DM by Babelr or send email      │
└────────────────────────────────────────────────────────────────────────────────────────────────┘
```

Dreams have no scheduler of their own: they run inside `daily_journal` (scheduler/handlers.py:204),
and `phase_night.spell` queues memory maintenance and consolidation for the night phase.

## 3. The inner stores: who writes, who reads

| Store | Where | Written by | Read by |
|---|---|---|---|
| Conversations and messages | SQLite `conversations`, `messages` (conversations.py) | finalize, every turn (websocket_handlers.py:417) | the context builder's working summary (continuous_context.py:359); "lately" (self_context.py) |
| Working summary | `conversations.working_summary` | the summarizer, every N messages or on `<memory:summarize>` (summary_generation.py:148) | the context builder (continuous_context.py:359) |
| Vector memory | ChromaDB `cass_memory`, one collection told apart by `type` (memory/core.py, config.py:59) | finalize: conversation (websocket_handlers.py:384); summarizer: summary; journals: journal; self-model tools: self-observation | the context builder: recent timeline (continuous_context.py:532), semantic recall (:387, :457) |
| Self-model | SQLite: profiles, growth edges, opinions, observations, milestones, snapshots (self_model.py) | her self-model tools (handlers/self_model.py); inline `<record_self_observation>` at finalize; journals (journal_generation.py:522-604); dream integration (dreaming/insight_extractor.py:246, from routes/dreams.py) | the public slice, for public rooms like Discord (continuous_context.py:299); the full profile only with `[prompt_self_model_chat]`, off by default (:290, features.py:238); journals and dreams as seeds |
| Self-model graph | `self_model_graph.json` + Chroma `self_model_graph_nodes` (self_model_graph.py) | the self-model's observation and milestone callbacks (self_model.py:917, :2581) | the session runners, journals, the self-model hold, the GraphQL schema |
| People | SQLite `peopledex_*` (peopledex.py) | finalize, facts about people (context_helpers.py) | the context builder (continuous_context.py:313) |
| Threads, open questions | SQLite `conversation_threads`, `open_questions` (memory/threads.py, memory/questions.py) | inline tags at finalize (context_helpers.py:774, :854); open questions also from the world integrator (world/integrator.py:233) | the context builder (:331, :345); "lately" |
| Thymos | SQLite `thymos_state`, `thymos_snapshots` (thymos/) | its own tick; every state-bus event (main_sdk.py:1866); `<feel:...>` tags (context_helpers.py:219) | the chat prompt, `[prompt_thymos]` (continuous_context.py:209, placed :741); journals; dreams; sessions (agent_loop/assemble.py:112); spells, through needs |
| Journals | SQLite `journals` and Chroma type `journal` (memory/journals.py) | `daily_journal` (journal_generation.py) | recall; "lately" (lately.py:216) |
| Dreams | SQLite `dreams` (dreaming/integration.py) | the nightly dream (dreaming/dream_runner.py:344) | "lately" (lately.py:204); dream integration |
| State bus | in memory (state_bus.py) | new messages (conversations.py:336); Thymos needs and affects; dreams | Thymos; the context builder's snapshot (continuous_context.py:166) |

The prompt builders: chat uses `build_continuous_context` (continuous_context.py) with the kernel
from `get_temple_codex_kernel` (agent_client.py:78); autonomous sessions use
`agent_loop/assemble.py`; the visitor door builds its own, public self only (visitor_door.py).

## 4. The organs: how she acts outward

"On its own" means something starts it without her calling a tool in a turn.

| Organ | Where | Lever | On its own? |
|---|---|---|---|
| Babelr: DMs, channels, posting | babelr_organ/ | `babelr` | answers what comes in; posts through her tools |
| Reach-out | reach_out.py | `reach_out` | **yes**: nightly, by Babelr DM (:365) or email (:676) |
| Email | email_organ.py, gmail.py | `gmail`; inbox checks `phase_email` | inbox checks yes; sending through a tool |
| Outreach drafts | outreach/review_queue.py | auto-approve only with `outreach_auto_approve` | no: a person approves (routes/admin/outreach.py:102, or Babelr's Review with `outreach_review_babelr`) |
| Bluesky, Tumblr | social/ | `bluesky`, `tumblr`; watcher `social_watch` | the watcher reads on its own; posts only through a tool |
| Discord | discord_bot/, handlers/discord.py | `discord` | answers @mentions |
| Home Assistant | handlers/home_assistant.py | `home_assistant` | a 60 s refresh reads; acts through a tool |
| Person lookup | person_lookup.py | `person_lookup` | no |
| House wiki (read-only) | house_wiki.py | `house_wiki` | no |
| GitHub publish | workshop.py:560 | `github_publish` | no |
| Music (ACE-Step), images (ComfyUI) | music/, image_generation/ | none found | no |
| GPU broker | gpu_broker_client.py | `gpu_broker` | used by llm_caller, not a tool |

## 5. Two of the same: what Consolidation can merge

Found while drawing (for Plans 8246b6b6). Each is a fact about the code, not a decision.

- **Two clocks for the same jobs.** Synkratos and Heartbeat both run the system jobs, Thymos's
  tick and the spells; `[heartbeat]` picks one. Plus legacy loops in journal_tasks.py and
  background_tasks.py, used only if Synkratos fails to start and `[legacy_background_loops]`
  is on (main_sdk.py:2651-2681).
- **Three prompt builders.** Chat uses continuous_context.py. The older path in
  agent_client.py:2141-2244 (and a copy in openai_client.py:256) looks unused for chat, since
  chat_turn.py always passes the continuous prompt. Sessions use agent_loop/assemble.py.
- **The self-model embedded twice:** the graph's own Chroma collection and `cass_self_observation`
  entries in `cass_memory`, both mirroring SQLite. **Journals stored twice** (SQLite and Chroma,
  with reindex logic to keep them in step, memory/journals.py:560).
- **Two felt states:** the state bus's "Feeling" line, stripped from the prompt when Thymos is on
  (continuous_context.py:169).

Looks dead (verify before cutting): `thymos_shadow_log` is read by routes/admin/thymos.py and
written by nothing; `AutonomousScheduler.plan_day` never runs (`USE_SPELL_PLANNING=True`, it only
logs); `scheduling/contradiction_scheduler.py` is only re-exported. `docs/thymos/event-wiring.md`
says Thymos never reaches the prompt; it has since #108.

## What isn't here

The admin frontend's pages (spec/babelr-daemon-frontend.md lists them); the frontends; voice
and TTS; the companion and genesis flow (companion_arrival.py, companion_interview.py, companion_layers.py); the benchmark harness.
Where an organ's outbound call wasn't traced to the line (music, images, Home Assistant,
outreach after approval), the table says where it lives, not how it sends.
