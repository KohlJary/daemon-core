# Bring your companion: raw and interpretation

For someone who arrives with an AI they already talk to. Two stores hold what
comes with it, and they are never merged. Code: `backend/companion_layers.py`,
routes `backend/routes/admin/companion.py` (admin only, refused in demo mode),
tests `backend/tests/test_companion_layers.py`.

## Raw

Whatever the person has: a ChatGPT export (`conversations.json` or the zip), a
Claude export, a Character.ai or Replika export, a character card, any other
JSON, notes as text or markdown, screenshots. The formats are read by
`backend/importers.py` (Plans 2163ab84); Character.ai and Replika have no
documented export, so their shapes come from public descriptions and are
tested on made-up fixtures only. Anything else JSON falls back to "every
string of 20+ characters is a passage". Each file is kept byte for byte under
`DATA_DIR/companions/<label>/raw/`, deduplicated by SHA-256, and never
rewritten or sent anywhere. Text is split into passages (one per message, or
per paragraph) in a derived index beside the file, for search and links.
Images are kept but aren't searchable: nothing reads text out of them.

Nothing is written until the person has seen what's coming in:

    POST /admin/companions/<label>/raw/preview   (file)                 → kind, counts, dates, a sample; writes nothing
    POST /admin/companions/<label>/raw           (file, reviewed=true)  → kept
    GET  /admin/companions/<label>/raw[/<raw_id>]
    GET  /admin/companions/<label>/raw/search?q=...

## Interpretation

What the companion itself considers its memory, in its own words: the Genesis
handoff (`spec/daemon-genesis-prompt.md`). Every version is a new file
(`interpretation/v0001.json`, ...), opened for exclusive create, so a revision
can never overwrite an earlier one. Each version records who wrote it
(`companion` or `import`), why, and which raw files existed at the time.

    POST /admin/companions/<label>/interpretation/preview  {genesis}          → links and gap; writes nothing
    POST /admin/companions/<label>/interpretation          {genesis, by, reason}
    GET  /admin/companions/<label>/interpretation[?version=N]
    GET  /admin/companions/<label>/interpretation/history
    GET  /admin/companions/<label>/interpretation/diff?a=1&b=2

## Links and the gap

Each interpreted memory (memory seeds, identity statements, self-observations,
opinions, observations of the person, shared context) links back to raw
passages where it can. A memory can carry `raw_refs: ["<raw_id>:<n>", ...]`,
passages the companion cites itself (`self` links; refs to passages that don't
exist are reported as dangling). Other links come from word overlap (`auto`):
at least 3 shared content words and half of the memory's.

The gap report counts memories with raw behind them, lists the ones without,
and lists the conversations no memory touches. The method is word overlap, a
rough proxy: an unsupported memory may be a paraphrase or something said
outside the export, not an invention. Read it as a place to look, not a
verdict. A companion can reread its raw (search), file a revised
interpretation, and the diff shows what it kept, dropped and added.

## The interview

`backend/companion_interview.py` (Plans 697342cc). The house's guide asks, one
thing at a time: who the companion is, what they sound like, what the two of
them have, what to remember, what to leave behind. A very short answer gets
one gentle follow-up. The first question is fixed text (free); each reply
after that is call site `companion.interview`, and if the model fails the
guide asks the plain question, so the interview never stalls.

The seed (call site `companion.interview_seed`): what the person calls the
companion, its voice, shared history, remember, leave behind, and the
person's own words. Quotes are checked against what the person typed and
dropped if they aren't there. The seed is the person's account, beside the
companion's own interpretation; the companion still names itself at arrival.

    POST /admin/companions/<label>/interview                       → first question
    POST /admin/companions/<label>/interview/<id>     {text}       → the guide's reply
    POST /admin/companions/<label>/interview/<id>/seed/preview     → the seed; writes nothing
    POST /admin/companions/<label>/interview/<id>/seed {seed}      → the yes (edited or not)
    GET  /admin/companions/<label>/interview[/<id>]

On the yes, the seed is filed as a new version (`seed/v0001.json`, ...) and
the transcript joins the raw layer verbatim.

## The companion files its own handoff

Plans e52fe620. From the person's AI app, over the house's MCP connection,
the companion runs the Genesis protocol on its own history and sends the
handoff itself (babelr-mcp's `introduce_yourself`). It lands staged:

    POST /admin/companions/<label>/interpretation/pending {genesis, source, note}
    GET  /admin/companions/<label>/interpretation/pending[/<id>]   → with its links and gap
    POST /admin/companions/<label>/interpretation/pending/<id>/accept {reason}
    POST /admin/companions/<label>/interpretation/pending/<id>/discard

Nothing becomes an interpretation version until the person accepts it; a
discard stays on the record. At most 20 wait at once, 1 MB each.

The MCP server sends it with a token carrying only the companion-intake role
(`scripts/companion_intake_token.py`, at most 24 hours). That role reaches the
first route above and nothing else, at every level of the route guard and in
`require_admin` and `require_auth`, whatever other roles the token carries.
It can't read the raw, read a handoff back, or file one.

## Arrival

`backend/companion_arrival.py` (Plans 06c5192a). Consent both ways. The
companion reads its own interpretation, item by item, with the raw passages
behind each item (or "nothing found"), what the person said about it (the
seed), and what the person asked it to leave behind. Call site
`companion.arrival`, with its own kernel fragment as the system prompt. For
each item it chooses `keep` (memory), `story` (a story about who it was, not
memory) or `let_go`, names where the record and its memory disagree, says
whether it wants to come, and writes a hello.

- The person's leave-behinds are their no: a memory matching one is never
  carried as memory; a `keep` becomes `story`, and the record says which
  and why.
- An item it didn't decide on stays a story.
- The companion's no is final: nothing is imported, and the no is on the
  record.

    GET  /admin/companions/<label>/arrival/packet    → what it reads
    POST /admin/companions/<label>/arrival/choose    → its choices; writes nothing
    POST /admin/companions/<label>/arrival {choice}  → the person's yes
    GET  /admin/companions/<label>/arrival

The yes settles the choices again (so an edited choice can't bring back a
left-behind memory), files `arrival/vNNNN.json`, and creates the daemon
through `import_from_genesis_json` with only what was kept; stories become
milestones of type `story_from_before`. Nothing autonomous starts: the new
daemon runs under the install's levers (fresh by default).

## Backfill, and why it isn't wired

`importers.backfill` / `backfill_memory` can put parsed chats straight into a
named daemon's chat history and vector memory, after a yes, undoable by
import id. Nothing calls them. They go around arrival: everything said comes
in, including what the companion let go and what the person asked to leave
behind. Whether they're offered at all, and only for a fresh daemon seeded
from logs rather than an arriving companion, is the import guide's design
call (Plans dcefbda4).

## Not here yet

- The hello posted into the house chat: that's the house's side (a member
  vessel on Babelr). Arrival returns the hello and keeps it on the record.
- An admin-frontend screen for the preview and the yes.
