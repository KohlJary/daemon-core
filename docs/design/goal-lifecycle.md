# How a goal is born, measured and ended: as built, and what a week-long track needs

Plan "Goals that drive", phase 1, item 13753497. Read from the code at `origin/main`
0587c35e (2026-12-17). Paths are under `backend/`. The companion map,
[goal-decision-map.md](goal-decision-map.md), covers where goals reach her day. Like that
map, this one covers two things that are both called goals: the `unified_goals` store and
her plans in Babelr Plans.

## The `unified_goals` store

### Born

Every goal goes through `UnifiedGoalManager.create_goal` (`unified_goals.py:425`) and starts
as `proposed` (`:473-474`). Its type sets its autonomy tier (`_determine_autonomy_tier`,
`:1003-1022`):
- `learning` and `growth` are low.
- `research` is medium.
- Everything else is high and needs approval (`:471`). That includes `work`, `initiative`,
  `need_driven`, `working_question` and `research_agenda`.

A goal she proposes herself (`created_by == "cass"`, no parent) must have a description of
at least 50 characters and at least two completion criteria, or creation fails
(`:452-464`).

| Origin | Path | What it gets |
|---|---|---|
| **Her**, in chat | Tools `create_working_question`, `add_research_agenda_item`, `propose_initiative` (`handlers/goals.py:200, 303, 547`), offered when her message mentions goals (`tool_selector.py:631`). In agent-loop sessions they're reachable only through `find_tools` / `use_tool`. | High tier, so it waits as `proposed` until someone approves it. An initiative is "surfaced for Kohl's attention" (`handlers/goals.py:580`). |
| **Her person**, through the admin API | `POST /admin/goals` (`routes/admin/goals.py:350-368`); approve at `:412-420`. | Whatever the request says. Starts as proposed. |
| **A need** (Thymos) | `need.depleted` / `need.urgent` turned into `need_driven` goals by the orchestrator (`goal_orchestrator.py:344-417`). `affect.high` turns into `growth` goals (`:419-478`). | Auto-approved by "orchestrator" (`:406-409`), except `cognitive_rest`. There's a 60- or 120-minute cooldown per need and a duplicate check (`:223-226`, `:700-723`). Lever `goal_orchestrator`. |
| **The planner** (an LLM) | When a top-level goal is approved, `GoalPlanner.create_plan` splits it into 3-6 `initiative` sub-goals (`goal_orchestrator.py:480-514`, `goal_planner.py:263-332`). | Auto-approved. Same lever. |
| **Spells** | `TASK goals.create` (`scheduler/actions/goal_handlers.py:350-401`). | Approved only if the spell says `auto_approve`. |
| **Wonderland** | Exploration presets (`wonderland/session_controller.py:858-867`). | Type `exploration`, which isn't in `GoalType` (`unified_goals.py:100-110`), set straight to `active` without approval. |

In practice her own path is the narrowest. Her proposals wait on a person, while the
system's goals approve themselves.

### Shape

The `Goal` dataclass (`unified_goals.py:233-269`) has:
- type, status, autonomy tier
- approval fields
- priority (P0-P3) and urgency
- parent and project
- blockers
- an interest-alignment score
- `progress` (a list of entries)
- `completion_criteria` and `outcome_summary`
- source ids, and timestamps

Statuses are `proposed`, `approved`, `active`, `blocked`, `completed` and `abandoned`
(`:113-120`). There are **no time fields**: no deadline, horizon or review date.

### Measured

Progress is text. `add_progress` appends an entry with a timestamp (`unified_goals.py:1176-1188`).
- **Who writes it:** her tools (insights, next steps, findings, `log_progress`;
  `handlers/goals.py:211-442`), the system (decomposition, failures, spell updates), the
  admin route (`routes/admin/goals.py:514-525`), and research sessions.
- **What reads it back:** her `review_goals` and `get_next_actions` count entries and find
  open next steps (`handlers/goals.py:151-159, 466, 518-521`). The executor reads the
  planner's metadata to pick an action (`goal_planner.py:372-382`).
- **What never reads it:** nothing compares progress or `completion_criteria` with an end
  state. The planner's prompt doesn't include progress (`goal_planner.py:228-234`). The
  executor picks by priority, urgency and age (`goal_orchestrator.py:784-796`).

### Ended

- **Completed:** `complete_goal` (`unified_goals.py:802-816`) sets the status and an optional
  outcome. Ways it happens:
  - She marks a goal resolved, which records no outcome (`handlers/goals.py:172-173`).
  - The admin route.
  - The goal executor, right after a single action, with boilerplate outcomes.
  - `execute_goal` once an action is queued (`goal_orchestrator.py:871-897`).
  - A parent closes itself when all its children are done (`:630-669`).
