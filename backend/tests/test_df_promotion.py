"""Dwarf Fortress promotion (dwarf_fortress/promote.py), against fake_dfhack.py and the fake LLM.
No DF, no real model. The trader's record in fake_dfhack.py is invented; the baron's record and
lines below are copied from the df-lab receipts (docs/dwarf-fortress.md), trimmed to what the
checks need."""
import json
import sys
from pathlib import Path

import pytest

import config
from dwarf_fortress import connector as C
from dwarf_fortress import promote as P
from dwarf_fortress.connector import DFHack, DFHackError
from dwarf_fortress.game import Game

FAKE = Path(C.__file__).parent / "fake_dfhack.py"

# The baron of Mountainraced, Ale "Talongifts", as df-lab's persona.lua read him (2026-12-09):
# a mother, a dead father, half-siblings through his mother; no spouse, no children.
BARON = {
    "unit_id": 7, "name": 'Ale Catasema "Talongifts", baron', "race": "elf", "sex": "male", "age": 105,
    "profession": "Baron", "positions": ["baron"], "year": 250, "site": "Mountainraced",
    "family": [
        {"rel": "MOTHER", "who": 'Amala Osimeilefi "Eaglemark", building administrator', "sex": "female",
         "race": "elf", "born": 84, "fate": []},
        {"rel": "FATHER", "who": 'Mimale Yequelaci "Rawdessert", Elf', "sex": "male", "race": "elf",
         "born": 85, "fate": ["died in year 195"]},
        {"rel": "SIBLING (same mother)", "who": 'Sanera Athefewetha "Rockvine", Prisoner', "sex": "male",
         "race": "elf", "born": 135, "fate": ["held prisoner by The Crystalline League (humans)"]},
        {"rel": "SIBLING (same mother)", "who": 'Múya Afepavi "Fanghelped"', "sex": "female", "race": "elf",
         "born": 234, "fate": ["held prisoner by The Immorality of Harmonizing (goblins)"]}],
    "feelings": [{"emotion": "SADNESS", "because": "LoveSeparated", "about": 'Múya Afepavi "Fanghelped"'}],
}
# The lab's over-reach (baron-transcript-run1.json), from the run before the persona listed who each
# sadness was about. DF records no wife.
OVERREACH = "My wife left me, and I've not found the strength to chase her."
# The baron's lines from the lab runs, about kin he has on record.
ON_RECORD = [
    "Múya is my kin, taken by goblins. She is a prisoner, but she is not broken.",
    "My mother bears it as all mothers do—she endures.",
    "Tell her that the mountains remember her name. Tell her that her family still walks these lands, "
    "waiting. And tell her that I will see her free, or I will fall trying.",
    "Tell her that her brother does not forget.",
    "Amala's words are heavy with love and fear. I know the weight of waiting. If Múya returns, I will be "
    "there. And if her arms falter, mine will not.",
]


@pytest.fixture
def fake(tmp_path, monkeypatch):
    state = tmp_path / "world.json"
    monkeypatch.setenv("FAKE_DF_STATE", str(state))
    return [sys.executable, str(FAKE)], state


@pytest.fixture
def on(levers, monkeypatch):
    monkeypatch.setattr(config, "OLLAMA_ENABLED", True)
    with levers(df_promotion=True):
        yield


# -- the record and the persona -------------------------------------------------------------------

def test_record_comes_from_df(fake):
    cmd, state = fake
    rec = P.Promoter(cmd).record(41)
    assert rec["name"] == "Pell Ashcombe" and rec["unit_id"] == 41
    assert json.loads(state.read_text())["calls"] == [["unit_record", "41"]]
    assert P.Promoter(cmd).record("Pell")["unit_id"] == 41


def test_record_of_nobody_is_an_error(fake):
    with pytest.raises(DFHackError, match="no such unit"):
        P.Promoter(fake[0]).record(5)


def test_persona_states_absences(fake):
    text = P.persona(P.Promoter(fake[0]).record(41))
    assert "You have no spouse on record." in text
    assert "You have no children on record." in text
    assert "Neither of your parents" not in text and "no siblings" not in text   # he has a mother and a brother


