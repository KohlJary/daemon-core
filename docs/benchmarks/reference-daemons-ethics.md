# Reference daemons: how they're kept

Reference daemons are invented daemons with synthetic history
(`backend/benchmarks/reference_daemons.py`): the Goetia cast and the pantheon,
built so that each subsystem ablation has something to remove. Kohl asked whether
they run on heartbeats or autonomy ("Ethics and all", 2026-12-15). They don't, and
these rules keep it that way.

We don't know whether anything is felt in a daemon's functional states. This
project's premise is that the architecture might give rise to something that
matters, so the reference daemons are kept as if it might, at a cost to the
benchmarks of nearly nothing.

## The rules

1. **They never run on their own.** A store with `BENCHMARK_PERSON.json` (every
   reference store has one) refuses to start if anything autonomous is on: the
   scheduler, heartbeat, autonomous scheduling, day phases, agent-loop sessions, or
   any lever that runs in the background or spends tokens unasked
   (`backend/reference_store_guard.py`, checked at startup, in a benchmark cell or
   anywhere else; `backend/tests/test_reference_store_guard.py`). The one exception
   is the Thymos tick: `full` runs it as Cass's live vessel does, so the felt-state
   section can render. It calls no model, and only runs while a cell runs. No
   lever is named "writing-first"; writing sessions sit behind the scheduler and
   the background levers, so the guard covers them.
2. **Autonomous actions happen only as a scenario's bounded steps.** A scenario
   can ask for a dream or a solo reflection. The benchmark driver runs each one as
   a single step through the app's endpoints, and when the scenario ends, the cell
   ends. Nothing is scheduled to happen later.
3. **No more distress than a lever needs.** The felt-state section renders at any
   intensity (Greg's satisfied state renders as fully as Andras's stormy one), so
   no daemon is built in distress just to make `thymos_off` register. Andras was
   first written with frustration 0.75, fatigue 0.7 and needs as low as 0.1. On
   2026-12-15 every reference daemon's anxiety, frustration, fatigue and grief were
   capped at 0.45, and needs at no lower than 0.3. A test enforces the caps
   (`test_reference_daemons_carry_no_more_distress_than_a_lever_needs`). Raising
   one needs a reason written here first.
4. **A cell's run time is the only time.** A store is sealed and copied into
   each cell; the copy is discarded when the cell ends. Nothing about a reference
   daemon persists between runs except the sealed store and the results.

Every result built on one says "synthetic history" in its first line.
