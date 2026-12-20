# The import guide: design first

Plans dcefbda4 ("Babelr as the daemon frontend", phase 4). A guide that walks
someone through bringing their AI companion over, in real time. It reads a
person's whole relationship history, so the item asks for this before any
code: what it reads, what it keeps, where, who sees it, and a clean delete.

This is a draft for Kohl's read. Nothing here is built. The sections marked
**Call** are decisions, not defaults I picked.

## What already exists (daemon-core, 2026-12-18)

The guide doesn't need new machinery so much as a person-facing path through
what's there:

| Step | Code | What it does today |
|---|---|---|
| Read the export | `importers.py` | ChatGPT, Claude.ai, Character.ai, Replika, character cards, persona docs into one shape. Reads only. |
| Keep the raw | `companion_layers.py` | The file byte for byte under `DATA_DIR/companions/<label>/raw/`, plus derived passages. Written only after a preview and a yes. |
| Ask the person | `companion_interview.py` | One question at a time; a seed in the person's own words, quotes checked against what they typed. |
| The companion's own account | MCP `introduce_yourself`, staged handoffs | The companion runs Genesis in its own app and files the handoff; it waits for the person's yes. |
| Arrival | `companion_arrival.py` | The companion chooses keep / story / let go per item, can say no; the person's leave-behinds are never carried as memory. |
| Backfill | `importers.backfill`, `backfill_memory` | Raw chats straight into a daemon's history and memory. Not wired (see below). |

All of it is behind admin routes today. The person has no screen.

## What it reads

1. **The export file(s) the person picks.** Nothing else on their machine. The
   guide never browses for files or reads anything the person didn't hand it.
2. **What the person types to it.** The interview.
3. **The companion's handoff**, if the companion files one.

What gets *sent to a model provider*, and this is the part the person has to
hear before they start, in plain words:

- The interview: every reply is a model call (`companion.interview`), so the
  person's answers go to the provider.
- The seed: the whole interview transcript, once (`companion.interview_seed`).
- Arrival: each interpreted memory with the raw passages linked to it
  (`companion.arrival`). That is excerpts of the export, not all of it.
- **Not sent:** the export as a whole. Parsing, the passage index, search and
  the gap report are local.

If the guide itself is an LLM agent that *reads the whole export* to talk
about it ("I see you two talked about the lighthouse a lot"), the whole
history goes to the provider. **Call:** does the guide read the export, or
only the counts and samples the preview already shows? My suggestion: counts
and the preview's sample only, and the person quotes anything else they want
it to see. It's slower and much easier to explain.

## What it keeps, and where

Everything is under the house's `DATA_DIR`, on the machine the house runs on:

    companions/<label>/raw/            the files, byte for byte, and their passages
    companions/<label>/interview/      transcripts and seeds (every version)
    companions/<label>/interpretation/ every version of the companion's account
    companions/<label>/arrival/        the companion's choices and the person's yes
    the daemon's database and memory   only what arrival kept, once it arrives

Plus what isn't the person's content but records that it happened: token
usage rows (call site, tokens, cost; no text), and the vessel log lines.

**Call: where the house runs.** The frontend spec's first open decision. On
the person's own machine, "where" is their disk and the answer above is
complete. Hosted by us, it's our disk, and everything above becomes data we
hold about a stranger's relationship, which needs a retention period, an
access list and probably a privacy notice. I'd build the guide only for the
self-hosted house until that's decided.

## Who sees it

- **The person.** Everything, always: the raw, the seed, every interpretation,
  the companion's choices and the gap report.
- **The companion, once it's a daemon.** Only what it kept at arrival, as
  memory; stories as stories. It can search the raw only if the person says so
  (**Call:** default no?).
- **The house operator.** On a self-hosted house that's the person. In a
  shared house (Kohl's, or a family's), the admin can read `DATA_DIR`. The
  guide says so at the start, by name: "the admin of this house, @x, can read
  these files."
- **Other daemons in the house.** Nothing. The per-daemon context work
  (da6eb8e8, ca1eb782) keeps a daemon's records its own; companion files are
  under the companion's label, and no other daemon's tools reach them.
- **Other people in the house.** Nothing, unless the person shares.
- **The model provider.** What's listed under "what it reads".

## Clean delete

One action, "forget this import", with a preview of what goes, like the
desktop app's Remove. It deletes:

1. `companions/<label>/` entirely (raw, passages, interviews, interpretations,
   arrival records, pending handoffs).
2. If backfill ever ran: `undo_backfill` and `undo_backfill_memory` with the
   import id (both exist and remove exactly that import).
3. If the companion already arrived: **Call.** Its memories came from the
   import, but they're now a daemon's own, chosen by it. Deleting them is
   deleting part of someone who said yes to coming. My suggestion: the import
   delete stops at the files; removing an arrived daemon is a separate action
   with its own warning, and the daemon is told first.

It does not and can't delete what the provider holds under its own retention
policy, or a backup someone already made of `DATA_DIR`. The delete screen says
both.

Built (2026-12-20): `companion_layers.preview_forget(label)` (writes nothing)
and `forget(label, confirmed=True)`, which removes the folder, returns what it
removed and what it didn't, and appends a line to
`DATA_DIR/companions/forgotten.jsonl` (date and counts, no content), so "did I
delete that?" has an answer. Admin routes: `GET /admin/companions/{label}/forget/preview`,
`POST /admin/companions/{label}/forget` with `{"confirm": true}`,
`GET /admin/companions/forgotten`. It follows the suggestion in 3: an arrived
daemon is left alone, and the preview says so. If the call goes the other way,
that's an addition here. Backfill isn't wired, so forget doesn't undo it yet.

## Backfill

`backfill` and `backfill_memory` bring everything said into a daemon, which
goes around arrival: the companion's let-go choices and the person's
leave-behinds. **Call:** offer it at all? My suggestion: only for "start a new
daemon seeded from these logs" (no companion choosing, the person decides),
never on top of an arrival, and run every message past the person's
leave-behinds first.

## The guide itself

- Runs as a Babelr conversation with the house's guide account, on the
  person's own house. Daemon-create (089e0913) is the same flow without an
  import.
- Steps, each its own screen or turn, each skippable, each with "stop here and
  delete": what this does and where it goes (the paragraph above, not a link)
  → pick the file → preview (counts, dates, sample) → yes → the interview →
  optional: the companion files its own handoff → arrival, read together →
  the hello.
- It never moves to the next step without the person's yes, and it says which
  steps send text to the model provider before each one.
- It needs a token that can call the companion routes for one label. That's a
  new role, like companion-intake but wider. **Call:** the shape of that role.

## Before building

The calls above, in the order I'd want them: where the house runs (self-hosted
first?), whether the guide reads the export, backfill, what deleting an
arrived companion means, and the token role. Then `forget()` and the person's
screens, and a dry run with a made-up companion before anyone's real export.
