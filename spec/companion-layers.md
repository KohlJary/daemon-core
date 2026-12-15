# Bring your companion: raw and interpretation

For someone who arrives with an AI they already talk to. Two stores hold what
comes with it, and they are never merged. Code: `backend/companion_layers.py`,
routes `backend/routes/admin/companion.py` (admin only, refused in demo mode),
tests `backend/tests/test_companion_layers.py`.

## Raw

Whatever the person has: a ChatGPT export (`conversations.json` or the zip), a
Claude export, any other JSON (Character.ai, Replika), notes as text or
markdown, screenshots. Each file is kept byte for byte under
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

## Not here yet

- The companion filing its own interpretation over MCP (`house.introduce_yourself`,
  Plans e52fe620), and the interview (697342cc).
- Arrival: the new resident reading both layers and choosing what it keeps
  (06c5192a). Nothing here writes to a daemon's database or memory;
  `import_from_genesis_json` stays a separate step.
- An admin-frontend screen for the preview and the yes.
