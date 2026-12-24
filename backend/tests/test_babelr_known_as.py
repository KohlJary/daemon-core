from babelr_organ.organ import read_known_as, who


def test_who_names_a_known_handle(tmp_path):
    p = tmp_path / "known_as.json"
    p.write_text('{"@Jaryk": "Kohl", "kohl": "Kohl", "bad": 3}')
    known = read_known_as(p)
    assert known == {"jaryk": "Kohl", "kohl": "Kohl"}
    assert who("jaryk", known) == "Kohl (@jaryk)"
    assert who("@JARYK", known) == "Kohl (@JARYK)"
    assert who("kohl", known) == "@kohl"          # no "(Kohl)" echo of its own name
    assert who("eris", known) == "@eris"


def test_missing_file_is_empty(tmp_path):
    assert read_known_as(tmp_path / "nope.json") == {}


def test_annotating_twice_doesnt_nest():
    """The name comes first now ("Kohl (@jaryk)"); a second pass leaves it alone."""
    from known_names import annotate
    once = annotate("@jaryk: I'm okay", {"jaryk": "Kohl"})
    assert once == "Kohl (@jaryk): I'm okay" and annotate(once, {"jaryk": "Kohl"}) == once
