"""The house PeopleDex (house_dex.py; Kohl, 2026-12-24): one registry, one resolver, always on.
A synthetic house: a person with a Babelr handle, other names and socials on several platforms,
and a daemon. Every resolver in the vessel goes through house_dex; a handle on any platform is the
same person; display never rewrites what's stored; a daemon's own notes (peopledex.py) are never read."""
import json

import pytest

import house_dex


@pytest.fixture
def house(tmp_path, monkeypatch):
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "people.json").write_text(json.dumps({
        "rowan": {"name": "Rowan", "babelr": ["rwn"], "also": ["Rowan Vale"], "pronouns": "they/them",
                  "role": "the person whose house this is",
                  "socials": {"x": "@RowanOnX", "bluesky": "@rowanbird.bsky.social", "github": "RowanV",
                              "substack": "https://rowan.substack.com", "facebook": "Rowan Vale"}},
        "ash": {"name": "Ash", "babelr": ["ash"], "kind": "daemon", "pronouns": "she/her"}}))
    (shared / "known_as.json").write_text(json.dumps({"oldhandle": "Birch"}))
    monkeypatch.setenv("HOUSE_SHARED_DIR", str(shared))
    monkeypatch.setenv("HOUSE_PEOPLE", str(shared / "people.json"))       # conftest reads only these
    monkeypatch.setenv("BABELR_KNOWN_AS", str(shared / "known_as.json"))
    import babelr_organ.config as cfg
    monkeypatch.setattr(cfg, "load_config", lambda: type("C", (), {"known_as_path": tmp_path / "none.json"})())
    return shared


def test_a_handle_on_any_platform_is_the_same_person(house):
    for h in ["rwn", "@rwn", "Rowan", "rowan vale", "@RowanOnX", "rowanonx", "@rowanbird.bsky.social",
              "rowanbird", "RowanV"]:
        assert house_dex.name(h) == "Rowan", h
    assert house_dex.name("Rowan Vale") == "Rowan"
    assert house_dex.name("https://rowan.substack.com") is None    # a URL isn't a handle
    assert house_dex.name("oldhandle") == "Birch"                  # known_as.json, read after
    assert house_dex.name("nobody") is None


def test_resolve_puts_the_name_first_once(house):
    assert house_dex.resolve("rwn") == "Rowan (@rwn)"
    assert house_dex.resolve("@RowanOnX") == "Rowan (@RowanOnX)"
    assert house_dex.resolve("Rowan") == "Rowan"
    assert house_dex.resolve("Rowan Vale") == "Rowan"
    assert house_dex.resolve("stranger") == "@stranger"
    assert house_dex.handles_for("Rowan")[0] == "rwn"


def test_every_resolver_in_the_vessel_goes_through_it(house):
    import concerns, contact_history, house_people, known_names
    from babelr_organ.organ import who
    assert house_people.name_for("@RowanOnX") == "Rowan"
    assert who("RowanOnX", {}) == "Rowan (@RowanOnX)"            # the organ's turn lines
    assert contact_history._shown("rwn") == "Rowan (@rwn)"
    assert contact_history._person("@rowanbird")[0] == "Rowan"
    assert concerns.canon("@RowanOnX") == concerns.canon("rwn") == "rowan"   # one concern per person
    assert known_names.enabled() is True                           # the lever is retired
    assert known_names.annotate("@RowanOnX said hi to @rwn") == "Rowan (@RowanOnX) said hi to Rowan (@rwn)"


def test_one_person_is_never_listed_as_two(house):
    import known_names
    once = known_names.annotate("Rowan (@rwn): hi")
    assert once == "Rowan (@rwn): hi"                              # already named: not nested
    section = __import__("house_people").section()
    assert section.count("- Rowan,") == 1
    assert "on X @RowanOnX" in section and "Each of these is Rowan." in section


def test_display_never_rewrites_what_was_stored(house):
    import known_names
    msgs = [{"role": "user", "content": "@rwn: the kettle"}]
    out = known_names.annotate_messages(msgs)
    assert out[0]["content"] == "Rowan (@rwn): the kettle" and msgs[0]["content"] == "@rwn: the kettle"


def test_it_never_reads_a_daemons_own_notes(house, monkeypatch):
    import peopledex
    def boom(*a, **k):
        raise AssertionError("house_dex read a daemon's PeopleDex")
    monkeypatch.setattr(peopledex, "get_peopledex_manager", boom)
    assert house_dex.resolve("rwn") == "Rowan (@rwn)"


def test_no_people_file_means_handles_stay_handles(tmp_path, monkeypatch):
    monkeypatch.setenv("HOUSE_SHARED_DIR", str(tmp_path))
    import babelr_organ.config as cfg
    monkeypatch.setattr(cfg, "load_config", lambda: type("C", (), {"known_as_path": tmp_path / "x.json"})())
    assert house_dex.resolve("rwn") == "@rwn" and house_dex.name("Rowan") is None
