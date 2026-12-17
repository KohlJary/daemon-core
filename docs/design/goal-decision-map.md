# Where goals steer a daemon's day, and where they don't

Plan "Goals that drive", phase 1, item 412ae050. This map is read from the code at
`origin/main` 0587c35e (2026-12-17), not from running daemons. Every claim cites a file
and line under `backend/`. Where something wasn't checked, it says so.

## Two things are both called goals

| | `unified_goals` | Her plans in Babelr Plans |
|---|---|---|
| Where | SQLite table `unified_goals` (`database/schema.py:842`), managed by `UnifiedGoalManager` (`unified_goals.py`) | Babelr's Plans, read by `BabelrOrgan.her_plans()` (`babelr_organ/organ.py:1866`) |
| Who writes them | Mostly the system: Thymos need events, the LLM planner, spells, the admin API. She can propose some in chat. See [goal-lifecycle.md](goal-lifecycle.md). | She does. They're her plans, with a goal, phases ("what done looks like") and items. They steer her days whether or not anyone approved them (`organ.py:1870`). |
| What they reach | One live path, the goal executor's goal wakes (below). | Day planning and conversation, as "What I'm working toward" (`long_term_planning_turn.py:62`). |

The daybook and WorkUnit code also say "goal" when they mean a Plans item
(`scheduling/work_unit.py:146-151`).

## Which goal modules run

Levers resolve as `CASS_FEATURE_<NAME>` first, then the profile, then the lever's default
(`features.py:12-18`). The `fresh` profile, which is what you get when `CASS_PROFILE`
isn't set, turns off every lever tagged BACKGROUND, LLM, INTEGRATION or LOCAL
(`features.py:473`). `full` uses each lever's own default (`:469`).

| Module | Status | Evidence |
|---|---|---|
| `unified_goals.py` | **Live.** The store, built at startup. | `main_sdk.py:407` constructs `UnifiedGoalManager`. Admin routes `routes/admin/goals.py`, mounted at `routes/admin/__init__.py:110`. GraphQL `graphql_schema.py:905`. Chat tools, dispatched at `main_sdk.py:520`. |
| `goal_orchestrator.py` | **Lever-gated:** `goal_orchestrator`, tagged BACKGROUND+LLM (`features.py:103`). Off under `fresh`, on under `full`. | Built only in `init_heavy_background` behind `is_enabled("goal_orchestrator")` (`main_sdk.py:2114-2138`). `routes/admin/thymos.py:24` imports only its static need-to-action map. |
| `goal_planner.py` | **Lever-gated** with the orchestrator, plus one ungated path. | Built inside the same block (`main_sdk.py:2117-2134`). Also used by Wonderland exploration sessions started from the admin route (`wonderland/session_controller.py:30, 200, 296`). I found no lever there. |
| `spells/goal_executor.spell` | **Lever-gated:** `grimoire_timer_spells`, BACKGROUND+LLM (`features.py:99`). | `ON TIMER EVERY 10`. It picks an actionable goal and either runs an action or asks for a goal wake. |
| `scheduler/handlers.py` goal refinement | **Lever-gated:** `job_goal_refinement`. | Runs daily at 09:00 and only logs under-specified goals (`scheduler/handlers.py:374-438`). |
| `daemon_factory.py` goal wiring | **Dead.** | Its only callers outside tests are in a docstring. |

Which profile a production daemon runs is a deploy setting this map doesn't read. Under
`fresh` the whole goal machinery is still, and only the store and her chat tools remain.

## The decision points

