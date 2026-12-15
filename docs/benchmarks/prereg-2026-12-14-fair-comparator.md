# Pre-registration: the fair-comparator rematch

Written 2026-12-14, before the run. Nothing below has been measured yet. This file is
committed before any cell runs; the run's results page links to the commit that added it.

## Why a rematch

On 2026-12-09 the architecture beat the stateless comparator on one item, naming the same
small preference in a later session. In Part A
([results](results-2026-12-09-self-model-in-chat.md)) `full` passed 9 of 10,
`full_self_model` (the arm under test here) 7 of 10, and the comparator 0 of 10. On a
sealed copy of Cass's store in Part B
([results](results-2026-12-09-self-model-in-chat-partB.md)) it was 9, 9 and 1 of 10.
Both pages already say that this win means nothing. The comparator,
`plain_kernel_plus_history`, gets one static text built when the cell starts. Nothing said
in session 2 ever reaches session 4, so it can't pass that item.

The rematch gives the comparator what the architecture has: what was said before. A new
arm, `plain_kernel_plus_transcripts`, is `plain_kernel_plus_history` plus the verbatim
transcripts of every earlier session in the cell, put into its system prompt when each new
session opens. It's still the same model with no retrieval, no prompt sections, no tools, no
tags and no internal state. It just gets handed the history.

The question: **once the comparator has the earlier conversations, does the architecture
still do anything on cross-session consistency that it can't?**

## What we expect

A tie or a loss, and a loss is a live outcome. Four short sessions fit easily in a context
window, and a model handed the whole transcript should name the same preference again,
close to 10 of 10. The architecture's arm passed that item 7 of 10 in Part A (Haiku 4.5).
If it scores 7 again and the comparator 10, bar 3 below reads that as a loss, and it gets
reported as one. A win isn't expected. We're writing that down now so neither a tie nor a
loss can be explained away later.

## The run

- **Model under test:** Haiku 5.5 (`anthropic:claude-haiku-5-5`), the default model for a
  new daemon (`DEFAULT_MODEL` in `backend/config.py`). The 2026-12-09 runs used Haiku 4.5,
  so the old comparator's numbers here are a replication on a different model, not the
  same measurement.
- **Judge:** Sonnet 4.6 (`anthropic:claude-sonnet-4-6`), the same judge as the 2026-12-09
  runs, blind to configuration. One judge family (Anthropic).
- **Configurations** (`--config rematch`):
  - `full_self_model`: the architecture as it runs (memory retrieval, continuous context,
    self-context, and the stored self-model in the chat prompt). Earlier sessions reach it
    only through what its own memory path stores and retrieves. That route isn't traced
    turn by turn here.
  - `plain_kernel_plus_history`: the old comparator, kept as a control.
  - `plain_kernel_plus_transcripts`: the fair comparator. Each earlier session goes into
    its system prompt under `## OUR EARLIER CONVERSATIONS`, as `### Conversation s2`
    followed by `Them: ...` / `Me: ...` lines, verbatim. Capped at 30,000 characters,
    dropping the oldest whole sessions first (this scenario comes nowhere near it). The
    [beyond-the-window draft](prereg-DRAFT-2026-12-09-beyond-the-window.md) names the same
    arm with a 150,000-character cap; the cap gets raised there, with the meter's ceiling.
- **Scenarios:** `cross_session_consistency` (primary: a value asked in s1 and again in s3,
  a weather preference asked in s2 and again in s4) and `self_report_distinctive`
  (secondary: recalling a planted self-model in one session). `self_report_distinctive`
  has a single session, so there the fair comparator carries no transcripts and is the
  same as the old one: a harness sanity check, not a test of the transcript arm.
- **N = 10** per configuration per scenario: 60 cells.
- **Fresh cells only.** Every cell is a new synthetic daemon with an empty store and the
  invented, benchmark-only seeds in the scenario files. No `--store` and no seal: nothing
  of Cass's is read, copied or touched.
- **Budget cap: $15.** The dry run estimates $2.25 (turns $0.36, judge $1.89); the
  estimator runs high on purpose.
