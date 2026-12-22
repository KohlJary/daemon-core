"""
Which context items a turn drew on, marked by how we know (plan "Show the
work", phase 2, item a33e2afb; the write-up is docs/research/used-marks.md).

`for_turn()` is the live half: at a loop session's end, when lever
`used_marks` is on (with `prompt_provenance`, which it builds on), it marks
the session's items by overlap only and the log keeps the marks
(agent_loop.session). Off in every profile: it's a new record about a
daemon's turns, so it goes on for a daemon with its yes. `marks()` takes the items that went into
a turn's context (with their text, which only exists in the vessel at turn
time) and what the turn produced (the reply, each tool call's input), and
returns one mark per item it can say something about. A mark never carries
text: the item's source, id and hash, the method, and counts.

Two methods, each labelled on the mark, so the auditor's view never says more
than its evidence:

- "overlap": the output repeats a run of at least PHRASE_WORDS words from the
  item (normalized, and not made only of common words). It means "repeats
  wording from", not "relied on": a paraphrase is missed, and a reply can
  repeat an item it didn't need.
- "declared": the output carries a citation tag, [[ctx:ID]], naming the item.
  Only exists if the daemon was asked to cite, which changes her prompt (her
  yes first). Models cite things they didn't use and skip things they did, so
  it's the model's claim, shown as hers.
- "both": the two agree on the item.

A declared tag naming an id that wasn't in the context is returned separately
("declared_unknown"): a citation to something she wasn't given.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

PHRASE_WORDS = 5
CITE_RE = re.compile(r"\[\[ctx:([A-Za-z0-9_.:-]{1,80})\]\]")
_WORD_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

# Words that, alone, make a shared run meaningless ("i think that it is").
COMMON = frozenset("""
a about after again all also am an and any are as at be because been before being but by can could
did do does doing don't for from had has have having he her here hers him his how i i'm if in into is
it it's its just like me more most my no not now of on one only or other our out over same she so some
such than that that's the their them then there these they this those through to too under up very was
we were what when where which while who why will with would you your yours really thing things think
feel know get got go going want way much many well still even back
""".split())


def words(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower())


def _runs(ws: List[str], n: int) -> Set[Tuple[str, ...]]:
    return {tuple(ws[i:i + n]) for i in range(len(ws) - n + 1)
            if not all(w in COMMON for w in ws[i:i + n])}


def _longest_shared(a: List[str], b: List[str], floor: int) -> int:
    """Longest run of words both share, at least `floor` long (0 if none)."""
    seed = _runs(a, floor) & _runs(b, floor)
    if not seed:
        return 0
    best, n = floor, floor + 1
    while n <= min(len(a), len(b)) and (_runs(a, n) & _runs(b, n)):
        best, n = n, n + 1
    return best


def declared(outputs: Iterable[Tuple[str, str]]) -> Dict[str, List[str]]:
    """{id: [where...]} for every [[ctx:ID]] tag in the outputs."""
    out: Dict[str, List[str]] = {}
    for where, text in outputs:
        for m in CITE_RE.finditer(text or ""):
            out.setdefault(m.group(1), [])
            if where not in out[m.group(1)]:
                out[m.group(1)].append(where)
    return out


def _outputs(reply: Optional[str], tool_inputs: Iterable[Tuple[str, Any]]) -> List[Tuple[str, str]]:
    outs = [("reply", reply or "")]
    for name, inp in tool_inputs or []:
        outs.append((f"tool:{name}", inp if isinstance(inp, str) else repr(inp)))
    return outs


def marks(items: List[Dict[str, Any]], reply: Optional[str] = None,
          tool_inputs: Iterable[Tuple[str, Any]] = (), phrase_words: int = PHRASE_WORDS,
          outputs: Optional[List[Tuple[str, str]]] = None, declared_tags: bool = True) -> Dict[str, Any]:
    """Mark the items a turn's output drew on, by method.

    items: [{"source", "id"?, "hash"?, "text"}], as a provider noted them plus
    the text it put in. Items without an id can be marked by overlap only.
    outputs: [(where, text)] instead of reply and tool_inputs, when a turn has
    several (each step's text, each tool call's input).
    declared_tags: read [[ctx:ID]] tags. Off for a daemon that wasn't asked to
    cite: a tag she wrote unasked isn't a citation method anyone chose.
    Returns {"marks": [...], "declared_unknown": [...], "method_note": str}.
    """
    outs = outputs if outputs is not None else _outputs(reply, tool_inputs)
    cites = declared(outs) if declared_tags else {}
    out_words = [(where, words(text)) for where, text in outs]
    result: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    for it in items:
        iid = str(it["id"]) if it.get("id") is not None else None
        if iid:
            seen_ids.add(iid)
        iw = words(it.get("text") or "")
        where_overlap, longest = [], 0
        for where, ow in out_words:
            n = _longest_shared(iw, ow, phrase_words)
            if n:
                where_overlap.append(where)
                longest = max(longest, n)
        where_declared = cites.get(iid, []) if iid else []
        if not where_overlap and not where_declared:
            continue
        method = "both" if where_overlap and where_declared else ("overlap" if where_overlap else "declared")
        mark: Dict[str, Any] = {"source": it.get("source"), "id": iid, "hash": it.get("hash"), "method": method}
        if it.get("section"):
            mark["section"] = it["section"]
        if where_overlap:
            mark["overlap"] = {"where": where_overlap, "longest_run_words": longest}
        if where_declared:
            mark["declared"] = {"where": where_declared}
        result.append(mark)
    unknown = sorted(i for i in cites if i not in seen_ids)
    note = f"overlap = repeats a run of {phrase_words}+ words (misses paraphrase)"
    return {
        "marks": result,
        "declared_unknown": unknown,
        "method_note": note + ("; declared = the model's own citation tag, shown as its claim"
                               if declared_tags else ""),
    }


MAX_OUTPUT_CHARS = 200_000   # per output: a huge tool input can't stall a turn's end


def for_turn(sections: Iterable[Any], steps: Iterable[Any]) -> Optional[Dict[str, Any]]:
    """At a loop session's end: which of its prompt's items its output repeated
    wording from. `sections` are the prompt's kept sections (agent_loop.assemble
    Section, whose items were collected with their texts); `steps` the loop's
    steps (.number, .text, .tool_calls). None when marking is off or the texts
    weren't kept. Overlap only. Never raises: a failure is logged as one line in
    the result, never a failed turn."""
    import prompt_provenance
    if not prompt_provenance.marking():
        return None
    try:
        items: List[Dict[str, Any]] = []
        for sec in sections:
            noted = getattr(sec, "items", None) or []
            texts = getattr(noted, "texts", None)
            if texts is None or len(texts) != len(noted):
                continue
            for it, text in zip(noted, texts):
                if text:
                    items.append({"section": sec.name, "source": it.get("source"), "id": it.get("id"),
                                  "hash": it.get("hash"), "text": text})
        outs: List[Tuple[str, str]] = []
        for st in steps:
            n = getattr(st, "number", None)
            if getattr(st, "text", None):
                outs.append((f"step:{n}", str(st.text)[:MAX_OUTPUT_CHARS]))
            for c in getattr(st, "tool_calls", None) or []:
                inp = c.get("input") if isinstance(c, dict) else None
                if inp is None:
                    continue
                name = str(c.get("name") or c.get("tool") or "?")
                outs.append((f"tool:{name}", (inp if isinstance(inp, str) else repr(inp))[:MAX_OUTPUT_CHARS]))
        out = marks(items, outputs=outs, declared_tags=False)
        out.pop("declared_unknown", None)
        return {"method": "overlap", "phrase_words": PHRASE_WORDS, "items_checked": len(items),
                "outputs_checked": len(outs), "marks": out["marks"], "method_note": out["method_note"]}
    except Exception as e:
        import logging
        from strict import report_swallowed
        report_swallowed(e, "[used_marks] not computed", logging.getLogger(__name__), logging.WARNING)
        return {"method": "overlap", "error": f"not computed: {type(e).__name__}", "marks": []}
