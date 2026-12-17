from babelr_organ.organ import read_known_as, who


def test_who_names_a_known_handle(tmp_path):
    p = tmp_path / "known_as.json"
    p.write_text('{"@Jaryk": "Kohl", "kohl": "Kohl", "bad": 3}')
    known = read_known_as(p)
    assert known == {"jaryk": "Kohl", "kohl": "Kohl"}
    assert who("jaryk", known) == "@jaryk (Kohl)"
    assert who("@JARYK", known) == "@JARYK (Kohl)"
    assert who("kohl", known) == "@kohl"          # no "(Kohl)" echo of its own name
    assert who("eris", known) == "@eris"


def test_missing_file_is_empty(tmp_path):
    assert read_known_as(tmp_path / "nope.json") == {}
