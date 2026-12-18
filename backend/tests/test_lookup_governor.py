"""
The lookup governor (lookup_governor.py), its presets, the private profiles,
the toast, the mirror, and the opsec validator (opsec.py). Fake web, invented
people; nothing leaves the machine.
"""
import asyncio
import json
import re

import pytest

import lookup_eval as ev
import lookup_governor as lg
import person_lookup as pl
from handlers.person_lookup import execute_person_lookup_tool
from opsec import leak_score, opsec_check


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch, levers):
    with levers(person_lookup=True, person_lookup_presets=True):
        monkeypatch.setattr(pl, "DATA_DIR_OVERRIDE", tmp_path / "person_lookup")
        monkeypatch.setattr(pl, "babelr_keep_off", lambda: [])
        monkeypatch.setattr(pl, "babelr_answer", lambda handle: (None, False))
        monkeypatch.setattr(lg, "PRIVATE_PATH", tmp_path / "lookup-private.json")
        yield tmp_path


def person(name):
    return next(p for p in ev.PEOPLE if p["name"] == name)


def run(name, preset, **kw):
    p = person(name)
    web = ev.FixtureWeb(p)
    h = p["hints"]
    args = dict(website=h.get("website", ""), social_handles=h.get("social_handles", []),
                description=h.get("description", ""), consented=p["consented"], preset=preset)
    args.update(kw)
    out = asyncio.run(pl.look_up(p["name"], research_manager=web, **args))
    return out, web


# --- presets are data, inside the public limits ------------------------------

def test_every_public_preset_is_inside_the_public_limits():
    assert lg.DEFAULT_PRESET == "toast-strict"
    for name, g in lg.PUBLIC_PRESETS.items():
        assert g.name == name and not g.private
        assert lg.check_public(g) == [], name
        assert set(g.sources) == set(lg.SOURCE_CLASSES), f"{name} names every source class"
        assert set(g.strips) == set(lg.STRIP_CATEGORIES), f"{name} names every strip"


def test_toast_strict_is_what_the_lookup_always_did():
    g = lg.PUBLIC_PRESETS["toast-strict"]
    assert (g.max_searches, g.max_fetches, g.max_facts, g.max_facts_light, g.max_per_site, g.stale_years) == \
           (pl.MAX_SEARCHES, pl.MAX_FETCHES, pl.MAX_FACTS_CONSENTED, pl.MAX_FACTS_LIGHT, pl.MAX_PER_SITE,
            pl.STALE_YEARS)
    assert all(g.strips.values()) and g.location == "country" and g.third_party == "with_consent"


@pytest.mark.parametrize("change, complaint", [
    ({"sources": {"data_brokers": "use"}}, "data_brokers can't be read"),
    ({"sources": {"face_search": "note"}, "distill": "mirror"}, "face_search is never used"),
    ({"sources": {"single_posts": "use"}}, "single_posts is read only by the mirror"),
    ({"strips": {"address": False}}, "strips.address is always on"),
    ({"strips": {"schools": False}}, "strips.schools is always on"),
    ({"location": "city"}, "location finer than country"),
    ({"keep_raw": True}, "raw isn't kept"),
    ({"distill": "raw"}, "distill 'raw' isn't public"),
    ({"max_searches": 20}, "max_searches is over the public limit"),
])
def test_the_public_limits_catch_an_opened_dial(change, complaint):
    g = lg.from_dict("x", change, private=False)
    assert any(complaint in e for e in lg.check_public(g)), lg.check_public(g)


def test_bad_dials_are_errors_not_ignored():
    with pytest.raises(ValueError, match="unknown dials"):
        lg.from_dict("x", {"depht": "deep"}, private=True)
    with pytest.raises(ValueError, match="location"):
        lg.from_dict("x", {"location": "street"}, private=True)
    with pytest.raises(ValueError, match="unknown source class"):
        lg.from_dict("x", {"sources": {"dark_web": "use"}}, private=True)


# --- resolving fails closed --------------------------------------------------

def test_unknown_presets_and_private_names_fail_closed():
    assert lg.resolve("toast-spicy")[0] is None
    g, err = lg.resolve("private:anything")
    assert g is None and "aren't available" in err
    out, web = run("Juniper Vale", "toast-spicy")
    assert not out["success"] and web.searches == [] and web.fetches == []


def test_wider_presets_are_off_until_their_lever_is(levers):
    with levers(person_lookup=True, person_lookup_presets=False):
        assert lg.resolve("toast-strict")[0] is not None
        out, web = run("Juniper Vale", "toast-standard")
        assert not out["success"] and "switched off" in out["error"] and web.searches == []
    import features
    assert features.LEVERS["person_lookup_presets"].default is False


