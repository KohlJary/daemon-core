# How to compute "used"

Plan "Show the work", phase 2, item a33e2afb. The cockpit's "select a turn" view (e17b7f32) has three columns: what was retrieved into context, what of it the turn used, and what the turn did. The first and third are records. The middle one is an inference, and this note is about how to make it without overclaiming.

## What we have to work with

`prompt_provenance` records each item a provider put into a section: source, id, and a hash of the text. The log never stores the text. So anything that compares an item's words with the reply has to run in the vessel at turn time, while the text is still in hand, and store only the result.

## The options

| Method | What a mark means | Misses | Cost | Changes her prompt? |
|---|---|---|---|---|
| Overlap (shared word runs) | the output repeats wording from the item | paraphrase; ideas used without the words | none, deterministic | no |
| Embedding similarity | the output is about the same thing | it's fuzzy, and the threshold is a guess | an embedding call per item | no |
| Model-declared citations | the model says it drew on the item | models cite what they didn't use and skip what they did | a few tokens | yes: she's asked to cite |
| Leave-one-out re-run | removing the item changes the turn | needs a re-run per item; outputs vary run to run anyway | one model call per item | no, but it re-runs her turn |

Only the re-run is causal. It's too expensive for live turns and re-runs a daemon's turn with her context, so it belongs offline on the demo daemon (Wren, eaff0505), as a way to check the cheap methods. It doesn't belong on a resident.

## Recommendation

1. **Overlap by default.** At least 5 words in a row from the item appear in the reply or in a tool call's input, after normalizing, and the run isn't made only of common words. Computed in the vessel at turn end, under the same `prompt_provenance` lever (already off until a daemon says yes). Stored as marks: item id, hash, method, where, longest run. No text.
2. **Declared citations only with the daemon's yes, as their own lever.** Asking her to tag `[[ctx:ID]]` changes what she's asked to do on every turn. The mark is shown as her claim. A tag naming something that wasn't in her context is shown on its own ("cited, but not in context"). That's the auditor's most useful signal from this method.
3. **"Both" when they agree.** Agreement is the strongest mark the cockpit shows, and it still isn't proof of reliance.
4. **The words in the cockpit.** The column says "Drew on (by wording / by her citation)", never "used". Each mark shows its method. An unmarked item reads "no sign in the output", not "unused". The column header links to this note.
5. **Embedding similarity: not now.** It would mark more items, but its threshold can't be justified yet. If it's added, it gets its own label ("similar topic") and never feeds "both".

## Prototype

`backend/used_marks.py` (not wired into any turn) and `backend/tests/test_used_marks.py`. The tests are hand-made cases, and they only show the behavior described above: a quote is marked, a paraphrase is missed, a run of common words marks nothing, tool inputs count, declared/both/unknown are kept apart, an item without an id can only be marked by overlap, and marks carry no text. They measure nothing about precision or recall on real turns.

## What's next, if wanted

- ~~Wire overlap into the loop's turn end.~~ Built (e17b7f32) behind its own lever, `used_marks`, which also needs `prompt_provenance`; off in every profile, so it runs for a daemon only with that daemon's yes. With it on, the collector holds each item's text in memory beside the item (never in it), `used_marks.for_turn()` marks the steps' text and tool inputs at session end, by overlap only (citation tags aren't read: nobody asked her to cite), and the log keeps the marks. A reader sees them only with her reasoning part, and a mark in a tool input only with that tool's part too (`turn_trace.shape_used`).
- On Wren: run leave-one-out for a few dozen synthetic turns and compare it with the overlap marks. That gives a real number for what overlap misses, on data that isn't anyone's.
