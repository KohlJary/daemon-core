"""Her Babelr terms fail closed when the file is there but can't be read."""
from babelr_organ.terms import Terms


def test_missing_terms_are_no_answers_yet(tmp_path):
    t = Terms.load(tmp_path / "terms.json")
    assert t.remembers("someone") and t.listens_to("general")


def test_unreadable_terms_keep_no_dm_and_hear_no_channel(tmp_path):
    p = tmp_path / "terms.json"
    p.write_text('{"unremembered": ["someone"],')   # cut off mid-write
    t = Terms.load(p)
    assert not t.remembers("someone") and not t.remembers("anyone else")
    assert not t.listens_to("general")


def test_terms_that_are_not_an_object_fail_closed(tmp_path):
    p = tmp_path / "terms.json"
    p.write_text('["someone"]')
    assert not Terms.load(p).remembers("someone")
