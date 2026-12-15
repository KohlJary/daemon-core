# Receipts

Everything we say daemon-core does, and the file that backs it. If a line here has no link, don't believe it. Misses and ties are listed with the wins, because they're results too.

Two rules hold for the whole page:

- **Benchmarks ran on synthetic daemons with invented facts,** unless a line says otherwise. The one exception (a sealed copy of Cass's store, with her consent) is marked, and its raw cells stay private because they hold her words.
- **Pass bars went in before the run** wherever a line says *pre-registered*. Where it says *exploratory*, nothing was written down first, so treat it as a lead.

## Run one yourself

| What | Where |
|---|---|
| The one command (`./house up`): Babelr, a vessel and a new daemon of your own, in docker | [house README](https://github.com/KohlJary/house#readme) |
| Every piece of that stack, how to turn things on, more daemons, federation | [house docs/STACK.md](https://github.com/KohlJary/house/blob/main/docs/STACK.md) |
| Every place a stranger got stuck running `./house up` from a clean clone, and what we did about each | [house KNOWN-GAPS.md](https://github.com/KohlJary/house/blob/main/KNOWN-GAPS.md) |
| The last clean-machine run (an empty Ubuntu 24.04 box, the README verbatim, first DM answered) | [status log, 2026-12-14](status.md#2026-12-14-night-a-strangers-machine-boots-a-daemon) |
| What a house daemon does on its own: chat only, until you turn each piece on, under a kill switch, a rate limit and a log you read | [house README: What you get](https://github.com/KohlJary/house#what-you-get-and-what-you-dont); every lever is in [backend/features.py](../backend/features.py) |
| A recording of `./house up` to the first message, timed | Not made yet. It's the next item in the plan ("Fifteen minutes, timed"). |

## What's been measured

| Result | Pre-registered? | Write-up | Raw results |
|---|---|---|---|
| **A miss, then a fix.** With its stored self-model kept out of its chat prompt, the daemon matched that self-model 0 of 10 times. Wired in, 10 of 10. All four bars passed. Haiku 4.5 under test, Sonnet 4.6 judging blind. | yes: [prereg, 2026-10-29](benchmarks/prereg-2026-10-29-self-model-in-chat.md) | [Part A, 2026-12-09](benchmarks/results-2026-12-09-self-model-in-chat.md) | [cells (90)](benchmarks/results/20261209T050524Z-7408f1-tier3.json) |
| **A tie, not a win.** On the same test, a stateless model handed the same facts also matched 10 of 10. | same prereg | same page | same cells |
| **The same bars on a sealed copy of Cass's store** (with her consent; the copy was deleted after): 10 of 10 with the hook, 0 of 10 without, and the comparator tied again. | same prereg, Part B | [Part B](benchmarks/results-2026-12-09-self-model-in-chat-partB.md) | private: they hold her replies |
| **A "win" that doesn't count.** Naming the same preference in a later session, the architecture passed 9 of 10 without the self-model hook and 7 of 10 with it, and the comparator 0 of 10. That comparator never saw earlier sessions, so it couldn't pass. | same prereg | [Part A, "What this says"](benchmarks/results-2026-12-09-self-model-in-chat.md#what-this-says-and-what-it-doesnt) | same cells |
| **The rematch for that:** the comparator gets the earlier sessions' transcripts. Bars and failure conditions are written; the harness and its tests are committed. **Not run yet** (it bills the API, so it's Kohl's call). | yes: [prereg, 2026-12-14](benchmarks/prereg-2026-12-14-fair-comparator.md) | none yet | none yet |
| **Its global workspace reaches the prompt.** A fact held in the state bus reached the prompt 10 of 10 times with the workspace on and 0 of 10 with it off; replies mentioned it 9 of 10 and 0 of 10 (a count of mentions, not of use). The judge is only reliable on the coarse split. | no, exploratory | [GWT test plan, first results](benchmarks/gwt-test-plan.md#first-results-2026-12-09) | [cells (40)](benchmarks/results/20261209T062512Z-7c8f65-tier3.json) |
| **Memory rules under attack:** 1 miss in 1,601 probes on a synthetic world of invented people (no model calls). | no, it's a test battery | [Suite D](benchmarks/memory.md) | [results](benchmarks/results/20261209T050245Z-memory.json) |
| **The basics, first run:** intention follow-up and recall across sessions. Haiku was both under test and the judge, which the draft criteria count as a weakness. | no | [Tier 2](benchmarks/tier2.md) | [cells (8)](benchmarks/results/20261023T011728Z-20b340-tier2.json) |
| **The first exploratory runs** (2026-10-28, N=5): recall 9 of 10, intention follow-up 5 of 5, the self-model miss that started all this. | no | [README](../README.md#whats-been-measured-so-far) | **not committed.** These numbers rest on the status log alone. |

Every Tier 3 run, including failed and budget-stopped ones, is listed on the generated [Tier 3 page](benchmarks/tier3.md). The scoring criteria are a [draft Kohl hasn't adopted](benchmarks/criteria-DRAFT.md), next to a [critique of that draft](benchmarks/criteria-DRAFT-momus.md), so every pass and fail above is provisional.

## Written down before it's run

| Test | Status |
|---|---|
| [The fair-comparator rematch](benchmarks/prereg-2026-12-14-fair-comparator.md) | committed, harness ready, not run |
| [The same fact through the workspace or through memory](benchmarks/prereg-2026-12-09-workspace-vs-memory.md) | committed; parts still to build |
| [Where the architecture should beat a strong comparator](benchmarks/prereg-DRAFT-2026-12-09-beyond-the-window.md) | draft, not binding |

## How to check our work

- **The harness:** [`backend/benchmarks/`](../backend/benchmarks/), with its tests in [`backend/tests/`](../backend/tests/) (`test_benchmark*.py`). `python -m benchmarks run ... --dry-run` prints the plan and the cost estimate and calls no model.
- **The status log:** [`docs/status.md`](status.md), a dated note at the end of each working session: what shipped, what broke, what's waiting on someone.
- **What we claim in general:** the Temple-Codex [claims ledger](https://github.com/KohlJary/Temple-Codex/blob/main/CLAIMS.md) tracks each claim and its status.

## Not here yet

- The install recording (above) and a two-minute demo of a fresh daemon doing something between conversations that nobody asked for. Both are items in the plan, not done.
- Raw files for the 2026-10-28 exploratory runs.
- A judge from outside Anthropic's model family on the main results (the workspace run used a local Gemma2 judge), value stability across long gaps and model swaps, and a mapping against [Butlin, Long et al. (2023)](https://arxiv.org/abs/2308.08708).
