# Goal formation and attainment: as built, and what a week-long track needs

Plan "Goals that drive", phase 1, item 13753497. Code only, as of daemon-core `d4fa2c12` (2026-12-17); no data was read. Companion to `goals-decision-points.md`.

## Short answer

Goals live in the `unified_goals` table, behind `UnifiedGoalManager` (`backend/unified_goals.py`). Today a goal is built to finish in one pass, not over a week. `spells/goal_executor.spell` runs every 10 minutes, takes the next actionable goal, runs one action, and marks the goal completed whether or not the action did anything. A goal has completion criteria, but nothing checks them. It has no measure, no deadline and no next-step field. Nothing puts a goal's progress in front of her unless she asks with a tool.

(A second `goals` table, `database/schema.py:778`, is never read or written.)

## Birth

Every goal starts as `proposed` (`unified_goals.py:474`). Its autonomy tier comes from its type (`_determine_autonomy_tier`, `:1003-1022`): learning and growth are LOW, research is MEDIUM, everything else is HIGH, and HIGH needs a person's approval. Her own top-level goals must have a description of at least 50 characters and at least 2 completion criteria (`:452-464`).

| Origin | Where | Type | Approval |
|---|---|---|---|
| She, by tool: `create_working_question`, `add_research_agenda_item`, `propose_initiative` | `handlers/goals.py:200, 303, 547` | working_question / research_agenda / initiative | HIGH: waits for a person. Missing criteria are filled with boilerplate (`DEFAULT_CRITERIA`, `:56-69`). |
| Her person | `POST /admin/goals`, `routes/admin/goals.py:351-370` | work by default | HIGH: proposed |
| A Thymos need depleted or urgent | `goal_orchestrator.py:344-417` | need_driven | Auto-approved by the orchestrator for every need but cognitive fatigue. 60-minute cooldown, and one open goal per need. |
| Thymos affect running high | `goal_orchestrator.py:419-478` | growth | Auto-approved. 120-minute cooldown. |
| The planner splitting an approved goal | `goal_planner.py:263-349` | initiative children | Auto-approved as "auto" |
| Wonderland | `wonderland/session_controller.py:844-888` | "exploration" (not a GoalType) | Forced active, with no approval step and `approved_by` null |
| Spell action `goals.create` | `scheduler/actions/goal_handlers.py:350-419` | any | No spell calls it |

How she gets the tools: in chat, only when the message passes a keyword check (`tool_selector.py:631`). In autonomous turns, they're in the tool catalog (`agent_loop/tools.py:105-166`).

So most goals that start moving on their own are the ones the system makes for her (needs, affect, planner children). The goals she proposes herself wait at HIGH tier for a person. Nothing reminds that person except the Synkratos approval queue.

## Progress

The record has `progress` (a JSON list), `completion_criteria`, `outcome_summary`, `priority`, `urgency`, `blockers`, `started_at` and `completed_at`. It has no deadline, review date, target, measure, next step or last-progress time.

`add_progress` (`unified_goals.py:1176-1188`) appends any dict with a timestamp. Each caller uses its own keys:
- her tools write `kind` = next_step, next_step_done, insight, source_reviewed, key_finding;
- the research runner writes `finding`/`source` with no kind (`research_session_runner.py:624-626`);
- the orchestrator writes `type`;
- the admin route writes `note`.

So counts disagree from one view to the next. Next steps exist only as progress entries, matched by their text (`handlers/goals.py:151-159`).

She sees progress only by pulling it: `review_goals` (which calls a question with no open next step "stalled") and `get_next_actions`. `get_active_summary` (`unified_goals.py:1371`) gives titles and descriptions, and only the admin chain preview calls it.

## End

- **The goal executor** completes after one action, unconditionally (`spells/goal_executor.spell` lines 90, 133, 146, 156, 167, 172; the last is "Generic completion"). A growth goal is completed even when its wake was refused. A working question the planner can't split becomes one research run, which is given no goal id, and then it's completed.
- **Parent roll-up** (`goal_orchestrator.py:630-672`) completes a parent when its children are done. It finds the children with a capped, most-recent-first list (`list_goals(limit=100)`), so older children can be missed.
- **She** can complete or abandon through her tools (`handlers/goals.py:172-181`). The tool also offers `paused` (`:639, :654`), but `_apply_status` raises "Unsupported status" for it, and `GoalStatus` has no paused state (`unified_goals.py:113-120`). That's a bug she can hit.
- **Others**: the research runner, Wonderland when a target is hit, the admin routes.
- **No staleness or expiry anywhere.** Wonderland goals that never hit their target stay active.

## What a week-long goal track needs that isn't there

1. **Completion tied to evidence.** The executor should record what the action did as progress and leave the goal open. Completion should come from her (or from a check against the goal's measure), not from "an action ran". This comes first: with it as is, giving goals weight (phase 2) points her at goals closed after one action.
2. **A measure and a next step as fields**, in her words: what "done" looks like, and the one thing to do next. Today they're free-text criteria nobody reads, and next steps matched by text. This needs a schema change (column plus migration).
3. **Time:** an optional target date, and a last-progress time, so a stall can be seen ("no progress in 4 days").
4. **A progress schema:** one `kind` vocabulary across her tools, the runner, the orchestrator and the admin route.
5. **Sessions that report back.** A goal wake keeps the goal id, and the session's outcome is written to that goal's progress (`agent_loop/wakes.py:466-497` keeps only the title today).
6. **Goals in front of her** without asking. See the decision-point map (ba90dd29 and the rest of phase 2).
7. **Her own goals not stuck at approval.** Her working questions and agenda items are HIGH tier, while system-made goals auto-approve. Whether her own should start at a lower tier is a decision for Kohl and for her, not a code fix.
8. **Smaller bugs:** `paused` (above); the orchestrator writes `phase:` into `context_summary`, and nothing reads it; `emergence_type` is in the table but not on `Goal`; `approve_goal` returns a goal it didn't change, so the admin route's 404 wording misleads.

Not verified here: whether Thymos emits `need.depleted`/`need.urgent` in practice (only the emitters and subscribers were read), and what `research.run_single` does inside.
