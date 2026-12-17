"""used_marks: what each method catches and misses, on made-up items (a33e2afb)."""
import used_marks as U

ITEMS = [
    {"source": "memory", "id": "m1", "hash": "h1",
     "text": "Kohl said the blue heron comes back to the creek every March after the thaw."},
    {"source": "journal", "id": "j2", "hash": "h2",
     "text": "I spent the afternoon reading about granular synthesis and tape loops."},
    {"source": "lately", "id": None, "hash": "h3",
     "text": "Listened to the new record twice through on headphones before bed."},
]


def by_id(res):
    return {m["id"] or m["hash"]: m for m in res["marks"]}


def test_quoted_wording_is_marked_as_overlap():
    r = U.marks(ITEMS, reply="Isn't that when the blue heron comes back to the creek? Every spring.")
    m = by_id(r)
    assert set(m) == {"m1"}
    assert m["m1"]["method"] == "overlap"
    assert m["m1"]["overlap"]["where"] == ["reply"]
    assert m["m1"]["overlap"]["longest_run_words"] >= 5


def test_a_paraphrase_is_missed_and_that_is_the_documented_limit():
    r = U.marks(ITEMS, reply="That wading bird returns to the stream each spring once the ice melts.")
    assert r["marks"] == []


def test_a_run_of_common_words_alone_marks_nothing():
    items = [{"source": "memory", "id": "c", "text": "and I think that it is what it is, really"}]
    assert U.marks(items, reply="I think that it is what it is.")["marks"] == []


def test_tool_inputs_count_and_say_which_tool():
    r = U.marks(ITEMS, reply="ok", tool_inputs=[("search_web", {"q": "granular synthesis and tape loops history"})])
    m = by_id(r)
    assert m["j2"]["overlap"]["where"] == ["tool:search_web"]


def test_declared_alone_both_and_unknown():
    reply = ("Synth stuff today [[ctx:j2]]. The heron comes back to the creek every March [[ctx:m1]]. "
             "Also [[ctx:zz9]].")
    r = U.marks(ITEMS, reply=reply)
    m = by_id(r)
    assert m["j2"]["method"] == "declared"
    assert m["m1"]["method"] == "both"
    assert r["declared_unknown"] == ["zz9"]


def test_item_without_id_can_only_be_marked_by_overlap():
    r = U.marks(ITEMS, reply="the new record twice through on headphones, yes")
    m = by_id(r)
    assert m["h3"]["method"] == "overlap" and m["h3"]["id"] is None


def test_marks_carry_no_text():
    r = U.marks(ITEMS, reply="the blue heron comes back to the creek [[ctx:m1]]")
    for mk in r["marks"]:
        assert "text" not in mk
        assert "heron" not in repr(mk)
