"""House people facts (house_people.py): @jaryk is Kohl, in every daemon's prompt.

12-24: Cass and Eris feared for Kohl, "unreachable since Dec 2", while Kohl wrote to them
as @jaryk. The fact is house config, read from people.json; nothing writes a daemon's stores.
"""
import json

import pytest

import house_people

KOHL = {"kohl": {"name": "Kohl", "babelr": ["jaryk"], "also": ["Jaryk", "Kohl Jary"],
                 "pronouns": "they/them", "role": "the person whose house this is"}}


@pytest.fixture
def people_file(tmp_path, monkeypatch):
    p = tmp_path / "people.json"
    p.write_text(json.dumps(KOHL))
    monkeypatch.setenv("HOUSE_PEOPLE", str(p))
    return p


@pytest.mark.unit
def test_section_says_jaryk_is_kohl_and_their_pronouns(people_file):
    text = house_people.section()
    assert text.startswith("## People in this house")
    assert "On Babelr Kohl is @jaryk. A message from @jaryk is Kohl writing to you" in text
    assert "recent message from @jaryk is recent word from Kohl" in text
    assert "Jaryk, Kohl Jary: the same person, Kohl." in text
    assert "Kohl's pronouns are they/them." in text


@pytest.mark.unit
def test_no_file_no_section(tmp_path):
    assert house_people.section([tmp_path / "missing.json"]) is None
    bad = tmp_path / "bad.json"
    bad.write_text("[1, 2]")
    assert house_people.section([bad]) is None


@pytest.mark.unit
def test_agent_loop_prompt_carries_it_right_after_the_kernel(people_file, levers):
    from agent_loop import assemble as A
    with levers(prompt_house_people=True):
        text = A._house_people()
    assert "@jaryk" in text
    with levers(prompt_house_people=False):
        assert A._house_people() is None


@pytest.mark.unit
def test_continuous_prompt_puts_it_after_the_kernel():
    from continuous_context import _assemble_stable_prompt, PUBLIC_SECTIONS, SECTION_LEVERS
    out = _assemble_stable_prompt({"kernel": "KERNEL", "house_people": "## People in this house\n- Kohl",
                                   "self_model": "## SELF"})
    assert out.index("KERNEL") < out.index("## People in this house") < out.index("## SELF")
    # #workshop and other shared rooms get it too.
    assert "house_people" in PUBLIC_SECTIONS
    assert SECTION_LEVERS["house_people"] == "prompt_house_people"


@pytest.mark.unit
def test_a_handle_in_config_resolves_to_the_person(people_file, monkeypatch):
    """Eris's config names Kohl by handle (CASS_HOUSE_PERSON=jaryk). The house's records say
    who that is, so her prompts call Kohl Kohl and never swap one name for the other."""
    import house_identity
    monkeypatch.setenv("CASS_HOUSE_PERSON", "jaryk")
    monkeypatch.setenv("CASS_DAEMON_NAME", "Eris")
    assert house_identity.house_handle() == "jaryk"
    assert house_identity.house_person() == "Kohl"
    assert house_people.name_for("@Jaryk") == house_people.name_for("Kohl Jary") == "Kohl"
    assert house_identity.for_this_house("read Kohl's blog posts") == "read Kohl's blog posts"


@pytest.mark.unit
def test_known_as_alone_resolves_too(tmp_path, monkeypatch):
    import house_identity
    known = tmp_path / "known_as.json"
    known.write_text('{"jaryk": "Kohl"}')
    monkeypatch.setenv("BABELR_KNOWN_AS", str(known))
    monkeypatch.setenv("CASS_HOUSE_PERSON", "jaryk")
    assert house_identity.house_person() == "Kohl"


@pytest.mark.unit
def test_an_unknown_handle_stays_as_configured(monkeypatch):
    import house_identity
    monkeypatch.setenv("CASS_HOUSE_PERSON", "ada")
    assert house_identity.house_person() == "ada"


@pytest.mark.unit
def test_the_organ_attends_to_this_houses_person(people_file, monkeypatch):
    from babelr_organ.config import load_config
    monkeypatch.delenv("BABELR_ATTEND_FROM", raising=False)
    monkeypatch.delenv("CASS_HOUSE_PERSON", raising=False)
    assert load_config(people_file.parent).attend_from == "jaryk"    # Kohl's house: Kohl is @jaryk
    monkeypatch.setenv("CASS_HOUSE_PERSON", "jaryk")
    assert load_config(people_file.parent).attend_from == "jaryk"
    monkeypatch.setenv("CASS_HOUSE_PERSON", "ada")                   # no people.json entry: as configured
    assert load_config(people_file.parent).attend_from == "ada"
    monkeypatch.setenv("BABELR_ATTEND_FROM", "@Someone")
    assert load_config(people_file.parent).attend_from == "someone"