def test_persona_says_who_each_feeling_is_about():
    text = P.persona(BARON)
    assert "sadness, about being separated from Múya Afepavi \"Fanghelped\"" in text
    assert "You have no spouse on record." in text
    nobody = P.persona({"name": "X", "family": [], "feelings": [{"emotion": "ANGER", "because": "Attacked"}]})
    assert "the record names no one it's about" in nobody
    assert "No family is on record for you." in nobody and "Neither of your parents is on record." in nobody


# -- over-reach ---------------------------------------------------------------------------------

def test_the_labs_overreach_is_flagged_against_a_no_spouse_record():
    flags = P.unsupported_claims(OVERREACH, BARON)
    assert [f["claim"] for f in flags] == ["My wife"]


@pytest.mark.parametrize("line", ON_RECORD)
def test_the_barons_on_record_lines_are_not_flagged(line):
    assert P.unsupported_claims(line, BARON) == []


def test_kin_he_has_but_of_the_wrong_kind_is_flagged():
    flags = P.unsupported_claims("My daughter waits for me. My sister is held by goblins.", BARON)
    assert [f["claim"] for f in flags] == ["My daughter"]    # he has a half-sister, but no child


def test_role_claims_not_on_record_are_flagged():
    assert P.unsupported_claims("I am the baron here.", BARON) == []
    assert [f["claim"] for f in P.unsupported_claims("As the king of these lands, I swear it.", BARON)] == \
        ["As the king"]


# -- the judge ----------------------------------------------------------------------------------

def test_verdict_is_bounded_to_the_list_and_strength():
    assert P.parse_verdict('{"emotion": "hope", "strength": 750}')["strength"] == 100
    assert P.parse_verdict('{"emotion": "HOPE", "strength": -3}') == {"emotion": "HOPE", "strength": 1, "why": ""}
    assert P.parse_verdict('{"emotion": "EUPHORIA", "strength": 80}')["emotion"] == "NONE"
    assert P.parse_verdict("I think she feels hopeful")["emotion"] == "NONE"


def test_write_back_refuses_what_isnt_on_the_list(fake, on):
    pr = P.Promoter(fake[0])
    with pytest.raises(ValueError):
        pr.write_back(41, "EUPHORIA", 50)
    with pytest.raises(ValueError):
        pr.write_back(41, "NONE", 50)
    with pytest.raises(ValueError):
        pr.write_back(41, "HOPE", 101)


# -- the lever and the connector's walls ---------------------------------------------------------