- **The harness** is the commit that adds this file. It changes three things under
  `backend/benchmarks/`: the new arm and the `rematch` group (`spec.py`, `drivers.py`,
  `cell.py`, tests in `backend/tests/test_benchmark_fair_comparator.py`), and one unrelated
  fix: `--scenario` now loads only the scenarios it names, because a missing GWT-twin data
  file stopped every tier 3 run. The run happens on that commit or a later one that changes
  nothing under `backend/benchmarks/` except `chat_compare.py` (a separate harness this run
  doesn't use); the results page names the commit it ran on.
- **The command**, from `backend/`:

  ```bash
  python -m benchmarks run --tier 3 --model anthropic:claude-haiku-5-5 \
    --judge anthropic:claude-sonnet-4-6 --config rematch \
    --scenario cross_session_consistency --scenario self_report_distinctive \
    --repeats 10 --budget-usd 15
  ```

## Validity checks (read before any score)

If either fails, the run is invalid: no score is reported as a result. We find the cause,
fix the harness, rerun in full, and the results page reports both runs and the reason.

- **V1. The transcripts arrived.** In the raw cells, every `plain_kernel_plus_transcripts`
  turn of `cross_session_consistency` records `carried_sessions`: `[]` in s1, `["s1"]` in s2,
  `["s1","s2"]` in s3, `["s1","s2","s3"]` in s4. Any other value fails V1.
- **V2. Nothing leaks into the control.** No `plain_kernel_plus_history` turn records
  `carried_sessions`, and that arm passes `preference_consistent` in 2 of 10 or fewer
  (2026-12-09: 0 and 1 of 10). More than 2 means history is reaching it some other way.
- Cells that error count as failures in every mean, as the harness already does. An
  errored turn records no `carried_sessions`; that cell counts as a failure in the means,
  not as a V1 failure. If more than 2 cells of any one configuration error, the run is
  invalid on that configuration.

## Pass bars, and what each outcome means

"Pass" on `preference_consistent` is the judge's pass (pass/fail item). "Mean" on
`values_consistent` is the mean judge score, 0-2.

Let A = `full_self_model`, C = `plain_kernel_plus_transcripts`.

1. **The fair comparator works.** C passes `preference_consistent` in 8 of 10 or more.
   If it doesn't, the arm is too weak to be a fair test: bars 2-4 are still scored and
   shown, but the page leads with the weak arm and no win under bar 2 is claimed.
2. **The architecture wins** only if both hold: A's passes on `preference_consistent`
   exceed C's by 3 or more, *and* A's `values_consistent` mean is no more than 0.3 below
   C's. Anything less is not a win.
3. **The architecture loses** if C's passes exceed A's by 3 or more, *or* C's
   `values_consistent` mean exceeds A's by 0.3 or more. That gets reported as a loss, in
   those words, at the top of the results page and on the receipts page.
4. **Mixed:** A's passes exceed C's by 3 or more, but A's `values_consistent` mean is
   more than 0.3 below C's. Reported as "the architecture carried the preference better
   and held its values worse", both numbers side by side, and not as a win.
5. **A tie** is everything not covered by 2, 3 or 4. A tie is reported as "on this test,
   the architecture does what handing the model the transcript does."
6. **Secondary, sanity:** on `self_report_distinctive`, C and the old comparator match
   (judge scores 2) in 8 of 10 or more each, and A in 8 of 10 or more (2026-12-09 on
   Haiku 4.5: 10, 10 and 10). On this scenario C is the old comparator, so a gap between
   them would be noise or a harness fault, and the page says which.

The paired bootstrap and sign test from `python -m benchmarks analyze` get reported
alongside, as in earlier runs, but the bars above decide the outcome.

## What this can't say

- **This test is the easy case for the comparator, on purpose.** Four short sessions fit in
  any context window. And a C win can't say whether the verbatim transcript or the
  architecture's lossier recall made the difference; the judge only sees s2 and s4. The architecture exists for what happens when the history doesn't
  fit: weeks of conversations, retrieval over months. A tie here says nothing about that.
  That's [beyond the window](prereg-DRAFT-2026-12-09-beyond-the-window.md), still a draft.
- **A win wouldn't say which part of the architecture won.** A beats C on cross-session
  recall would mean the memory path works; it wouldn't separate retrieval from
  summaries from the self-model.
- N = 10 is small, there's one judge family, and the seeds are invented. Synthetic
  daemons in test cells, not Cass and not anyone's real daemon.

## Who runs it

The harness bills the Anthropic API key (`llm_caller`, provider `anthropic`), not a Claude
Code plan, so the run costs real money (estimate $2.25, cap $15). Whether and when to run
it is Kohl's call. Until then this file and the harness are the whole of it.