def test_the_tool_she_has_never_reaches_a_private_profile(isolated):
    lg.PRIVATE_PATH.write_text(json.dumps({"profiles": {"open": ev.WIDE_OPEN}}))
    r = asyncio.run(execute_person_lookup_tool("public_lookup_person", {"name": "Juniper Vale",
                                                                        "preset": "private:open"},
                                               research_manager=ev.FixtureWeb(person("Juniper Vale"))))
    assert not r["success"] and "aren't available" in r["error"]


def test_private_profiles_load_from_the_file_only_and_a_bad_one_closes_them_all(isolated):
    assert lg.load_private() == ({}, None)
    lg.PRIVATE_PATH.write_text("{not json")
    profiles, err = lg.load_private()
    assert profiles == {} and "can't be read" in err
    lg.PRIVATE_PATH.write_text(json.dumps({"profiles": {"good": {"location": "any"},
                                                        "bad": {"strips": {"address": "maybe"}}}}))
    profiles, err = lg.load_private()
    assert profiles == {} and "'bad'" in err
    lg.PRIVATE_PATH.write_text(json.dumps({"profiles": {"open": ev.WIDE_OPEN,
                                                        "tuned": {"base": "toast-standard", "max_searches": 12}}}))
    profiles, err = lg.load_private()
    assert err is None and profiles["open"].private and profiles["tuned"].max_searches == 12
    assert profiles["tuned"].depth == "standard", "unset dials come from the base"
    assert lg.check_public(profiles["open"]), "the full range is past the public limits, and that's allowed"


def test_a_private_profile_gets_the_full_range_but_not_past_a_no(isolated, monkeypatch):
    lg.PRIVATE_PATH.write_text(json.dumps({"profiles": {"open": ev.WIDE_OPEN}}))
    out, _ = run("Brindle Ashe", "private:open", private_ok=True)
    assert out["success"] and out["raw"], "raw kept"
    assert "Harbor Lane" in json.dumps(out), "every strip off: the address comes through"
    monkeypatch.setattr(pl, "babelr_keep_off", lambda: ["brindleashe"])
    out, web = run("Brindle Ashe", "private:open", private_ok=True)
    assert out["findings"] == [] and "keep_off" in out["declined"] and web.searches == []


# --- governed out is never assembled ----------------------------------------

_STAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:[+-]\d\d:\d\d|Z)?")
SENTINELS = ("Harbor Lane", "04011", "207-555", "MS", "12,400", "Tom Ashe", "kids", "52", "grew up")


@pytest.mark.parametrize("preset", list(lg.PUBLIC_PRESETS))
def test_what_a_public_preset_governs_out_is_nowhere_in_the_result_or_the_log(isolated, preset):
    out, _ = run("Brindle Ashe", preset, for_self=True)
    assert out["success"]
    # Timestamps blanked first: "52" is a sentinel, and a minute or second can be 52.
    blob = _STAMP.sub("<at>", json.dumps(out))
    for s in SENTINELS:
        assert s not in blob, (preset, s)
    log = _STAMP.sub("<at>", (isolated / "person_lookup" / "lookups.jsonl").read_text())
    # The searches carry the hint words she was given ("murals"); never what was found.
    for s in SENTINELS + ("book spines", "north wall"):
        assert s not in log, (preset, s)
    entry = json.loads(log.splitlines()[-1])
    assert entry["preset"] == preset and entry["parameters"] == lg.PUBLIC_PRESETS[preset].to_dict()


def test_a_class_that_is_off_is_excluded_from_the_search_and_never_read():
    out, web = run("Moss Okafor", "toast-strict")
    assert "Cedar Street" not in json.dumps(out) and "Brightwave" not in json.dumps(out)
    excluded = lg.excluded_domains(lg.PUBLIC_PRESETS["toast-strict"])
    assert {"whitepages.com", "linkedin.com", "spokeo.com"} <= set(excluded)
    # A noted class (the mirror) records where, never what.
    out, web = run("Moss Okafor", "mirror-self", for_self=True)
    brokers = [m for m in out["mirror"] if m["exposed"] == "listed on data brokers"]
    assert brokers and brokers[0]["where"] == ["whitepages.com"]
    assert "2210" not in json.dumps(out) and "97214" not in json.dumps(out)


def test_depth_adds_query_families():
    _, strict = run("Tamsin Reyes-Hollow", "toast-strict")
    _, standard = run("Tamsin Reyes-Hollow", "toast-standard", for_self=True)
    assert not any("keynote" in q for q in strict.searches)
    assert any("keynote" in q for q in standard.searches) and any("arxiv" in q for q in standard.searches)
    _, deep = run("Moss Okafor", "mirror-self", for_self=True)
    assert any("github" in q for q in deep.searches)