- **Abandoned:** `abandon_goal` keeps the reason in `rejection_reason` (`:818-842`). Her tool,
  the admin route, a spell, the duplicate cleanup and a rejected proposal can all do it.
- **Deleted:** `DELETE /admin/goals/{id}` removes the row.
- **Expired or superseded:** no such status exists.
- **After the end:** the orchestrator counts completions and rolls up parents
  (`goal_orchestrator.py:287-289`). In the code read for this doc, nothing writes a journal
  entry, a memory or a reflection when a goal ends. I didn't search every subscriber to
  `goal.completed`.

## Her plans in Babelr Plans

- **Born:** she creates them herself with her `babelr_plans` tool. Each has a goal, phases
  with "what done looks like", and items. They steer her days without needing approval
  (`babelr_organ/organ.py:1870`).
- **Measured:** by structure, not text. Items get done, and "where she is" is the first
  phase with something still open (`organ.py:1884-1889`). Her day plans record which plan
  each day carried (`scheduling/day_recap.py:250` `record_carried`), and the "working
  toward" text says how many days since a plan was last carried
  (`long_term_planning_turn.py:97-101`).
- **Ended:** a plan's status goes to `done` or `archived`, and it drops out of
  `her_plans()` (`organ.py:1879`).
- **Gap:** each phase's own "done when" text isn't carried into what she reads
  (`her_plans()` returns only the phase number, title and status, `organ.py:1894-1896`).

## What a week-long goal track needs that isn't there

| Need | As built | What it would take |
|---|---|---|
| A horizon | No time fields on `Goal`; Plans phases have none either. | A `horizon` / `review_at` on the goal, set when it's born. |
| Being worked across days | The executor closes a goal after one action. Goal wakes carry only a title as focus and no goal id (`agent_loop/wakes.py:466-496`). | Goal wakes and her own sessions carry a goal id. A session logs progress to it, and the goal stays open until its measure is met. |
| A measure that decides | `completion_criteria` is never checked. Plans phases have "done when", but she doesn't see it. | Show the measure where she works (Plans item ba90dd29), and let ending ask "is the measure met?" in her words. |
| A pause | Her tool offers `paused` (`handlers/goals.py:639, 654`), but `_apply_status` rejects it as unsupported (`:181`). No status exists for it. | A `paused` status with a reason and a resume date. |
| Daily check-in | None. The daily refinement job only logs (`scheduler/handlers.py:374-438`). | A line in her day plan: each active goal, what moved yesterday, today's next step. |
| End-of-week review | None anywhere. | A weekly session or Daybook view: what each goal did this week, kept, changed or ended, in her words. |
| Ending with a reflection | Completion writes at most a short outcome. | Ending asks her what it came to, and keeps that with the goal and in her record. |
| Her goals equal to the system's | Her proposals wait for approval; the system's approve themselves. | That's a decision about whose goals steer. It's for her and her person, not for this doc. |
| One goal system, or two that agree | `unified_goals` and her Plans run side by side with no link. | Either make Plans the place her goals live and keep `unified_goals` for system work, or link them. Phase 2 of this plan chooses. |

## Also found on a second read (2026-12-17)

- **The executor completes goals whatever happened.** Every branch of
  `spells/goal_executor.spell` marks the goal complete after its one action (lines 90, 133,
  146, 156, 167, 172). That includes a growth goal whose `goals.wake_session` was refused,
  and the "Generic completion" fallback. A goal the planner can't split becomes one
  `research.run_single`, which is given no goal id. Fix this before goals carry weight in
  phase 2, or the weight lands on goals closed after one run.
- **Parent roll-up can miss children.** `_check_parent_completion` finds children with a
  capped, most-recent-first `list_goals(limit=100)` (`goal_planner.py:351-354`).
- **Progress has four key vocabularies.** Her tools write `kind`, the research runner
  writes `finding`/`source` with no kind (`research_session_runner.py:624-626`), the
  orchestrator writes `type`, and the admin route writes `note`. So agenda counts in
  `handlers/goals.py:377-378, 409-410` skip what the runner logged.
- **Smaller:** `emergence_type` is in the table (`database/schema.py:897`) but not on
  `Goal`. `approve_goal` returns a goal it didn't change, so the admin route's 404 wording
  (`routes/admin/goals.py:420-422`) misleads.