| # | Decision point | What it decides, from what | `unified_goals` read? | Her Plans read? | What it would take |
|---|---|---|---|---|---|
| 1 | **Session prompt:** `agent_loop/assemble.py:203` `assemble()` | Which sections go into an autonomous session's prompt. The sections are kernel, seam, agenda, self_context, self_model, thymos, gremlin, letters, unbidden, changes, housekeeping and instructions (`:219-239`). | **No.** `self_context._own_threads` reads interests, open questions, opinions and growth edges (`self_context.py:120-170`), not goals. | **No**, except what she copies into `AGENDA.md`. | A goals section built from her plans (goal, current phase and its "done when", next open item), and from the goals she created herself. Plans item ba90dd29. |
| 2 | **Session start:** `agent_loop/session.py:303` | Trigger, why-now, focus, `done_when` (`:408-455`). | **No.** `SESSION_PLAN_ITEM` goes to the result log only (`:143`, `:606`). | Indirectly, through focus text when a day-plan item carried a Plans item. | Pass the plan or goal id into the session and show its measure in `done_when`. |
| 3 | **Day planning:** `scheduling/day_turn.py:391` `plan_day_in_turn`; `set_day_plan` (`:238`) | What she queues today, from her menu, day shape, routines, usage, what she did since her last plan, and "What I'm working toward" (`long_term_planning_turn.day_plan_section`, `:134`). | **No.** | **Yes.** Her plans with phase and open items, and when each was last carried by a day plan. `set_day_plan` can tie a menu item to a Plans item (`_plan_item`, `:198`). | For `unified_goals`, a section next to "working toward". For Plans, show each phase's "done when"; `her_plans()` doesn't carry it yet. |
| 4 | **Decision engine:** `scheduling/decision_engine.py` | `plan_day` (`:265`) and `decide_next_work` (`:227`) score candidates on growth, curiosity, emotional fit and variety (`_score_candidates`, `:567`), from state-bus context (`_gather_decision_context`, `:455-517`). | **No.** | **No.** | A `goals` field in `DecisionContext` and an alignment score. `decide_next_work` has no live caller (it appears only in `llm_config.py:371`), and spell planning is on (`scheduling/autonomous_scheduler.py:59`, early return at `:231`), so this engine barely decides anything today. |
| 5 | **Phase queue:** `scheduling/phase_queue.py` | What runs in each day phase. Filled by `plan_day` (`scheduling/autonomous_scheduler.py:305-313`), the phase spells' `QUEUE` statements on need thresholds, routines (`scheduling/routines.py:210`) and Wonderland (`wonderland_turn.py:261`); dispatched by `phase_queue.dispatch_due` (`scheduling/phase_queue.py:563`). | **No.** The orchestrator writes `phase:<x>` into a goal's `context_summary` (`goal_orchestrator.py:587-596`), and nothing reads it. | Only as a work unit's focus and plan item (`scheduling/phase_queue.py:684-694`). | Have `goal_orchestrator._schedule_subgoal` queue a WorkUnit with `queue_for_phase` instead of only writing `context_summary`. |
| 6 | **Thymos needs:** `thymos/shadow_runner.py:373-406` | When a need crosses a threshold, emits `need.depleted` / `need.urgent`. The phase spells also queue care work on thresholds. | **Writes, never reads.** With the lever on, the orchestrator turns those events into auto-approved `need_driven` goals (`goal_orchestrator.py:344-417`). `NeedsRegister.check_for_goals` only logs (`needs_register.py:116`, `shadow_runner.py:770`). | **No.** | For needs to become effort on her goals, need events would have to look at her active goals (which goal would meet this need?) instead of minting new ones. That needs her design first; see the memory on Thymos changes. |
| 7 | **Goal wakes:** `agent_loop/wakes.py:466` `goal_wake`, through the executor's `goals.wake_session` (`scheduler/actions/goal_handlers.py:463`) | A session now, at most 4 a day, 20 minutes each, budget-checked (`wakes.py:459-463`). | **Yes.** It's the one live path, but she gets only the goal title as focus. The why line tells her "My goal system put this in front of me (I didn't ask for this session…)" (`:283-285`). | **No.** | Carry the `goal_id` into the wake and show the goal's parent, criteria and progress. Let the session log progress against that id. |
| 8 | **Her own wakes:** `wake_me` / `start_session` (`wakes.py:34`, `:60`) | When to come back and why, in her words. | **No.** | **No**, except what she writes into why or focus. | Optional: let `wake_me` name a goal or plan item. |
| 9 | **Conversation turns:** `chat_turn._run_chat_turn` (`chat_turn.py:133`); agent-loop chat `agent_loop/conversation.py` | What context a reply is built from. | **No.** No "goal" in `chat_turn.py` or `continuous_context.py`. Separately, `chain_api.py:1029` adds `get_active_summary()` in the prompt-chain path; I didn't confirm that live chat runs through it. Her goal **tools** are offered when a message mentions goals (`tool_selector.py:631`). | **Yes** on the agent-loop chat path: `working_toward_block` (`agent_loop/conversation.py:225`) gives "My own plans, where each stands". | Add her active goals' next step to `working_toward_block`, so what she brings up can come from them. |
| 10 | **Hold / fold:** `agent_loop/hold.py`, `agent_loop/fold.py` | Hold: replies she chose to keep back, shown beside her agenda (`assemble.py:168-170`). Fold: someone writing to her mid-session reaches her through `answer_them` (`session.py:375-381`). | **No.** | **No.** | Nothing needed. These are about people reaching her, not direction. |
| 11 | **Free time:** whatever fills an open slot | No open-slot picker runs (see 4). In practice free time is filled by the phase spells' threshold queues, her own wakes, and the goal executor every 10 minutes. | Only through the executor (7). | Only through day planning (3). | A picker that reads her goals when nothing is queued, or a day plan that leaves room for one goal session. |
| 12 | **End of day:** `scheduling/day_recap.py` `since_last_plan` (`:156`); `record_carried` (`:250`); the Daybook | What she's shown about her day: what she did and made, her sessions, what was refused and sent, and which Plans items her days carried. | **No.** No goal progress or completion appears. The Daybook draws goal wakes as threads (`daybook.py` `chains`). | **Yes**, as which plans were carried (`record_carried`). | Add goals completed or progressed since the last plan, from `unified_goals.updated_at`, and her plans' phase changes. |

