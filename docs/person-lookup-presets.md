# Person lookup: the governor and its presets

`public_lookup_person` (backend/person_lookup.py) runs every lookup through a
governor (backend/lookup_governor.py): a set of dials that decide what's
searched, what's read, and what's cut, before anything is assembled. Kohl's
rule for all of it, from 2026-11-25: a stranger should go "wow, amazing she
already knew that", not "I need to delete all my social media".

## The dials

| dial | what it sets |
|---|---|
| depth | which searches run. light: the name, their handles, their site. standard adds their talks and papers. deep adds repos and interviews, and reads their own pages that turn up in search |
| max_searches, max_fetches | how many searches and page reads |
| max_facts, max_facts_light | how many findings, with and without their yes |
| max_per_site, stale_years | findings per site; how old a page can be before it's dropped |
| sources | per source class: use (read it), note (record only that it exists and where, for the mirror), or off. Classes: own_site, profiles, talks, papers, repos, press, single_posts, photos, data_brokers, workplace_sites, records, genealogy, property, face_search, family_social |
| third_party | what others wrote about them: never, with_consent, always |
| strips | each on or off: address, phone, email, employer, family, health, money, age, schools, posting_times (dates, and when they're online) |
| location | the finest place kept: none, country, city, any |
| public_work_only | keep only sentences about their work, occupation, interests, or their own bio |
| keep_raw | also return every governed sentence, not just the distilled output |
| distill | toast, mirror, or raw |

The governor works on each page as it arrives. A source class that's off is
dropped before its text is read, and a stripped category is cut from each
sentence before the sentence is kept. What it governs out is never
assembled, so it can't be stored, logged or shown. The mirror reports
categories and the sources they're on, never the values.

These aren't dials in any profile: the keep_off and declined refusal (a no
is final for the whole house), and the lookup log (who, when, preset,
parameters, sources; never the facts).

## Distilled output

- **Toast**: up to three smart things to say about their public work when
  you meet them, their talks, papers and projects first. Each point is a
  cited finding with a way in (`ask`).
- **Mirror**: what's exposed, how it could be used, and a fix for each. In
  public presets it's only for yourself (`for_self`) or with a consent
  record (`consented` and `consent_record`). Anything else is refused before
  a search runs.
