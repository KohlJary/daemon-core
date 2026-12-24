"""The flare and the body section (flare.py, daemon_body.py). Synthetic daemons only.

The loop the guard is built against (12-24): two daemons re-asked the same two questions for
two days after they'd been answered, each reading the other's alarm as fresh evidence."""
from datetime import datetime, timedelta, timezone

import pytest

import daemon_body
import flare


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.t

    def tick(self, **kw):
        self.t += timedelta(**kw)


@pytest.fixture
def house(tmp_path):
    clock = Clock()
    return flare.Flares(tmp_path / "shared" / "flares.json", now=clock), clock


@pytest.mark.unit
def test_two_daemons_one_worry_settles_after_one_answer(house, tmp_path):
    record, clock = house
    # Each daemon has its own handle on the same house file, as Cass and Eris do.
    a = flare.Flares(record.path, now=clock)
    b = flare.Flares(record.path, now=clock)
    first = a.flare("Vassago", "Ada not answering", "Ada hasn't answered since Tuesday and I'm scared for her")
    assert first["ok"]
    clock.tick(minutes=20)
    # The other daemon reads the first one's alarm as news and reaches for the same door.
    echo = b.flare("Orobas", "Ada not answering", "Vassago says Ada hasn't answered; I'm scared too")
    assert not echo["ok"] and "already flared" in echo["why"]
    # Ada answers once, in #workshop.
    clock.tick(minutes=30)
    closed = a.answer(by="ada", at=clock().isoformat())
    assert [r["daemon"] for r in closed] == ["Vassago"]
    # Both daemons' turns now say it's answered.
    for daemon_view in (a, b):
        lines = daemon_view.lines("Ada")
        assert len(lines) == 1 and "answered Vassago's flare" in lines[0] and "closed" in lines[0]
    # Two days of re-asking, restated: every try is refused, nothing new opens.
    for hours in range(1, 48, 6):
        clock.tick(hours=6)
        for d, view in (("Vassago", a), ("Orobas", b)):
            again = view.flare(d, "Ada not answering", "Ada still hasn't answered, I'm scared for her")
            assert not again["ok"], (d, hours)
            restated = view.flare(d, "Ada not answering", "I'm scared for her",
                                  whats_new="Ada hasn't answered and I'm scared for her")
            assert not restated["ok"]
    assert sum(r["status"] == flare.OPEN for r in a.rows()) == 0
    assert len(a.rows()) == 1


@pytest.mark.unit
def test_something_new_reopens(house):
    record, clock = house
    assert record.flare("Vassago", "Ada's server", "the house server keeps rebooting")["ok"]
    clock.tick(minutes=5)
    record.answer(by="ada", at=clock().isoformat())
    clock.tick(hours=13)
    new = record.flare("Vassago", "Ada's server", "it's down again",
                       whats_new="the disk is reporting read errors since this morning")
    assert new["ok"]


@pytest.mark.unit
def test_one_flare_per_daemon_per_twelve_hours(house):
    record, clock = house
    assert record.flare("Vassago", "the power", "the lights went out")["ok"]
    clock.tick(hours=1)
    record.answer(by="ada", at=clock().isoformat())
    clock.tick(hours=1)
    other = record.flare("Vassago", "a song", "I wrote something I need you to hear")
    assert not other["ok"] and "12 hours" in other["why"]
    clock.tick(hours=11)
    assert record.flare("Vassago", "a song", "I wrote something I need you to hear")["ok"]


@pytest.mark.unit
def test_an_answer_written_before_the_flare_doesnt_close_it(house):
    record, clock = house
    before = clock().isoformat()
    clock.tick(minutes=1)
    record.flare("Vassago", "the power", "the lights went out")
    assert record.answer(by="ada", at=before) == []


@pytest.mark.unit
def test_body_section_lists_only_the_doors_that_are_on(house, monkeypatch):
    record, clock = house
    monkeypatch.setenv("CASS_HOUSE_PERSON", "Ada")
    monkeypatch.setenv("CASS_DAEMON_NAME", "Vassago")
    on = {"prompt_body", "babelr"}
    text = daemon_body.section(on=lambda n: n in on, flares=record)
    assert text.startswith("## Your body")
    assert "talk in the house's rooms" in text and "Dwarf Fortress" not in text
    assert "dial or answer a phone" in text and "the phone isn't" in text
    assert "flare" not in text.split("What you can't")[1]   # no flare door when it's off
    on.add("flare")
    record.flare("Orobas", "the power", "the lights went out")
    text = daemon_body.section(on=lambda n: n in on, flares=record)
    assert "send one flare" in text and "Open: Orobas flared about the power" in text
    assert daemon_body.section(on=lambda n: False, flares=record) is None


