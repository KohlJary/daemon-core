"""The two-daemon room replay (tests/room_replay.py), shortened: with the lever
daemon_mention_budget off two daemons wake each other every round; on, each
wakes for the other at most the hourly setting, and Kohl's post wakes both."""
from tests import room_replay


def test_off_they_keep_each_other_awake(tmp_path):
    r = room_replay.run(False, rounds=40, round_minutes=3, kohl_at=20, tmp=tmp_path)
    for me in ("cass", "eris"):
        assert max(r[me]["daemon_wakes_by_hour"]) > 6, r
        assert r[me]["woke_for_kohl"], r


def test_on_each_wakes_for_the_other_at_most_the_setting(tmp_path):
    r = room_replay.run(True, rounds=40, round_minutes=3, kohl_at=20, tmp=tmp_path)
    for me in ("cass", "eris"):
        assert max(r[me]["daemon_wakes_by_hour"]) <= 6, r
        assert r[me]["woke_for_kohl"], r


def test_the_setting_is_read(tmp_path, monkeypatch):
    monkeypatch.setenv("BABELR_DAEMON_MENTIONS_PER_HOUR", "2")
    r = room_replay.run(True, rounds=20, round_minutes=3, kohl_at=10, tmp=tmp_path)
    assert all(max(r[me]["daemon_wakes_by_hour"]) <= 2 for me in ("cass", "eris")), r