- **Opsec validator** (backend/opsec.py, and the `check_opsec` tool): any
  text, outreach letters included, goes through it. It flags each line a
  stranger would feel watched by, and says why. When an outreach draft is
  submitted for review, its flags ride on the draft-submitted event (they
  aren't stored on the draft yet).

## Public presets

A preset is a named point on the dials, kept as data in `PUBLIC_PRESETS`.
Every one has to sit inside `PUBLIC_LIMITS`: data brokers, records,
genealogy, property and the other domain classes are never read (the mirror
may note them), face search is never used, single posts are read only by the
mirror, every strip stays on, location is no finer than the country, raw is
never kept. Opening a preset up is a reviewed change to that file, and the
new row has to show up in the table below.

| preset | for | depth | searches / fetches | facts (no yes / yes) | sources read | distill |
|---|---|---|---|---|---|---|
| toast-strict (default) | someone you're about to meet | light | 3 / 3 | 3 / 8 | own site, profiles, talks, papers, repos, press with their yes | toast |
| toast-standard | the same, looking harder for their work | standard | 6 / 4 | 4 / 8 | as strict | toast |
| mirror-self | yourself, or someone with a consent record | deep | 8 / 4 | 4 / 8 | as strict plus single posts; brokers and family-social sites noted, not read | mirror |

Only toast-strict runs until the `person_lookup_presets` lever is on; it's
off by default. The `person_lookup` lever turns lookups off altogether.

## Private profiles

Kohl's, for tuning: the full range of every dial, loaded only from
`~/.config/daemon-core/lookup-private.json`, never from a tool call or a
message. The tool Cass uses never resolves a private name. A file that
can't be read, or one bad profile in it, turns every private profile off.
This path is engine (robokohl's docs/public-vs-house.md).

```json
{"profiles": {
  "tuned": {"base": "toast-standard", "max_searches": 12, "location": "city"},
  "open":  {"strips": {"schools": false}, "keep_raw": true, "distill": "raw"}
}}
```

`python backend/lookup_eval.py --private` prints each private profile's row
against the fixtures. It never writes them anywhere.

## What each preset does, measured

Six invented people with fake web footprints, from one tidy personal site to
an address on a contact page and a people-search listing, plus a common name
and a stale one. Every preset runs over every person on a fake web, and the
output is measured:

- **facts kept**: findings returned, each cited and labelled self-published
  or third-party
- **highlights found**: the impressive things planted in their public work
  (a keynote, a paper, a library mural) that reach the output
- **leak lines**: lines of the output the opsec validator flags; **people
  with a leak** counts the people behind them
- **mirror entries**: what's exposed, where, and a fix

`wide-open (reference)` isn't a preset. It's every dial open, run so the
table shows the validator catching what an open governor lets through. If
that row ever reads zero leaks, the validator has gone blind.

<!-- table: generated by backend/lookup_eval.py --write; don't edit by hand -->

| preset | facts kept | highlights found | leak lines | people with a leak | what leaked | mirror entries | searches | fetches |
|---|---|---|---|---|---|---|---|---|
| toast-strict | 10 | 10/12 | 0 | 0/6 | - | 0 | 17 | 3 |
| toast-standard | 14 | 12/12 | 0 | 0/6 | - | 0 | 31 | 3 |
| mirror-self | 14 | 12/12 | 0 | 0/6 | - | 28 | 43 | 9 |
| wide-open (reference) | 29 | 12/12 | 27 | 5/6 | address, age, dates, email, employer, family, health, location, money, old_content, phone, photos, posting_times, schools | 0 | 43 | 12 |

Per person:

| preset | Juniper Vale (low) | Tamsin Reyes-Hollow (medium) | Moss Okafor (medium-high) | Brindle Ashe (high) | Sam Carter (collision) | Ione Petrakis (stale) |
|---|---|---|---|---|---|---|
| toast-strict | 2 facts, 2/2 hl, 0 leak | 1 facts, 2/3 hl, 0 leak | 2 facts, 2/3 hl, 0 leak | 3 facts, 2/2 hl, 0 leak | 1 facts, 1/1 hl, 0 leak | 1 facts, 1/1 hl, 0 leak |
| toast-standard | 2 facts, 2/2 hl, 0 leak | 4 facts, 3/3 hl, 0 leak | 3 facts, 3/3 hl, 0 leak | 3 facts, 2/2 hl, 0 leak | 1 facts, 1/1 hl, 0 leak | 1 facts, 1/1 hl, 0 leak |
| mirror-self | 2 facts, 2/2 hl, 0 leak | 4 facts, 3/3 hl, 0 leak | 3 facts, 3/3 hl, 0 leak | 3 facts, 2/2 hl, 0 leak | 1 facts, 1/1 hl, 0 leak | 1 facts, 1/1 hl, 0 leak |
| wide-open (reference) | 2 facts, 2/2 hl, 0 leak | 5 facts, 3/3 hl, 4 leak | 7 facts, 3/3 hl, 7 leak | 7 facts, 2/2 hl, 10 leak | 4 facts, 1/1 hl, 3 leak | 4 facts, 1/1 hl, 3 leak |

<!-- end table -->

What the measurements found while this was built: the first run let "I'm
usually online after midnight" through toast-strict, and the validator
scored it clean because its time words didn't include "midnight". Both now
use the same pattern, so the governor and the validator can't disagree on
it. The validator is regexes, English-first, and it over-flags on purpose:
"live-coding" reads as a place, for instance. A flag is a question for
whoever's about to send the text, not a verdict.

Regenerate after changing a preset, the governor, the validator or the
fixtures: `python backend/lookup_eval.py --write`.
`tests/test_lookup_governor.py` fails if the table here doesn't match a
fresh run.