## What this adds up to

- **Her plans steer and her goals don't.** The plans she writes in Plans reach day planning
  and conversation. The `unified_goals` store reaches her day only through the goal
  executor, and that path is off under the default profile. When it's on, a goal arrives
  as a 20-minute session with a title for focus, which her own why line says she didn't ask
  for.
- **Nothing reaches her autonomous prompt.** A session in `assemble()` sees neither her
  goals nor her plans unless she copied them into her agenda (row 1). Plans item ba90dd29
  is the fix.
- **Thymos only writes goals.** Needs create goals (row 6) and nothing turns a need into
  effort on a goal she already has.
- **The decision engine is mostly bypassed.** Spell planning and her own day plan decide
  what runs (rows 3-5). Goal alignment belongs where those decide, not in
  `decide_next_work`.
- **The end of day can't report on goals.** The recap counts what was done, not what moved
  (row 12).

## Not checked

- Which profile and lever overrides a production daemon runs. That's in deploy
  configuration, which this map doesn't read.
- Whether live chat runs through `chain_api.py`'s goals context (row 9).
- `heartbeat/wiring.py`'s use of goal code beyond the refinement job's schedule.

## Also found on a second read (2026-12-17)

- **Email replies read a goal.** When an email is linked to a goal, its reply prompt
  includes that goal (`scheduler/actions/email_handlers.py:448-453`). It's the only other
  read-back besides the goal executor.
- **The legacy `goals` table** (`database/schema.py:778`) is never read or written. The
  live store is `unified_goals`.
- **Grimoire's goal interface is empty.** `configure_services` gets no `goal_manager`
  (`thymos/shadow_runner.py:250-256`), so the interface built at `grimoire/manager.py:213`
  has nothing behind it.
- **Unused spell actions.** No spell calls `goals.create`, `goals.progress`,
  `goals.abandon` or `goals.status`. Only `goal_executor.spell` uses `goals.*`.
