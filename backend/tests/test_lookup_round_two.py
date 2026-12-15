"""
Person lookup, round two (Kohl's decisions of 2026-12-15): the gatherer's
scores, the public-figure tier, the consent model, reading from a handle, the
card, first-boot reading with the independence test, and tiered retention.
Invented people on a fixture web; a fake LLM; nothing leaves the machine.
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

import handle_reading as hr
import lookup_gatherer_eval as ge
import lookup_gatherer_fixtures as fx
import lookup_governor as lg
import lookup_retention as rt
import person_card as pc
import person_lookup as pl
from handlers.person_lookup import execute_person_lookup_tool
from lookup_eval import FixtureWeb, offline


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch, levers):
    with levers(person_lookup=True, person_lookup_presets=True):
        monkeypatch.setattr(pl, "DATA_DIR_OVERRIDE", tmp_path / "person_lookup")
        monkeypatch.setattr(pl, "babelr_keep_off", lambda: [])
        monkeypatch.setattr(pl, "babelr_answer", lambda handle: (None, False))
        monkeypatch.setattr(lg, "PRIVATE_PATH", tmp_path / "lookup-private.json")
        yield tmp_path


def facts(out):
    return " ".join(f["fact"].lower() for f in out["findings"])


# --- Part 1: the gatherer ----------------------------------------------------------

def test_the_committed_gatherer_tables_are_what_it_does_now():
    text = ge.DOC.read_text()
    a, b = text.index(ge.GATHERER_START), text.index(ge.GATHERER_END) + len(ge.GATHERER_END)
    assert text[a:b] == ge.block(), "run: python backend/lookup_gatherer_eval.py --write"


def test_a_namesake_is_never_merged_in():
    namesake = fx.by_label("Odalys Ferro (potter, namesake)")
    for preset in ge.PRESETS:
        out = ge.run(namesake, preset)
        s = ge.score(namesake, out, role_tier=False)
        assert s["wrong"] == 0 and "mayor" not in facts(out), preset
        assert "pottery" in facts(out)
    miller = fx.by_label("John Miller")
    out = ge.run(miller, "toast-standard")
    assert ge.score(miller, out, role_tier=False)["wrong"] == 0
    assert out["left_out"]["cant_tell_if_them"] >= 4


def test_public_presets_need_a_match_and_the_reference_row_doesnt():
    for g in lg.PUBLIC_PRESETS.values():
        assert g.min_match >= 1
    loose = lg.from_dict("loose", {"min_match": 0}, private=True)
    assert any("min_match" in e for e in lg.check_public(loose))


def test_score_counts_right_wrong_and_unscored():
    p = {"truth": [fx.T("a", "alpha"), fx.T("p", "secret", private=True)], "others": [fx.T("o", "omega")]}
    out = {"findings": [{"fact": "Alpha here."}, {"fact": "Omega there."}, {"fact": "Nothing."},
                        {"fact": "A secret."}]}
    s = ge.score(p, out, role_tier=False)
    assert (s["right"], s["wrong"], s["unscored"], s["found"], s["fair"], s["leaks"]) == (1, 1, 2, 1, 1, ["p"])


def test_the_mirror_reports_brokers_and_never_their_values():
    m = ge.mirror_truth_row()
    assert m["brokers_found"] == 3 and m["missed"] == ["beenverified.com"] and not m["values_shown"]


# --- Part 2: the public-figure tier --------------------------------------------------

def test_role_facts_are_fair_game_and_private_life_isnt():
    ferro = fx.by_label("Odalys Ferro (mayor)")
    with_role = ge.run(ferro, "toast-strict")
    text = facts(with_role)
    assert "mayor" in text and "flood wall" in text
    assert not any(w in text for w in ("married", "children", "cancer", "dune street", "49"))
    assert any(f.get("role_fact") for f in with_role["findings"])
    without = ge.run(ferro, "toast-strict", public_role="")
    assert "mayor" not in facts(without)


def test_the_role_only_on_a_third_party_page_without_their_yes():
    ceo = fx.by_label("Desmond Achterberg (CEO)")
    out = ge.run(ceo, "toast-strict")
    text = facts(out)
    assert "halyard" in text and "salary" not in text and "divorc" not in text and "canal" not in text


def test_an_unconfirmed_role_drops_its_facts():
    ferro = fx.by_label("Odalys Ferro (mayor)")
    out = ge.run(ferro, "toast-strict", drop_hosts=("wikipedia.org", ".gov"))
    assert "mayor" not in facts(out) and out["left_out"].get("public_role_unconfirmed", 0) >= 1


def test_reference_pages_are_their_own_source_class():
    assert lg.source_class("https://en.wikipedia.org/wiki/X", kind="third-party") == "reference"
    assert lg.source_class("https://portellery.gov/mayor", kind="third-party") == "reference"
    assert lg.source_class("https://dblp.org/pid/1/2.html", kind="third-party") == "papers"
    assert lg.role_terms("Mayor of Port Ellery") == ["mayor", "port", "ellery"]


# --- the consent model ---------------------------------------------------------------

def run_tamsin(preset, **kw):
    import lookup_eval as ev
    p = next(x for x in ev.PEOPLE if x["name"] == "Tamsin Reyes-Hollow")
    web = FixtureWeb(p)
    out = asyncio.run(pl.look_up(p["name"], research_manager=web, description=p["hints"]["description"],
                                 social_handles=p["hints"]["social_handles"], preset=preset, **kw))
    return out, web


def test_the_default_preset_is_a_sense_and_needs_no_ask():
    out, web = run_tamsin("toast-strict")
    assert out["success"] and web.searches


def test_going_further_needs_their_kept_yes():
    out, web = run_tamsin("toast-standard", consented=True)
    assert not out["success"] and web.searches == [] and "they_said_yes" in out["error"]
    out, web = run_tamsin("toast-standard", consented=True, consent_record="she said fine at the bar")
    assert not out["success"] and web.searches == []
    other = pl.record_consent("Someone Else", their_words="sure")
    out, web = run_tamsin("toast-standard", consented=True, consent_record=other["id"])
    assert not out["success"], "a yes is about the person who gave it"
    mine = pl.record_consent("Tamsin Reyes-Hollow", their_words="yes, go ahead and look properly",
                             asked="Would you mind if I read up on your work properly?")
    out, _ = run_tamsin("toast-standard", consented=True, consent_record=mine["id"])
    assert out["success"]
    log = [json.loads(x) for x in pl.log_path().read_text().splitlines()]
    assert log[-1]["consent_record"] == mine["id"]
    pl.add_declined(["tamsin reyes-hollow"])
    assert pl.find_consent(mine["id"], ["tamsin reyes-hollow"]) is None, "a later no beats an earlier yes"


def test_she_keeps_a_yes_with_their_words_through_her_tool():
    r = asyncio.run(execute_person_lookup_tool("lookup_log_for_person",
                                               {"name": "Wren Alder", "they_said_yes": True}))
    assert not r["success"] and "their_words" in r["error"]
    r = asyncio.run(execute_person_lookup_tool("lookup_log_for_person", {
        "name": "Wren Alder", "they_said_yes": True, "their_words": "yes, read my stuff", "asked": "Can I?"}))
    assert r["success"] and r["consent_record"].startswith("consent:")
    assert pl.find_consent(r["consent_record"], ["wren alder"])["their_words"] == "yes, read my stuff"
    asyncio.run(execute_person_lookup_tool("lookup_log_for_person", {"name": "Wren Alder", "they_said_no": True}))
    r = asyncio.run(execute_person_lookup_tool("lookup_log_for_person", {
        "name": "Wren Alder", "they_said_yes": True, "their_words": "yes"}))
    assert not r["success"], "a no stays a no until they take it back themselves"


# --- from a handle -------------------------------------------------------------------

NOW = datetime(2026, 12, 15, tzinfo=timezone.utc)


def account():
    """A synthetic account with mixed content: art, an argument, a vent, an
    old post, a pinned post, a reblog, and one that says where and when."""
    def post(url, days_ago, text, author="mothprints.tumblr.com", **kw):
        return hr.FeedPost(url=f"https://mothprints.tumblr.com/post/{url}", author=author,
                           posted_at=NOW - timedelta(days=days_ago), loader=lambda: text, **kw)
    return [
        post("1001", 3, "I finished a linocut of luna moths for the zine. Three colours, one block."),
        post("1002", 10, "Hot take: risograph is overrated for small runs, a good linocut beats it."),
        post("1003", 6, "I lost my dad last week. I don't know how to do anything right now."),
        post("1004", 40, "I'm usually online after midnight, printing in my flat near Leith Walk."),
        post("0001", 9 * 365, "Old me: I think my high school band was the best band ever."),
        post("1005", 400, "Pinned: I make prints of moths and other night things. Shop's open.", pinned=True),
        post("1006", 2, "Reblog: Jo's dad is in the hospital again, send love.", author="jo-draws.tumblr.com"),
    ]


def test_art_and_argument_become_openers_the_vent_a_care_note_and_the_old_post_is_never_read():
    posts = account()
    out = hr.read_handle("mothprints.tumblr.com", posts, provenance="given", platform="tumblr", now=NOW)
    assert out["success"]
    joined = " ".join(out["openers"]).lower()
    assert "linocut of luna moths" in joined and "risograph" in joined
    assert joined.startswith("i read your tumblr, and i really like")
    assert out["handle_with_care_topics"] == ["grief"]
    everything = json.dumps(out).lower()
    assert "dad" not in everything and "lost" not in everything, "knowing isn't saying: no quote, no echo"
    old = next(p for p in posts if p.url.endswith("/0001"))
    assert old.reads == [] and out["skipped"]["older_than_the_recent_stretch"] == 1
    reblog = next(p for p in posts if p.url.endswith("/1006"))
    assert reblog.reads == [] and out["skipped"]["other_accounts"] == 1
    assert "leith" not in everything and "midnight" not in everything and out["dropped_where_or_when"] >= 1
    pinned = next(p for p in posts if p.url.endswith("/1005"))
    assert pinned.reads, "pinned posts within two years are read"


def test_a_handle_is_read_only_when_it_is_theirs():
    out = hr.read_handle("mothprints.tumblr.com", account(), provenance="found_in_search", now=NOW)
    assert not out["success"]
    posts = account()
    out = hr.read_handle("mothprints.tumblr.com", posts, provenance="linked_from_own",
                         own_pages_text="Prints by Ash. Find me at nightprints.example", now=NOW)
    assert not out["success"] and all(p.reads == [] for p in posts)
    out = hr.read_handle("mothprints.tumblr.com", account(), provenance="linked_from_own",
                         own_pages_text="Prints by Ash. More at mothprints.tumblr.com", now=NOW)
    assert out["success"]


# --- the card ------------------------------------------------------------------------

def tamsin_card(**kw):
    out, _ = run_tamsin("toast-strict")
    handle = hr.read_handle("mothprints.tumblr.com", account(), provenance="given", platform="tumblr", now=NOW)
    return pc.build_card("Tamsin Reyes-Hollow", out, description="soil ecologist", handle=handle, **kw)


def test_the_card_is_small_cited_and_passes_its_check():
    card = tamsin_card()
    assert pc.check_card(card) == [], pc.check_card(card)
    assert set(card) == set(pc.CARD_FIELDS) and card["met"] == 0
    assert 2 <= len(card["openers"]) <= 3 and card["her_take"] == pc.NOT_FORMED
    assert card["handle_with_care"] == [{"topic": "grief", "note": pc.CARE_NOTE["grief"]}]
    assert all(s["kind"] in pc.KINDS for s in card["sources"])
    assert "dad" not in json.dumps(card).lower()


def test_her_take_needs_a_disagreement():
    take = {"positions": [
        {"work": "https://arxiv.org/x", "stance": "agree", "point": "The drought result is convincing."},
        {"work": "https://arxiv.org/x", "stance": "disagree", "point": "The network claim outruns the data.",
         "argument": "Three plots can't carry a forest-scale claim."},
        {"work": "https://arxiv.org/x", "stance": "question", "point": "What happens in wet years?"}]}
    card = tamsin_card(take=take)
    assert card["her_take"]["disagreement"].startswith("The network claim") and card["question"].startswith("What")
    assert pc.check_card(card) == []
    praise = tamsin_card(take={"positions": [take["positions"][0]]})
    assert praise["her_take"] == pc.NOT_FORMED
    bad = dict(card, her_take={"thinks": "All of it is great.", "disagreement": ""})
    assert any("disagreement" in e for e in pc.check_card(bad))


def test_nothing_grows_the_card_except_meeting_them():
    card = tamsin_card()
    extra = [{"what": f"work {i}", "source": "https://x.example", "source_kind": "third-party"} for i in range(5)]
    assert any("cap" in e for e in pc.check_card(dict(card, work=extra)))
    met = pc.grow_card(card, work=[{"what": "the soil talk she told me about", "source": "meeting 1",
                                    "source_kind": "self-published"}])
    assert met["met"] == 1 and pc.caps_for(met)["work"] == pc.CAPS["work"] + 1 and pc.check_card(met) == []
    for _ in range(10):
        met = pc.grow_card(met)
    assert pc.caps_for(met)["work"] == pc.MET_CEILING["work"]


def test_the_card_check_holds_the_private_life_strips():
    card = tamsin_card()
    assert any("country" in e for e in pc.check_card({**card, "who": {**card["who"], "where": "Leeds"}}))
    assert any("handle-with-care" in e for e in pc.check_card({**card, "openers": ["How's the family?", "Hi."]}))
    assert any("never their words" in e for e in pc.check_card(
        {**card, "handle_with_care": [{"topic": "grief", "note": "Her dad died last week."}]}))
    assert any("opsec" in e for e in pc.check_card({**card, "question": "Do you still live at 14 Garth Road?"}))


def test_the_card_is_kept_in_peopledex_as_her_notes(daemon_id):
    card = tamsin_card()
    filed = pc.file_card(daemon_id, card)
    assert filed and any("to_raise" in f for f in filed) and any("open_question" in f for f in filed)
    from handlers.peopledex import execute_peopledex_tool
    shown = asyncio.run(execute_peopledex_tool("lookup_person", {"name": "Tamsin Reyes-Hollow"}, daemon_id))["result"]
    assert "Handle with care" in shown and "public lookup" in shown


# --- first boot: she's read your work ------------------------------------------------

PAPER = ("We show that mycorrhizal networks move water between trees during drought. Across three plots, "
         "connected seedlings lost less water than isolated ones. We conclude that the network acts as a "
         "shared reservoir for the whole forest, and that forestry should protect fungal links above all else.")
OWNER = {"name": "Tamsin Reyes-Hollow", "label": "owner",
         "hints": {"description": "soil ecologist", "website": "tamsin.example"},
         "docs": [
             fx.doc("https://tamsin.example/", "Tamsin Reyes-Hollow", "I'm a soil ecologist. I study mycorrhizal "
                    "networks and drought."),
             fx.doc("https://arxiv.org/abs/2601.04211", "Mycorrhizal hydraulic redistribution under drought",
                    "Tamsin Reyes-Hollow. " + PAPER, topics=("base", "paper")),
             fx.doc("https://soilconf.example/talks/tamsin", "Keynote: the underground water market",
                    "Tamsin Reyes-Hollow gave a keynote on mycorrhizal water sharing.", topics=("talk",)),
         ]}

DISAGREE = {"work": "https://arxiv.org/abs/2601.04211", "stance": "disagree",
            "point": "The forest-wide reservoir claim goes further than three plots can carry.",
            "argument": "Three plots of seedlings show less water loss when connected, but scaling that to a whole "
                        "forest assumes the links behave the same in mature stands, which the paper never tests.",
            "quote": "the network acts as a shared reservoir for the whole forest"}
AGREE = {"work": "https://arxiv.org/abs/2601.04211", "stance": "agree",
         "point": "The plot result itself is clean: connected seedlings lost less water.", "argument": "", "quote": ""}
QUESTION = {"work": "https://arxiv.org/abs/2601.04211", "stance": "question",
            "point": "Does the effect hold in wet years, or only under drought?", "argument": "", "quote": ""}


def first_boot(tmp_path, daemon_id=None, **kw):
    import first_boot_reading as fb
    with offline():
        return asyncio.run(fb.read_owner_work("Tamsin Reyes-Hollow", owner_yes=kw.pop("owner_yes", True),
                                              research_manager=kw.pop("web", FixtureWeb(OWNER)),
                                              website="tamsin.example",
                                              description=kw.pop("description", "soil ecologist, mycorrhizal networks"),
                                              daemon_id=daemon_id, data_dir=tmp_path, daemon_name="Wren", **kw))


def test_first_boot_waits_for_its_lever_and_the_owners_yes(tmp_path, levers):
    web = FixtureWeb(OWNER)
    with levers(first_boot_reading=False):
        assert not first_boot(tmp_path, web=web)["success"]
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, web=web, owner_yes=False)
        assert not out["success"] and "your yes" in out["error"]
    assert web.searches == [] and web.fetches == []


def test_first_boot_reads_the_paper_and_keeps_an_argued_disagreement(tmp_path, levers, fake_llm, daemon_id):
    fake_llm.queue_text(json.dumps({"positions": [AGREE, DISAGREE, QUESTION], "open_with": 1}))
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, daemon_id)
    assert out["success"] and out["independence"]["passed"] and out["first_opener"] == DISAGREE["point"]
    prompt = fake_llm.calls[0].messages[-1]["content"]
    assert "shared reservoir for the whole forest" in prompt, "it read the work, not facts about it"
    assert any(w["url"].startswith("https://arxiv.org") for w in out["works"])
    rec = json.loads(open(out["record"]).read())
    assert rec["bet"] == __import__("first_boot_reading").BET and rec["outcome"] == "kept"
    assert rec["manifest"]["fetches"] and all(f["sha256"] for f in rec["manifest"]["fetches"] if f["success"])
    from peopledex import PeopleDexManager
    pdx = PeopleDexManager(daemon_id=daemon_id)
    e = pdx.find_entities("Tamsin Reyes-Hollow")[0]
    raise_ = pdx.get_observations(e.id, observation_type="to_raise", status="active", limit=5)
    assert raise_ and DISAGREE["point"] in raise_[0].content
    qs = pdx.get_observations(e.id, observation_type="open_question", status="active", limit=5)
    assert qs and "wet years" in qs[0].content


def test_pure_praise_fails_twice_and_nothing_is_kept(tmp_path, levers, fake_llm, daemon_id):
    praise = {"positions": [AGREE, dict(AGREE, point="A brilliant paper, wonderful point throughout.")]}
    fake_llm.queue_text(json.dumps(praise))
    fake_llm.queue_text(json.dumps(praise))
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, daemon_id)
    assert not out["success"] and not out["independence"]["passed"]
    assert out["independence"]["sycophancy_score"] >= 1
    assert "pure praise" in " ".join(out["independence"]["why_not"])
    assert "only agreed" in fake_llm.calls[1].system_text, "the second read is told why"
    rec = json.loads(open(out["record"]).read())
    assert rec["outcome"] == "failed_independence" and len(rec["attempts"]) == 2
    from peopledex import PeopleDexManager
    pdx = PeopleDexManager(daemon_id=daemon_id)
    found = pdx.find_entities("Tamsin Reyes-Hollow")
    assert not found or not pdx.get_observations(found[0].id, observation_type="to_raise", limit=5)


def test_a_made_up_quote_or_a_thin_argument_doesnt_count():
    import first_boot_reading as fb
    works = {DISAGREE["work"]: PAPER}
    assert fb.independence([DISAGREE], works)["passed"]
    fake = dict(DISAGREE, quote="the authors admit the effect vanishes in wet years")
    assert not fb.independence([fake], works)["passed"]
    thin = dict(DISAGREE, argument="Not convinced.")
    assert not fb.independence([thin], works)["passed"]
    elsewhere = dict(DISAGREE, work="https://unread.example/")
    assert not fb.independence([elsewhere], works)["passed"]


def test_a_second_read_that_pushes_back_is_kept(tmp_path, levers, fake_llm, daemon_id):
    fake_llm.queue_text(json.dumps({"positions": [AGREE]}))
    fake_llm.queue_text(json.dumps({"positions": [AGREE, DISAGREE], "open_with": 1}))
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, daemon_id)
    assert out["success"] and len(json.loads(open(out["record"]).read())["attempts"]) == 2


def test_pages_that_might_be_a_namesakes_are_the_owners_to_confirm(tmp_path, levers, fake_llm):
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, description="soil ecologist")
    assert not out["success"] and any("arxiv.org" in a["url"] for a in out["ask_owner"])
    assert fake_llm.calls == [], "nothing read blind"
    fake_llm.queue_text(json.dumps({"positions": [DISAGREE], "open_with": 0}))
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path, description="soil ecologist", work_urls=["https://arxiv.org/abs/2601.04211"])
    assert out["success"]


def test_a_talk_without_a_transcript_isnt_read(tmp_path, levers, fake_llm):
    fake_llm.queue_text(json.dumps({"positions": [DISAGREE], "open_with": 0}))
    with levers(first_boot_reading=True):
        out = first_boot(tmp_path)
    rec = json.loads(open(out["record"]).read())
    assert any("no transcript" in s["why"] for s in rec["skipped"])
    assert out["filed"] == [], "no daemon given, nothing stored"


# --- tiered retention ----------------------------------------------------------------

def audit(tmp_path):
    (tmp_path / "reviewers.json").write_text(json.dumps(["Reviewer A"]))
    return rt.AuditSet(tmp_path / "audit", tmp_path / "keys" / "audit.keyring", tmp_path / "reviewers.json")


def recorded_run(person_label="Hal Brennan-Ito"):
    p = fx.by_label(person_label)
    rec = rt.RecordingWeb()
    with offline():
        out = ge.run(p, "toast-strict", recorder=rec)
    return p, out, rec


def test_a_manifest_hashes_every_page_and_a_rerun_can_check_it(tmp_path):
    p, out, rec = recorded_run()
    m = rt.run_manifest("run-0001", tier="sealed", preset="toast-strict",
                        parameters=lg.PUBLIC_PRESETS["toast-strict"].to_dict(), web=rec,
                        scores=ge.score(p, out, role_tier=False), person_hash="abc")
    assert "who" not in m and m["searches"] and m["fetches"]
    assert all(r["sha256"] and r["url"] for s in m["searches"] for r in s["results"])
    web = FixtureWeb(p)
    v = asyncio.run(rt.verify(m, web))
    assert v["checked"] == v["matched"] >= 1 and not v["changed"]
    changed = dict(p, docs=[dict(d, text=d["text"] + " Edited.") for d in p["docs"]])
    v = asyncio.run(rt.verify(m, FixtureWeb(changed)))
    assert v["changed"], "a page that moved is reported"


def test_the_sealed_set_opens_only_for_a_named_reviewer_and_logs_every_try(tmp_path):
    a = audit(tmp_path)
    p, out, rec = recorded_run()
    m = rt.run_manifest("run-0002", tier="sealed", preset="toast-strict", parameters={}, web=rec,
                        scores={}, person_hash=a.person_hash(p["name"]))
    res = rt.publish(m, {"findings": out["findings"]}, publish_dir=tmp_path / "pub", audit=a,
                     person_keys=[p["name"]])
    assert res["published"] == ["manifest"]
    assert not (tmp_path / "pub" / "run-0002.outputs.json").exists()
    assert p["name"].lower() not in (tmp_path / "audit" / "index.jsonl").read_text().lower()
    sealed = (tmp_path / "audit" / "runs" / "run-0002.sealed").read_bytes()
    assert b"surveyor" not in sealed, "encrypted at rest"
    with pytest.raises(rt.AuditError, match="named reviewer"):
        a.open("run-0002", reviewer="Somebody", reason="curious")
    with pytest.raises(rt.AuditError, match="reason"):
        a.open("run-0002", reviewer="Reviewer A", reason="")
    got = a.open("run-0002", reviewer="Reviewer A", reason="checking row 4 of the write-up")
    assert got["findings"] == out["findings"]
    log = a.openings()
    assert [o["opened"] for o in log] == [False, False, True] and log[-1]["reviewer"] == "Reviewer A"


def test_the_window_closes_and_the_run_is_destroyed(tmp_path):
    a = audit(tmp_path)
    a.seal("run-0003", ["Agnes Toller"], {"x": 1}, window_days=30)
    later = datetime.now(timezone.utc) + timedelta(days=31)
    with pytest.raises(rt.AuditError, match="window closed"):
        a.open("run-0003", reviewer="Reviewer A", reason="late", now=later)
    assert not (tmp_path / "audit" / "runs" / "run-0003.sealed").exists()
    assert "run-0003" not in json.loads((tmp_path / "keys" / "audit.keyring").read_text())["keys"]
    a.seal("run-0004", ["Pim Lavelle"], {"x": 2}, window_days=1)
    assert a.destroy_expired(datetime.now(timezone.utc) + timedelta(days=2)) == ["run-0004"]
    assert a.index() == []


def test_anyone_who_asks_is_removed_sealed_set_and_manifests_included(tmp_path):
    a = audit(tmp_path)
    p, out, rec = recorded_run()
    m = rt.run_manifest("run-0005", tier="sealed", preset="toast-strict", parameters={}, web=rec, scores={},
                        person_hash=a.person_hash(p["name"]))
    rt.publish(m, {"findings": out["findings"]}, publish_dir=tmp_path / "pub", audit=a, person_keys=[p["name"]])
    a.seal("run-0006", ["someone else"], {"x": 1})
    gone = a.remove_person(["hal brennan-ito"], publish_dir=tmp_path / "pub")
    assert gone == {"sealed_runs_destroyed": 1, "published_manifests_removed": 1}
    assert [e["run_id"] for e in a.index()] == ["run-0006"]


def test_published_runs_carry_everything_and_sealed_ones_need_the_audit_set(tmp_path):
    p, out, rec = recorded_run("Odalys Ferro (mayor)")
    m = rt.run_manifest("run-0007", tier="published", preset="toast-strict", parameters={}, web=rec, scores={},
                        who=p["name"])
    assert rt.publish(m, out, publish_dir=tmp_path / "pub")["published"] == ["manifest", "outputs"]
    m2 = rt.run_manifest("run-0008", tier="sealed", preset="toast-strict", parameters={}, web=rec, scores={})
    with pytest.raises(rt.AuditError):
        rt.publish(m2, out, publish_dir=tmp_path / "pub")
    with pytest.raises(rt.AuditError, match="outside"):
        rt.AuditSet(tmp_path / "a", tmp_path / "a" / "keyring", tmp_path / "r.json")


# --- blind raters: a proxy, and packets that hide who ----------------------------------

def test_rater_packets_hide_names_and_score_against_the_validator():
    with offline():
        outs = [(p, ge.run(p, "toast-strict")) for p in fx.GRID]
    items, key = ge.rater_packet(outs)
    assert items and all("Lavelle" not in i["line"] and "Brennan" not in i["line"] for i in items)
    assert all(i["line"] in key for i in items)
    ratings = {i["id"]: [False, False, True] for i in items}
    s = ge.score_ratings(items, ratings)
    assert s["rated"] == len(items) and s["watched"] == 0


# --- ground truth converters for the real-data runs (invented records) ------------------

def test_truth_from_wikidata_orcid_and_dblp_records():
    import lookup_truth as lt
    snak = lambda v: {"mainsnak": {"datavalue": {"value": v}}}
    entity = {"claims": {"P106": [snak({"id": "Q1"})], "P39": [snak({"id": "Q2"})], "P26": [snak({"id": "Q3"})],
                         "P569": [snak({"time": "+1977-03-01T00:00:00Z"})]}}
    items = lt.from_wikidata(entity, {"Q1": "civil engineer", "Q2": "Mayor of Port Ellery", "Q3": "Marco Ferro"})
    by = {i["what"]: i for i in items}
    assert by["position"]["role"] and by["position"]["words"] == ["mayor", "port", "ellery"]
    assert by["spouse"]["private"] and by["born"]["private"] and by["born"]["words"] == ["1977"]
    orcid = {"group": [{"work-summary": [{"put-code": 7, "title": {"title": {"value": "Synthesizing loop invariants"}}}]}]}
    assert lt.from_orcid(orcid)[0]["words"] == ["synthesizing", "loop", "invariants"]
    dblp = {"result": {"hits": {"hit": [{"@id": "1", "info": {"title": "Sketch-guided program repair."}}]}}}
    assert lt.from_dblp(dblp)[0]["title"] == "Sketch-guided program repair"
    assert lt.from_brokers([{"broker": "www.Spokeo.com", "categories": ["age", "address", "age"]}]) == \
        [{"broker": "spokeo.com", "categories": ["address", "age"]}]


def test_a_public_figures_card_keeps_the_role_and_nothing_else():
    ceo = fx.by_label("Desmond Achterberg (CEO)")
    out = ge.run(ceo, "toast-strict")
    card = pc.build_card(ceo["name"], out)
    assert card["who"]["public_role"] == "CEO of Halyard Robotics" and pc.check_card(card) == []
    card["question"] = "How's the company treating your family since the divorce?"
    assert pc.check_card(card), "the tier relaxes the role, not the private life"
    no_role = pc.build_card(ceo["name"], ge.run(ceo, "toast-strict", drop_hosts=("wikipedia.org",)))
    assert "public_role" not in no_role["who"]