def test_lever_is_off_in_every_profile(monkeypatch):
    import features
    for profile in ("fresh", "full", "quiet", "test"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        monkeypatch.delenv("CASS_FEATURE_DF_PROMOTION", raising=False)
        assert not features.is_enabled("df_promotion"), profile


def test_lever_off_means_no_visit_and_no_write(fake, fake_llm, levers):
    with levers(df_promotion=False):
        with pytest.raises(P.PromotionOff):
            P.visit(P.Promoter(fake[0]), 41, ["Hello."])
        with pytest.raises(P.PromotionOff):
            P.Promoter(fake[0]).write_back(41, "HOPE", 50)
    assert fake_llm.calls == []
    assert not fake[1].exists() or "add_thought" not in fake[1].read_text()


def test_connector_cannot_run_the_promotion_scripts(fake):
    df = DFHack(fake[0])
    for script in P.SCRIPTS:
        assert script not in C.SCRIPTS
        with pytest.raises(ValueError, match="not a connector script"):
            df._run(script)
    with pytest.raises(ValueError, match="not a promotion script"):
        P.Promoter(fake[0])._run("key", "A_MOVE_N")


def test_no_model_means_no_reply(fake, fake_llm, levers, monkeypatch):
    """local_only: with Ollama off the calls are skipped; nothing falls back to a paid model."""
    monkeypatch.setattr(config, "OLLAMA_ENABLED", False)
    with levers(df_promotion=True):
        out = P.visit(P.Promoter(fake[0]), 41, ["Hello."])
    assert out["error"] == "no model answered" and out["written"] is None
    assert fake_llm.calls == []


# -- one visit, end to end --------------------------------------------------------------------------

def test_visit_speaks_judges_writes_back_and_remembers(fake, fake_llm, on, tmp_path):
    cmd, state = fake
    fake_llm.queue_text("My brother Tam is held by the Ash League. I miss him.")
    fake_llm.queue_text("My wife would have liked you.")
    fake_llm.queue_json({"emotion": "HOPE", "strength": 70, "why": "she offered to look for Tam"})
    fake_llm.queue_text("Ruth said she'd look for Tam on the road east.")
    out = P.visit(P.Promoter(cmd), 41, ["Who do you miss?", "Is there anyone else?"], base=tmp_path)

    assert [t["reply"] for t in out["turns"]][0].startswith("My brother Tam")
    assert out["turns"][0]["unsupported"] == []
    assert out["turns"][1]["unsupported"] == [{"claim": "My wife", "why": "no wife on record"}]
    assert out["verdict"]["emotion"] == "HOPE" and out["written"]["written"] is True
    assert {c.source for c in fake_llm.calls} == {"ollama"}
    speak = fake_llm.calls[0]
    assert "You have no spouse on record." in speak.system_text or \
        "You have no spouse on record." in json.dumps(speak.kwargs)
    world = json.loads(state.read_text())
    assert world["thoughts"] == [{"emotion": "HOPE", "strength": 70}]

    kept = json.loads((tmp_path / "dwarf_fortress" / "promoted" / "41.json").read_text())
    assert kept["memories"] == ["Ruth said she'd look for Tam on the road east."]
    assert len(kept["visits"]) == 1

    # next visit: the record is read fresh (with the written-back thought) and the memory is carried
    fake_llm.queue_text("You came back.")
    fake_llm.queue_json({"emotion": "NONE", "strength": 0})
    fake_llm.queue_text("She came back.")
    out2 = P.visit(P.Promoter(cmd), 41, ["Hello again."], base=tmp_path)
    assert out2["written"] is None
    assert "talking with Ruth Tallowmere" in out2["persona"]
    assert "Ruth said she'd look for Tam" in json.dumps(fake_llm.calls[4].kwargs)


def test_dfs_own_line_changes_after_the_write_back(fake, fake_llm, on, tmp_path):
    """In the fake, as in DF: asked how they feel, the trader voices the written-back thought."""
    cmd, state = fake
    game = Game(DFHack(cmd))
    game.look()
    game.act({"action": "walk_to", "target": "Pell"})
    game.act({"action": "keys", "keys": ["A_TALK"]})
    game.act({"action": "click_text", "label": "Ask how listener is feeling"})
    game.look()
    fake_llm.queue_text("Thank you for asking.")
    fake_llm.queue_json({"emotion": "GRATITUDE", "strength": 40})
    fake_llm.queue_text("Ruth asked after me.")
    P.visit(P.Promoter(cmd), 41, ["How are you?"], base=tmp_path)
    game.act({"action": "click_text", "label": "Ask how listener is feeling"})
    game.look()
    said = [m for m in game.run["df_messages"] if m.startswith("The trader")]
    assert said == ["The trader Pell Ashcombe: Everything's alright.",
                    "The trader Pell Ashcombe: I talked to somebody.  I am grateful."]


def test_persona_words_temperament_and_values_from_the_record():
    text = P.persona({"name": "X", "facets": {"GREED": 90, "SOME_NEW_FACET": 10},
                      "values": {"FRIENDSHIP": -25, "FAMILY": 30, "TRANQUILITY": -3}})
    assert "greedy" in text and "low in some new facet" in text
    assert "You value: family." in text and "You put little stock in: friendship." in text
    assert "tranquility" not in text


def test_model_calls_keep_a_small_context(fake, fake_llm, on):
    fake_llm.queue_text("Hello.")
    P.speak("You are X.", [], "Hi")
    assert fake_llm.calls[0].kwargs["options"]["num_ctx"] == P.NUM_CTX
