# Where goals should steer, and don't: the decision-point map

Plan "Goals that drive", phase 1, item 412ae050. Code only, as of daemon-core `d4fa2c12` (2026-12-17). No data was read. Whether a lever is on for a given daemon depends on that daemon's environment, and this note doesn't record it. Lever defaults are given instead, which are what `CASS_PROFILE=full` uses.

## Short answer

None of the places that decide what a daemon does reads her goals (`unified_goals`): not the autonomous prompt, the day plan, the decision engine, the phase queue, chat, nor wake/hold/fold. Goals come back in only through the Grimoire `goal_executor` spell, which runs on a timer, and through the email reply prompt when an email is linked to a goal. The day plan does read *plans*, but those are her Babelr plans (`babelr_organ.her_plans()`), a different store.

## The map

| Decision point | Where | Reads goals? | What it would take |
|---|---|---|---|
| Autonomous turn prompt, `assemble()` | `backend/agent_loop/assemble.py:203-246`. The sections are agenda, self_context, self_model, thymos, gremlin, letters, unbidden, changes, housekeeping, instructions (`:218-240`) | **No.** "Agenda" is her AGENDA.md plus held replies (`:161-179`). Goal tools can be found through `find_tools` (`agent_loop/tools.py:105-166`). | A `goals` section in that list, behind its own prompt lever: active goals, next step and measure, budgeted. This is item ba90dd29. |
| Day plan | `scheduling/day_turn.py:391` `plan_day_in_turn` (with `agent_loop` on). Otherwise `decision_engine.plan_day` (`scheduling/decision_engine.py:265`) one-shot. Started by `spells/morning_routine.spell:28` through `planning.generate_day_plan` | **No.** Its additions are the menu, Babelr plans, day shape, routines and recap (`day_turn.py:403-444`). | A goals block next to `toward` (`day_turn.py:427-435`), and plan items that can carry a `goal_id`. This is item ec228674. |
| Decision engine | `SchedulingDecisionEngine` (`scheduling/decision_engine.py:192`). Inputs come from `_gather_decision_context` (`:455-517`): affect, activity, growth edges, curiosity, budget | **No.** `DecisionContext` (`:152-189`) has no goals field. | Add `active_goals` from `get_actionable_goals()` (`unified_goals.py:1214`) and a goal weight in `_score_candidates` (`:567`). `decide_next_work` (`:227`) has **no caller**, so `plan_day` is the only live use. This is item 9b858d94. |
| Phase queue | `PhaseQueueManager` (`scheduling/phase_queue.py:93`). Filled by the scheduler, Grimoire `QUEUE`, routines, replan and Wonderland | **No.** The orchestrator writes `phase:<phase>` into a goal's `context_summary` (`goal_orchestrator.py:585-596, 620-626`), and nothing reads it back. | Queue a WorkUnit carrying the goal id where that mapping is written. |
| Thymos needs | `thymos/shadow_runner.py:392, 406` emit `need.depleted`/`need.urgent`. `GoalOrchestrator._handle_need_depleted` (`goal_orchestrator.py:344-417`) creates need-driven goals | **Writes** goals. Nothing feeds goal progress back into her felt state. `NeedsRegister.check_for_goals` (`thymos/needs_register.py:116`) has no caller. | Goal progress and stalls as Thymos inputs. This is item 0ecf3912. |
| Goal executor | `spells/goal_executor.spell` (`ON TIMER EVERY 10`, lever `grimoire_timer_spells`) → `scheduler/actions/goal_handlers.py:16, 71` | **Yes.** It takes the next actionable goal, runs one action, and marks the goal complete (spell lines 90, 133, 146, 156, 167, 172). | See the lifecycle note: it completes without checking. |
| wake_me | `agent_loop/wakes.py:86-168`, fired by `check_wakes` (`:336`). Goals enter only through `goal_wake` (`:466-497`), from the `goals.wake_session` action | **Partly.** The goal's title is the session's "why". The goal id isn't kept, and nothing writes the outcome back. | Keep `goal_id` on the wake (`:492-494`), show the goal's detail in `wake_why`, and write the session's result to `progress`. |
| hold / fold | `agent_loop/hold.py`, `agent_loop/fold.py` | **No**, and they don't need to: they handle reply timing and mid-session arrivals. | Nothing. |
| Chat turn | `chat_turn.py:174, 209` → `build_continuous_context` (`continuous_context.py:92-405`) | **No.** The chain prompt accepts `goals_context` (`chain_api.py:1231`), but no chat caller passes it. Goal tools are offered only on a keyword match (`tool_selector.py:631`). | A goals section in the continuous context behind a lever. This is item 1721de56, which is about bringing a goal up when it fits, not a status line. |
| Email reply | `scheduler/actions/email_handlers.py:448-453` | **Yes**, when the email is linked to a goal. | Nothing. |

## Live, lever-gated, or dead

- **unified_goals** (`UnifiedGoalManager`): live. It's the store, built at boot (`main_sdk.py:2114-2141`) and used by her goal tools (`handlers/goals.py`), the admin API (`routes/admin/goals.py`), GraphQL (read-only) and the research runner.
- **goal_orchestrator**: lever `goal_orchestrator` (`features.py:103`), on by default, so on in `full` and off in `fresh`. It subscribes to need, affect and goal events. `execute_goal`/`execute_next` (`:829, :935`) have no callers.
- **goal_planner**: runs when a top-level goal is approved (`goal_orchestrator.py:480-565`). It makes an LLM call (`goal_planner.subgoals`) and auto-approves the children it makes.
- **Goal actions** `goals.*` (`scheduler/actions/__init__.py:442-450`): only `goal_executor.spell` calls them. `goals.create`, `goals.progress`, `goals.abandon` and `goals.status` have no spell caller.
- **Refinement job** (`scheduler/handlers.py:374-446`, lever `job_goal_refinement`): counts under-specified goals and logs them. It decides nothing.
- **Grimoire's goal interface** (`grimoire/manager.py:213, 464`): built but given no `goal_manager` (`thymos/shadow_runner.py:250-256`), so it's empty.
- **The `goals` table** (`database/schema.py:778`): nothing reads or writes it. `unified_goals` is the live table.
- **State bus** `GoalQueryableSource` (`sources/goal_source.py`, registered `main_sdk.py:447`): answers `query_state` and GraphQL only. It's not in any prompt.

## What this says for phase 2

The store is live and fills on its own (needs, the planner), but nothing that steers her day reads it. The cheapest change with the most effect is a goals section in `assemble()` (ba90dd29). It's one place, and the day-plan turn uses `assemble()` too, so the day plan would see her goals as well. Then the decision engine's context (9b858d94), and then sessions that write back to the goal they came from. The goal executor's unconditional completion (see `goals-lifecycle.md`) should be fixed before goals carry weight, or the weight lands on goals that were closed after one action.