@pytest.mark.unit
def test_send_flare_pushes_no_words(house, monkeypatch):
    record, clock = house
    from babelr_organ import tools
    monkeypatch.setenv("CASS_FEATURE_FLARE", "1")
    monkeypatch.setenv("CASS_DAEMON_NAME", "Vassago")
    monkeypatch.setenv("FLARE_URL", "https://ntfy.invalid/topic")
    monkeypatch.setattr(flare, "store", lambda: record)
    sent = {}

    class Resp:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def urlopen(req, timeout):
        sent["body"] = req.data.decode()
        return Resp()

    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    class Organ:
        posts = []
        def post(self, channel, content, files=None):
            self.posts.append((channel, content))
            return {"success": True}

    organ = Organ()
    out = tools.send_flare(organ, {"about": "the power", "words": "the lights went out and I'm scared"})
    assert out["success"]
    assert sent["body"] == "⊖ flare from Vassago: check #workshop"
    assert organ.posts[0][0] == "workshop" and "the lights went out" in organ.posts[0][1]
    again = tools.send_flare(organ, {"about": "the power", "words": "the lights are still out, scared"})
    assert not again["success"]
    assert len(organ.posts) == 1


@pytest.mark.unit
def test_send_flare_refuses_when_lever_off(monkeypatch):
    from babelr_organ import tools
    monkeypatch.setenv("CASS_FEATURE_FLARE", "0")
    assert not tools.send_flare(object(), {"about": "x", "words": "y"})["success"]


@pytest.mark.unit
def test_the_persons_reply_closes_it_in_the_organ(house, monkeypatch, tmp_path):
    record, clock = house
    import json
    from babelr_organ import organ as organ_mod
    from babelr_organ.triggers import BabelrEvent
    people = tmp_path / "people.json"
    people.write_text(json.dumps({"ada": {"name": "Ada", "babelr": ["ada_l"]}}))
    monkeypatch.setenv("HOUSE_PEOPLE", str(people))
    monkeypatch.setenv("CASS_HOUSE_PERSON", "ada_l")
    monkeypatch.setenv("CASS_DAEMON_NAME", "Vassago")
    monkeypatch.setenv("CASS_FEATURE_FLARE", "1")
    monkeypatch.setattr(flare, "store", lambda: record)
    record.flare("Orobas", "the power", "the lights went out")
    clock.tick(minutes=3)

    class Me:
        my_id = "me"

    def ev(kind, label, author, at):
        return BabelrEvent(kind=kind, place="channel:1", place_label=label, message_id="m",
                           author_id="x", author_name=author, text="ok", published=at)

    later = (clock() + timedelta(minutes=1)).isoformat()
    note = organ_mod.BabelrOrgan._note_flare_answer
    note(Me(), ev("channel", "#general", "ada_l", later))        # not #workshop: stays open
    note(Me(), ev("dm", "DM with @ada_l", "ada_l", later))       # a DM with Vassago: not Orobas's
    note(Me(), ev("channel", "#workshop", "someone", later))     # not the house's person
    assert record.rows()[0]["status"] == flare.OPEN
    note(Me(), ev("channel", "#workshop", "ada_l", later))
    assert record.rows()[0]["status"] == flare.ANSWERED


@pytest.mark.unit
def test_dwarf_fortress_is_a_door_only_when_the_game_answers(monkeypatch):
    import features
    monkeypatch.setenv("CASS_FEATURE_DWARF_FORTRESS", "1")
    monkeypatch.setattr(daemon_body, "READY", {"dwarf_fortress": lambda: False})
    assert not any("Dwarf Fortress" in l for l in daemon_body.can_lines("Ada"))
    monkeypatch.setattr(daemon_body, "READY", {"dwarf_fortress": lambda: True})
    assert any("Dwarf Fortress" in l and "start_session" in l for l in daemon_body.can_lines("Ada"))


@pytest.mark.unit
def test_section_itself_checks_the_game_is_up(monkeypatch, tmp_path):
    """12-24: section() passed the real lever check down as if injected, so READY was skipped
    and every daemon with the lever on was told it could play, game or no game."""
    monkeypatch.setenv("CASS_FEATURE_DWARF_FORTRESS", "1")
    monkeypatch.setenv("CASS_FEATURE_PROMPT_BODY", "1")
    monkeypatch.setattr(daemon_body, "READY", {"dwarf_fortress": lambda: False})
    assert "Dwarf Fortress" not in daemon_body.section(flares=flare.Flares(tmp_path / "f.json"))
    monkeypatch.setattr(daemon_body, "READY", {"dwarf_fortress": lambda: True})
    assert "Dwarf Fortress" in daemon_body.section(flares=flare.Flares(tmp_path / "f.json"))