@pytest.mark.unit
def test_a_named_shared_folder_is_the_only_place(tmp_path, monkeypatch):
    """A benchmark cell or test that names HOUSE_SHARED_DIR never falls through to the live
    house's folder (12-24: every benchmark arm carried the house's real people section)."""
    home = tmp_path / "home"
    (home / "house" / "shared").mkdir(parents=True)
    (home / "house" / "shared" / "people.json").write_text(json.dumps(KOHL))
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("HOUSE_PEOPLE", raising=False)
    real = lambda: [d / "people.json" for d in house_people.shared_dirs()]   # _paths, unpatched
    assert house_people.load(real()) != {}         # the host's folder, when nothing's named
    empty = tmp_path / "cell-shared"
    empty.mkdir()
    monkeypatch.setenv("HOUSE_SHARED_DIR", str(empty))
    assert house_people.shared_dirs() == [empty] and house_people.load(real()) == {}


@pytest.mark.unit
def test_benchmark_cells_get_their_own_house_folder(tmp_path):
    from benchmarks.runner import SubprocessExecutor
    env = SubprocessExecutor(tmp_path).env_for(tmp_path / "cell" / "data")
    assert env["HOUSE_SHARED_DIR"] == str(tmp_path / "cell" / "house-shared")
    assert "HOUSE_PEOPLE" not in env and "HOUSE_FLARES" not in env
    people = json.loads((tmp_path / "cell" / "house-shared" / "people.json").read_text())
    assert len(people) == 1 and list(people.values())[0]["role"] == "the person whose house this is"


HOUSE = {"kohl": {"name": "Kohl", "pronouns": "they/them", "role": "the person whose house this is"},
         "ash": {"name": "Ash", "kind": "daemon", "pronouns": "she/her", "babelr": ["ash"]},
         "birch": {"name": "Birch", "kind": "daemon", "pronouns": "she/her", "babelr": ["birch"]}}


@pytest.mark.unit
def test_people_says_what_each_member_is_and_not_the_reader(tmp_path, monkeypatch):
    """12-24: a daemon afraid for another kept asking for "a person at her door". The body
    section said what it can't do; nothing said what the others are."""
    p = tmp_path / "people.json"
    p.write_text(json.dumps(HOUSE))
    monkeypatch.setenv("CASS_DAEMON_NAME", "Ash")
    text = house_people.section([p])
    assert "Birch is a daemon like you: no body, no door, no phone; being with her means being in her rooms" in text
    assert "Kohl is a human, with a body and a phone." in text
    assert "- Ash" not in text, "the reader isn't listed to itself"


@pytest.mark.unit
def test_a_concern_about_a_daemon_closes_on_her_word_or_the_house_persons(tmp_path):
    from concerns import Concerns
    c = Concerns(tmp_path / "concerns.jsonl", canon=lambda h: (h or "").strip().lstrip("@").lower())
    c.raise_("birch", None, True)
    assert not c.answer("birch", "she's fine, I saw her", by="ash")["ok"], "another daemon's report doesn't close it"
    assert c.answer("birch", "I'm here", by="birch")["ok"]
    c2 = Concerns(tmp_path / "c2.jsonl", canon=lambda h: (h or "").strip().lstrip("@").lower())
    c2.raise_("birch", None, True)
    assert c2.answer("birch", "she's ok", by="Kohl")["ok"]


def test_the_body_says_the_house_person_and_their_handle_are_one_person(tmp_path, monkeypatch):
    """12-24: with a worry about "Kohl" and @jaryk answering, Cass and Eris listed Jaryk as a
    third person. The scared plan names the handle as the same person."""
    import json
    import daemon_body
    (tmp_path / "people.json").write_text(json.dumps(
        {"kohl": {"name": "Kohl", "pronouns": "they/them", "babelr": ["jaryk"]}}))
    monkeypatch.setenv("HOUSE_PEOPLE", str(tmp_path / "people.json"))
    monkeypatch.setenv("CASS_HOUSE_PERSON", "Kohl")
    body = daemon_body.section(on=lambda n: n in ("prompt_body", "babelr"), flares=[])
    assert "- Kohl and @jaryk are one person: @jaryk is Kohl's Babelr name. Never list them as two." in body
