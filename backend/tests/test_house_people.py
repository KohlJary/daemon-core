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
