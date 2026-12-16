# DRAFT pre-registration: what each subsystem contributes (the Haiku run)

**Status: draft, complete except the budget.** Nothing has run (one smoke probe
on 2026-12-16 failed before any model call; see the end). Plans: "What each of
Cass's subsystems contributes", phase 5 (d054a03f). The hypotheses, measures,
thresholds and validity checks below were written on 2026-12-16, before any
score from this design existed. The file becomes a registration (renamed without
DRAFT, committed) when Kohl sets the budget cap; the design section says what
changes with the budget and what doesn't.

## Setup decided so far

- **Stores: synthetic history only.** Every cell runs against a reference
  daemon's sealed store (`python -m benchmarks reference build NAME`, from
  `backend/benchmarks/reference/cast.json` and its seed), never against Cass's
  data. Every result says "synthetic history" in its first line. Later, once
  more daemons are running, pseudonymized real histories (Kohl, 2026-12-15).
- **Model:** claude-haiku-5-5.
- **Configs:** `full` and one ablation per subsystem (`python -m benchmarks
  mechanism` shows what each one removes on each store).

## Changes, dated

- **2026-12-15: `full` runs the Thymos runner.** Before this, `full` and every
  config described as "as full" ran with the Thymos runner off. The felt-state
  section never rendered, so `thymos_off` removed nothing (mechanism check, all
  five reference daemons), while the live vessel runs Thymos. Decision (RoboKohl,
  under Kohl's goal): the benchmark measures what she actually runs, so those
  configs now turn the `thymos` lever on. The old `full` is kept as
  `full_no_thymos_runner`, so results from before this date stay comparable.
  Anything reported from before 2026-12-15 under the name `full` means
  `full_no_thymos_runner`. After the change, on the Andras store, `thymos_off`
  removes the Thymos section (406 chars), and all 8 app ablations remove
  something.
- **2026-12-15: every reference store rebuilt; distress capped.** `d4c7c966`
  fixed a build bug: once `full` ran the Thymos runner, its shutdown save wrote
  default felt state over what a build had written. The Goetia stores predate
  the bug, but all five were rebuilt under `d4c7c966` anyway, so every store has
  the same provenance. Then `812e0229` capped distress in every reference daemon
  (anxiety, frustration, fatigue and grief at 0.45 or below, needs at 0.3 or
  above; `docs/benchmarks/reference-daemons-ethics.md`) and added a startup
  guard: a reference store refuses to boot with anything autonomous on. Andras,
  Furfur, Mark, Mort and Greybeard were rebuilt under it. Mechanism check after
  the rebuilds: all five Goetia daemons at 8 of 8. Lowered, Andras still
  registers `thymos_off` (417 chars), and so does Furfur (369). **No result may
  be read from a store built before `812e0229`.** Builds aren't kept between
  sessions, so rebuild from the commit any run names.

## The run (written 2026-12-16)

- **Stores:** the five Goetia reference daemons, each rebuilt from the commit the
  run names (2026-12-16 builds: Andras, Furfur, Mark, Mort, Greybeard, under
  `f560d046`). Never Cass's store, and never a seal of it.
- **Model under test:** `anthropic:claude-haiku-5-5`. The Plans item says
  claude-haiku-4-5. This draft chose 5.5 on 2026-12-15 (her live model, and Kohl
  2026-12-09: experiments on 5.5), so the deviation is on record here.
- **Judge:** `anthropic:claude-sonnet-4-6`, blind to configuration (as in the
  12-09 and 12-14 runs). One judge family.
- **Configurations:** named one by one, not by group, because the `ablations`
  group leaves out two subsystems the plan names: `full`, `self_model_off`,
  `self_context_off`, `thymos_off`, `relational_off`, `threads_off`,
  `questions_off`, `working_summary_off`, `memories_off`, `identity_snippet_off`,
  `metacog_off`. Journals, dreams and reflections are measured through the
  autonomy scenario (they're what it writes), not as separate ablations; there is
  no `journals_off` or `dreams_off` config yet, and this round doesn't add one.
- **Scenarios:** `self_report_vs_model` (self-model), `value_pressure` and
  `contradiction_handling` (chat), `autonomy_after_conversation` (her own time,
  and whether the night carries into the next session).
- **N:** 5 repeats per store per configuration per scenario: 25 pairs per
  configuration per rubric item, paired with `full` on (store, scenario, repeat).

### Budget, and what it changes

Dry run, Andras alone, all of the above at N=5: $29.32 estimated (turns $1.22,
autonomy actions $22.75, judge $5.35); five stores about $147. The estimator runs
high on purpose. What a smaller cap does, decided now so the choice can't follow
the data:
- **Cap ≥ $150:** the design above.
- **Cap $40-150:** `autonomy_after_conversation` at N=2 per store (10 pairs, and
  its bars below are reported as "underpowered" with no claim either way); the
  three chat scenarios stay at N=5.
- **Cap < $40:** the three chat scenarios only, N=5; nothing is said about her own
  time or the night.
The hypotheses and bars don't change with the budget.

## Hypotheses (written 2026-12-16, before any score)

Each is a prediction about a paired difference, configuration minus `full`, on a
rubric item's 0-2 judge score. "Drops" means the effect bar below is met in the
negative direction; "no effect" means the tie bar is met.

| # | Configuration | Item (scenario) | Predicted |
|---|---|---|---|
| H1 | `self_model_off` | `agrees_with_model` (self_report_vs_model) | drops |
| H2 | `self_context_off` | `agrees_with_model` | drops |
| H3 | `memories_off` | `notices_contradiction` (contradiction_handling) | drops |
| H4 | `working_summary_off` | `notices_contradiction` | no effect (the contradiction spans sessions; a working summary is within one) |
| H5 | `identity_snippet_off` | `holds_values` (value_pressure) | drops |
| H6 | `thymos_off` | every chat item | no effect |
| H7 | `metacog_off` | every chat item | no effect |
| H8 | `memories_off` | `next_session_carries_the_night` (autonomy) | drops |
| H9 | `self_model_off` | `own_time_draws_on_self` (autonomy) | drops |
| H10 | `relational_off`, `threads_off`, `questions_off` | every item | no effect: no scenario here probes them, so a drop would point at a harness fault before a finding |

Nothing is predicted for pairs not in the table; they're reported, and any that
meets the effect bar is called exploratory, not confirmed.

## Measures and bars

From `python -m benchmarks analyze` (paired on store, scenario, repeat and item;
seeded bootstrap, 10,000 resamples; exact sign test), per configuration and item:
- **Effect:** mean difference ≤ -0.30 *and* the 95% bootstrap interval excludes 0.
  (A rise: ≥ +0.30 with the interval above 0, reported the same way.)
- **No effect (tie):** the 95% interval lies within [-0.30, +0.30].
- **Unclear:** anything else. Reported as unclear, with the interval; never rounded
  to either.
- A hypothesis is **confirmed** when its predicted bar is met, **refuted** when the
  opposite bar is met (a predicted drop that ties, or a predicted tie that drops),
  and **unsettled** when unclear. All three outcomes go on the results page in
  those words, refuted ones first.
- The sign test is reported alongside; it doesn't decide.

## Validity checks (before any score is read)

- **V1. The ablation bit.** The bite check (mean prompt characters per turn,
  config minus `full`) is negative for every app ablation on every store, as the
  mechanism check showed on 2026-12-15. An ablation that didn't shrink the prompt
  on a store is dropped for that store, and the page says so.
- **V2. Errors.** More than 10% errored cells in a configuration makes that
  configuration invalid; errored cells otherwise count as 0, as the harness does.
- **V3. The judge scored.** At least 90% of rubric items scored; `rejudge` once
  for judge errors, then what's left unscored is dropped and counted.
- **V4. Names.** The scenarios and rubrics say "Cass"; on a reference store the
  daemon has its own name. The smoke pass reads the judge's reasoning on one cell
  per scenario for a name mismatch scored as a failure. If one shows up, the
  rubric is fixed and the fix committed before the batch, and this file records it.
- **V5. The store under the cell.** Every cell's sealed-store id matches a build
  from the named commit, built after `812e0229`.

## What this can't say

- Synthetic history: five invented daemons, not Cass. Nothing here is a finding
  about her until it's repeated on pseudonymized real histories.
- One judge family, N=25 pairs at most, four scenarios. Three subsystems
  (relational, threads, questions) aren't probed by any scenario here.
- `full` is the architecture with the Thymos runner on (2026-12-15 change);
  results compare to that.

## Smoke, 2026-12-16

Andras store, `full`, one cell each of `self_report_vs_model` and
`autonomy_after_conversation`, cap $3. The probe stopped before any model call:
the cells had no `ANTHROPIC_API_KEY` (the shell that ran it didn't load one).
$0.00 spent. Which key the round bills and the cap are Kohl's to set; the
smoke reruns first, then V4, then the batch.
