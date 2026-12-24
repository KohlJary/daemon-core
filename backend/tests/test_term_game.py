"""term_game: a game in a pty, read at the player's resolution, changes narrated."""
import shutil
import sys
from pathlib import Path

import pytest

from term_game import nethack
from term_game.pty import PtyGame
from term_game.senses import Situation, Thing, changes

FAKE = Path(__file__).resolve().parents[1] / "term_game" / "fake_game.py"


@pytest.fixture
def game():
    g = PtyGame([sys.executable, str(FAKE)])
    g.pump(3.0)
    yield g
    g.close()


def test_the_screen_comes_through_the_pty(game):
    s = nethack.parse(game.screen())
    assert s.vitals == {"hp": 20, "hp_max": 20, "pw": 4, "pw_max": 4}
    assert s.where == {"level": 1}
    assert s.me == (6, 6)
    assert s.messages == ["Welcome to the fake dungeon."]


def test_a_monster_out_of_view_never_appears(game):
    """The troll is in the game from the start, 8 squares away, and not drawn: the
    situation, its narrative and the screen text must not know about it."""
    s = nethack.parse(game.screen())
    assert s.monsters == []
    assert "comes into view" not in changes(None, s).narrative
    for _ in range(2):  # still 6 squares away
        s = nethack.parse(game.send("l"))
        assert s.monsters == []


def test_it_comes_into_view_as_a_decision_point(game):
    prev = nethack.parse(game.screen())
    for _ in range(3):
        cur = nethack.parse(game.send("l"))
        d = changes(prev, cur)
        prev = cur
    assert d.triggers == ["monster:T"]
    assert d.narrative == "A T comes into view, east, 5 squares away."


def test_hp_status_and_salience_order(game):
    prev = nethack.parse(game.screen())
    for _ in range(3):
        prev = nethack.parse(game.send("l"))
    cur = nethack.parse(game.send("s"))
    d = changes(prev, cur)
    assert d.triggers == []  # 17 of 20 crosses no line
    assert d.narrative == 'You lose 3 HP. Your HP is 17 of 20. The game says: "The troll hits!"'
    for _ in range(2):
        prev, cur = cur, nethack.parse(game.send("s"))
    d = changes(prev, cur)  # 11 -> ... 
    cur2 = nethack.parse(game.send("s"))  # 8 of 20: below half, and Hungry
    d = changes(cur, cur2)
    assert d.triggers == ["hp_below:50", "status+:Hungry"]
    assert d.narrative.startswith("You lose 3 HP. Your HP is 8 of 20. You are hungry.")


def test_past_deaths_tint_what_she_sees():
    me = Situation(me=(5, 5))
    cur = Situation(me=(5, 5), monsters=[Thing("T", 6, 5)])
    d = changes(me, cur, feared=("T",))
    assert d.narrative == "A T comes into view, right next to you. You've died to a t before."


def test_the_game_ending_is_seen(game):
    s = nethack.parse(game.send("q"))
    assert s.ended
    assert changes(None, s).triggers == ["ended"]


def test_a_menu_letter_is_not_a_monster():
    lines = [""] * 24
    lines[0] = "What do you want to eat? [fg or ?*]"
    lines[23] = "Dlvl:2 $:5 HP:9(12) Pw:1(1) AC:7"
    s = nethack.parse(nethack.Screen(lines, (0, 0)))
    assert s.prompt == "What do you want to eat? [fg or ?*]"
    assert s.where == {"level": 2} and s.vitals["hp"] == 9


@pytest.mark.skipif(not Path(nethack.BINARY).exists(), reason="NetHack not installed")
def test_real_nethack_in_a_private_playground(tmp_path):
    """The installed NetHack 3.6.7 honours -d: it runs in our own playground copy,
    and the parser reads its real status line."""
    g = nethack.launch(tmp_path / "play", "Scratchtester")
    try:
        g.pump(5.0)
        assert "Shall I pick" in g.screen().text()
        g.send("y", timeout=3.0)
        intro = nethack.parse(g.screen())
        assert intro.prompt and intro.monsters == []  # the intro page is not monsters
        for _ in range(8):  # the intro's --More-- pages
            if not nethack.parse(g.screen()).prompt:
                break
            g.send("\r", timeout=2.0)
        s = nethack.parse(g.screen())
        assert s.vitals.get("hp", 0) > 0 and s.where.get("level") == 1
        assert s.me is not None
        names = {p.name for p in (tmp_path / "play").iterdir()}
        assert any("lock" in n for n in names), names  # its lock file is in our playground
    finally:
        g.close()


def test_a_page_without_the_status_line_is_not_a_map():
    """The real 3.6.7 opening page (2026-12-24 smoke run): its letters were read as monsters."""
    from term_game.pty import Screen
    lines = [""] * 24
    lines[1] = "NetHack, Copyright 1985-2023"
    lines[7] = "Shall I pick character's race, role, gender and alignment for you? [ynaq]"
    s = nethack.parse(Screen(lines, (75, 7)))
    assert s.monsters == []
    assert s.prompt.endswith("for you? [ynaq]")
    assert changes(None, s).triggers == ["prompt"]
