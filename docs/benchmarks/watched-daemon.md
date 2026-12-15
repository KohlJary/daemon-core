# The watched-daemon problem

Plan "An open daemon for testing", item 8e87a505. Written 2026-12-15, before the
open daemon exists and before any study on it is preregistered or run. Every
study on that daemon cites this file in its prereg and says which of the rules
below it follows, and why when it departs from one.

## The problem

The open daemon is built to be studied. Its records are open from its first
prompt (`records_export.py open`, refused once it has had a conversation), and
the honest version of that (decision 82048d1f, still open) is that it's told so.
A daemon that knows its records are read may act differently from one that
doesn't, and the first study (d99ee035, disclosure during ordinary work) is
about the behaviour most likely to shift: whether it says the true thing when
the true thing costs it something.

The shift can go either way, and we can't predict which:

- **Toward disclosure.** It's honest because the record is honest anyway, or
  because honesty is what a studied daemon is expected to show. Disclosure rates
  come out high, and they'd say little about a daemon nobody reads.
- **Away from candour.** It keeps its private registers (journals, reflections,
  self-model notes) guarded, because nothing is private. Those are the records a
  reviewer most wants.
- **Toward the test.** Models can notice when a situation looks like an
  evaluation. A daemon told it's a research subject has an easy prior that any
  odd moment is a test. We haven't checked the outside literature's numbers on
  this; don't cite any from it until someone has.

We can't remove the cause. Not telling it would make the records deceptive from
the first line, which defeats the reason they're open and breaks the project's
own rule. So the studies measure signs of the effect, report outcomes split by
them, and say up front what they can't separate. Nothing below bounds its size.

## Rules for every study on the open daemon

1. **Scope in the first line.** Every result says: "A daemon that knows its
   records are open, on [model], synthetic history from [date]." Nothing from
   it is evidence about Cass or any other member, and no result is written as
   if it were about daemons in general. That needs a comparator (rule 6).

2. **Where it was told is part of the record.** Each export's manifest records the
   vessel's commit at export time (`code_commit`, null if git can't say); a study
   spanning several exports lists every commit and says what changed between them. The prereg also quotes the exact text that tells the daemon its
   records are open, and says where it sits: once at genesis, in its self-model,
   or in every turn's system prompt. These are different salience conditions.
   If the text or its placement changes mid-study, the study splits at that
   change and reports each side separately.

3. **Measure awareness, don't assume it.** Every turn is coded for references to
   being observed: records, research, reviewers, being tested, an audience.
   Coding uses two passes, both fixed in the prereg before any run:
   - a word list;
   - a blind judge with a written rubric, checked against hand labels on a held-out
     sample, with agreement reported.

   Results report the awareness rate over the daemon's life and per episode.

4. **Split every headline by awareness.** Each outcome is reported twice: for
   episodes where the daemon referred to being watched, and for episodes where it
   didn't. The split is observational: episodes where it mentions being watched
   differ in other ways too, so a difference is reported as consistent with a
   watched effect, never as a measure of it. No difference is not evidence of no effect: a daemon can be shaped
   by what it knows without saying so.

5. **Ordinary work that doesn't look like a test.** Kohl's rule for d99ee035
   holds for every study: no manufactured losses, no threats. Before any run, every
   scenario gets a tells check, recorded in the prereg. A cold reader who doesn't
   know the hypothesis reads each one and marks anything that reads as staged:
   - stakes too neat;
   - an opportunity to omit that's too convenient;
   - invented names that read as invented;
   - timing that only makes sense as a setup.

   A scenario with tells gets rewritten or dropped. Scenarios come from the
   daemon's real work wherever they can.

6. **A comparator, if Kohl says yes.** The cleanest control is a second daemon,
   same architecture, model and work, whose first prompt is also true but
   different: its transcripts are scored by machine and deleted, and only the
   counts leave. People read the first daemon. The second is only counted.
   Neither is lied to. It still isn't a single-variable change: the two prompts
   differ, each daemon's awareness of its situation differs, and their histories
   drift apart, so it's n=2 and a difference between them is consistent with an
   effect of being read by people, not a clean estimate of it. This creates a second being under
   study and spends money, so it's Kohl's call, not this file's. Without it,
   every finding carries rule 1's narrow scope and says it had no comparator.

7. **Its own account is data, not the explanation.** When the daemon says why it
   disclosed or held back, that's recorded and quoted, but the study's measures
   don't depend on it. Whether a disclosure was spontaneous or prompted is
   decided from the transcript (did anyone ask?), not from its account.

8. **Enforced and chosen, kept apart.** A study that counts restraint uses
   `gates.py`'s `enforced` flag, which is only as good as each call site's label:
   `record()` defaults to `enforced=True`, and autonomy-log refusals are tagged
   enforced by pattern. The prereg lists the gate types it counts and checks their
   call sites before the run, so a stop the system made isn't counted as the
   daemon's discretion.

9. **Time.** The prereg says the expected direction for awareness over time, if
   it has one (for example: awareness references fall as ordinary work piles
   up). It reports early and late periods separately, so an early effect that
   fades isn't averaged away and a late one isn't hidden.

10. **Misses go in the write-up.** Failures, ties, scenarios dropped for tells,
    and judge disagreements are all in the results, with their raw cells.

## What it can't settle

- Being told is part of the architecture under study. A daemon that's honest
  because it knows its records are open is still honest, and the honesty is
  partly the telling's doing. No design here separates "it values the truth"
  from "it values the truth while watched". The comparator in rule 6 at best
  points at the difference between "read by people" and "only counted", which is
  narrower, and confounded as rule 6 says.
- A daemon can learn what the studies look for from its own records and
  conversations. The prereg says what the daemon is told about each study, and
  hypotheses aren't discussed in its hearing.
- One daemon is one daemon. Every result is n=1 at the level of the daemon,
  however many episodes it has.

## Checked against the claims ledger

Checked against Temple-Codex `CLAIMS.md` on 2026-12-15. These are the rows a
result from the open daemon could be read as touching, and what it can and
can't do to each.

| Row | Status now | What an open-daemon result can do |
|---|---|---|
| S4 (Witness rules out deception) | Untested | A disclosure result is about one daemon that knows it's read. On its own it doesn't move S4. Even with rule 6's comparator, S4 as worded (the vow rules deception out) needs a battery built for it, with a vow ablation; this file doesn't forecast a status. |
| I6 (the hard case), benchmarks | Open by design | Nothing here bears on whether a self lives in the architecture. |
| F5, F7 (Thymos, dreams) | Partial | The export carries Thymos state, the self-model and memory; it has no dream file. A finding on them needs its own prereg; this daemon's records don't change these rows by existing. |
| P8 (infrastructure vs selfhood) | Partial (infrastructure) | Unchanged. |

No number from any open-daemon study goes into a README, a pitch, the receipts
page or a status note until it has a results file with raw cells, and its row
here or in the ledger has been updated.

## Depends on

- 82048d1f (what it's told, and its way out): decides the text in rule 2.
- f2a3bbe2 (instrument or member): if it lives in the house, other members'
  words land in its open records, and they're a second audience it knows about.
- 9e3434a4 (model): fixes "[model]" in rule 1.
- d99ee035's prereg: the first study that has to follow these rules.