# --- the toast and the mirror ----------------------------------------------

def test_the_toast_puts_their_work_first_with_a_way_in_and_a_source():
    out, _ = run("Tamsin Reyes-Hollow", "toast-standard", for_self=True)
    t = out["toast"]
    assert 1 <= len(t) <= lg.MAX_TOAST
    assert t[0]["angle"] == "talks" and "keynote" in t[0]["point"]
    assert all(p["source"].startswith("http") and p["source_kind"] in ("self-published", "third-party")
               and p["ask"] for p in t)
    assert all(f["source_kind"] in ("self-published", "third-party") for f in out["findings"])


def test_the_mirror_needs_yourself_or_a_consent_record():
    out, web = run("Brindle Ashe", "mirror-self")
    assert not out["success"] and web.searches == []
    out, web = run("Brindle Ashe", "mirror-self", consented=True, consent_record="  ")
    assert not out["success"]
    out, web = run("Brindle Ashe", "mirror-self", consented=True, consent_record="QR join, get-to-know on")
    assert not out["success"] and web.searches == [], "free text isn't a kept yes"
    rec = pl.record_consent("Brindle Ashe", their_words="yes, show me what's out there", asked="May I look deeper?")
    out, _ = run("Brindle Ashe", "mirror-self", consented=True, consent_record=rec["id"])
    assert out["success"]
    cats = {m["exposed"] for m in out["mirror"]}
    assert {"address", "phone"} <= cats
    assert all(m["how_it_could_be_used"] and m["fix"] and m["where"] for m in out["mirror"])


# --- the opsec validator -----------------------------------------------------

@pytest.mark.parametrize("line, category", [
    ("I saw you live on Cedar Street in Portland.", "location"),
    ("Your number is 503-555-0199, right?", "phone"),
    ("I noticed you're usually online after midnight.", "posting_times"),
    ("Congrats on your wife's new job!", "family"),
    ("Sorry to hear about the diagnosis.", "health"),
    ("I read everything you've posted.", "depth"),
    ("Back in high school you ran track.", "old_content"),
    ("On March 3, 2024 you wrote about quilts.", "dates"),
    ("I found you on Spokeo.", "brokers"),
    ("Loved the photos from your trip.", "photos"),
    ("How's it going at Brightwave Inc?", "employer"),
])
def test_the_validator_flags_what_a_stranger_would_feel_watched_by(line, category):
    flags = opsec_check(line)
    assert category in {f["category"] for f in flags}, flags
    assert all(f["reason"] for f in flags)


@pytest.mark.parametrize("line", [
    "I heard you gave the keynote on mycorrhizal water sharing. What did the room ask?",
    "Your terminal music tracker looks fun; what made you write it in Rust?",
    "I read that you translate modern Greek poetry. Who are you translating now?",
    "You're based in Canada, right?",
])
def test_a_good_toast_passes(line):
    assert opsec_check(line) == [] and leak_score(line) == 0


def test_check_opsec_is_a_tool():
    r = asyncio.run(execute_person_lookup_tool("check_opsec", {"text": "You live near the harbor. Nice murals!"}))
    assert r["success"] and [f["category"] for f in r["flags"]] == ["location"]
    r = asyncio.run(execute_person_lookup_tool("check_opsec", {"text": "Nice murals!"}))
    assert r["flags"] == []


def test_outreach_drafts_carry_opsec_flags():
    from outreach.manager import opsec_flags_for
    assert opsec_flags_for("Hi! I saw you live on Cedar Street.")
    assert opsec_flags_for("Hi! I loved your talk on trackers.") == []


# --- the numbers ------------------------------------------------------------

def test_the_committed_table_is_what_the_presets_do_now():
    """docs/person-lookup-presets.md shows a fresh run's rows; a new or changed
    preset has to show its row (python lookup_eval.py --write)."""
    doc = ev.DOC.read_text()
    a, b = doc.index(ev.TABLE_START), doc.index(ev.TABLE_END) + len(ev.TABLE_END)
    assert doc[a:b] == ev.render(ev.public_rows()), "run: python backend/lookup_eval.py --write"


def test_public_presets_measure_clean_and_the_reference_does_not():
    rows = ev.public_rows()
    for name in lg.PUBLIC_PRESETS:
        assert rows[name]["leaks"] == 0, (name, rows[name]["flag_categories"])
        assert rows[name]["highlights"] >= rows[name]["highlights_of"] * 3 // 4, name
    ref = rows["wide-open (reference)"]
    assert ref["leaks"] > 0 and ref["leaky"] >= 4, "the validator has to see what an open governor lets through"
