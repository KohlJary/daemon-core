# DRAFT pre-registration: what each subsystem contributes (the Haiku run)

**Status: draft.** Not registered and nothing has run. Plans: "What each of
Cass's subsystems contributes", phase 5 (d054a03f). Hypotheses, measures and
the analysis plan are still to be written; this file starts with the setup
decisions already made, so each one is on record, dated, before any run.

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
