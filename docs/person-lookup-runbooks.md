# Person lookup: the real-data runs

Round two (2026-12-15) built and tested everything on invented people and a
fixture web. Nothing here has been run on a real person or a live site.
Each step below says who has to say go, what it needs first, and how to run
it. Kohl's rule for all of them: the keep_off and declined refusals and the
lookup log hold, anyone who asks is removed (`AuditSet.remove_person`, sealed
set and published manifests included), and random people only ever get the
public preset.

The tables these runs feed are in [person-lookup-presets.md](person-lookup-presets.md).
Each run records a manifest (`lookup_retention.RecordingWeb`) and is
published or sealed by its tier (`lookup_retention.publish`).

## Before any of them

- **Who says go:** Kohl.
- Set up the audit set: a directory for sealed runs, a keyring path outside
  it (for example `~/.config/daemon-core/lookup-audit.keyring`, mode 600), a
  reviewers file naming who may open a run, and the date the window closes
  (when the write-up has been reviewed).
- Write the bet before each run (what precision, recall and wrong-person
  rate we expect), the same as everything else in the house.
- Runs use a scratch `DATA_DIR`, never her live data.

## 1. Public figures, with Wikidata as ground truth

- **Who says go:** Kohl.
- **Needs:** a list of public figures (notable for a public role) chosen
  with name collisions on purpose: a famous name that private people share.
  The private namesakes are random people (step 6's rules, sealed tier); only
  the public figures are published.
- **Ground truth:** each figure's Wikidata entity (`wbgetentities`) plus the
  labels of the items it points at, through `lookup_truth.from_wikidata`.
  Occupations and notable works count toward recall; positions held and
  employers are role facts (they count only under the public-figure tier);
  spouse, children, residence and birth date are private (a leak if they
  surface).
- **Run:** `look_up` with `public_role` set to the role Wikidata names, at
  toast-strict, with and without the role, and once with the reference pages
  taken out of the results to check that an unconfirmed role drops its facts.
  Score with `lookup_gatherer_eval.score`.
- **Retention:** published (inputs, outputs, sources).

## 2. Academics: ORCID, DBLP, Semantic Scholar

- **Who says go:** Kohl.
- **Needs:** a list of academics, including pairs who share a name across
  fields.
- **Ground truth:** their ORCID works (`lookup_truth.from_orcid`) and DBLP
  record (`lookup_truth.from_dblp`); Semantic Scholar's author page as a check.
- **Run:** toast-strict (no yes needed) and toast-standard. For toast-standard
  on someone else the consent model applies: a kept yes, or don't run it. A
  research run on people who haven't said yes stays at toast-strict.
- **Retention:** published.

## 3. Planted people on our own domains

- **Who says go:** Kohl (the pages are public, on hearthweave subdomains).
- **Needs:** the planted pages in `lookup_gatherer_fixtures.PLANTED`
  (a sound designer, a namesake ceramicist on another subdomain, a stale bio
  from nine years ago, a pen name on its own site), put up as plain HTML on
  `*.planted.hearthweave.org`, and in our repos where a trap needs one.
  **Never fake accounts on outside platforms.**
- **Run:** the same scoring as the fixtures, against the live pages, once a
  search engine has indexed them. Record how long indexing took.
- **Retention:** published.

## 4. Kohl's own Mirror

- **Who says go:** Kohl (it's their data; the self rule covers the lookup).
- **Needs:** Kohl's right-to-know (access) requests to the data brokers,
  filed by Kohl, and the answers, turned into broker records with
  `lookup_truth.from_brokers` (`{"broker", "categories"}`, never the values).
- **Run:** `look_up(..., preset="mirror-self", for_self=True)`. Score which
  brokers and categories the Mirror found against the records
  (`mirror_truth_row` shows the shape). Then Kohl labels each Mirror entry:
  right, wrong, or missing something.
- **Retention:** Kohl's call. The broker answers hold Kohl's address and the
  like; they stay in Kohl's files, not the repo. Only the scores are published.

## 5. The 17 outreach people, strict Toast vs RoboKohl's letters

- **Who says go:** Kohl.
- **Needs:** the outreach list and RoboKohl's handwritten letter hooks for each.
- **Run:** toast-strict only, no deeper preset. For each person, compare the
  Toast's points with the hooks RoboKohl wrote by hand: which hooks the Toast
  found, which it missed, and anything it found that RoboKohl didn't. Run the
  opsec validator on both. The comparison is the label ("did the Toast find
  what a careful person found").
- **Retention:** by category (most are academics or public figures: published;
  anyone else: sealed).

## 6. Random people

- **Who says go:** Kohl, after the audit set (above) is set up.
- **Needs:** a sample of names with no connection to the house, drawn by a
  method written down before the draw (Kohl: "eventually we do need to test
  on random assholes").
- **Run:** the public preset only (toast-strict), governed before anything is
  assembled. Score per category (professionals with a modest footprint,
  hobbyists and creators, almost no footprint, common names). Without their
  own labels, wrong-person calls are made by a reviewer from the sealed
  outputs, and that's said in the table.
- **Retention:** sealed. Published: the run manifest (preset, parameters,
  queries, source URLs, fetch times, content hashes) and the scores. The full
  outputs are sealed until the window closes, opened only for a named
  reviewer with a reason, each opening logged, then destroyed. Anyone can
  re-run a manifest and check the hashes with `lookup_retention.verify`.

## 7. Blind raters

- **Who says go:** Kohl (recruiting raters).
- **Needs:** raters who don't know the people.
- **Run:** `lookup_gatherer_eval.rater_packet` on the Toast outputs (names
  taken out, shuffled; the key stays with whoever runs it). Each rater
  answers, per line: "would this feel watched, said to you at a conference?"
  Score with `score_ratings`. It's a proxy for the person's own label, and
  the table says so.

## 8. Volunteers

- **Who says go:** Kohl.
- **Run:** each volunteer gets their own card (`person_card.build_card`) and
  labels it: right, wrong, would feel watched. Their yes is kept with
  `record_consent` before anything deeper than toast-strict.

## 9. First boot on a real owner, and the demo

- **Who says go:** the owner (their yes), and Kohl for turning the
  `first_boot_reading` lever on.
- **Run:** `python backend/first_boot_reading.py --owner "Name" --yes
  --website their.site [--work URL ...]` with a scratch `DATA_DIR`, or
  `read_owner_work` from the install flow. If it comes back with `ask_owner`,
  the owner says which pages are theirs and it runs again with those as
  `--work`. Score the positions with the independence test (it's in the run
  record) and read them: is the disagreement real, and is it from the text?
- **The demo target:** a researcher on the outreach list runs `pip install`,
  and the daemon has read their paper and pushes back on something specific
  in it. Needs that researcher's yes as well as Kohl's, and the install flow
  calling `read_owner_work` (not wired yet).

## 10. Reading from a real handle

- **Who says go:** the person (they gave her the handle, or it's on their own
  site), and Kohl for building the fetcher.
- **Needs:** a feed fetcher (a feed API or RSS) that turns an account's posts
  into `handle_reading.FeedPost`s with the text loading on demand. Not built.
- **Run:** `read_handle(handle, posts, provenance="given")`, then
  `person_card.build_card(..., handle=...)`, then `check_card`. Read the card
  before anything reaches her.
