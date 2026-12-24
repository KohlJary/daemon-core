"""The STOP file is read as it is now, even when two writes share one mtime.

stopped_names cached the parsed names by the file's mtime. Filesystems with a
coarse timestamp (and fast successive writes) give two writes the same mtime,
so `stop journal` followed by `stop` (all) kept serving ["journal"], and
autonomous work that `all` should stop kept running."""
import os

import pytest

import autonomy


FIXED = 1_790_000_000.0


class FrozenStat:
    """A stat result for the STOP file whose times never change between writes."""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        if name in ("st_mtime", "st_mtime_ns", "st_ctime", "st_ctime_ns"):
            return FIXED if name in ("st_mtime", "st_ctime") else int(FIXED * 1e9)
        return getattr(self._real, name)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(autonomy, "_dir", lambda: tmp_path / "autonomy")
    monkeypatch.delenv("AUTONOMY_CALLS_PER_HOUR", raising=False)
    autonomy._calls.clear()
    autonomy._stop_cache.update(mtime=None, path=None, names=frozenset())
    real_stat = type(tmp_path).stat

    def coarse_stat(self, *a, **kw):
        st = real_stat(self, *a, **kw)
        return FrozenStat(st) if self.name == "STOP" else st

    monkeypatch.setattr(type(tmp_path), "stat", coarse_stat)
    yield tmp_path / "autonomy"
    autonomy._calls.clear()


def test_stop_all_after_stopping_one_piece_stops_everything(home):
    autonomy.main(["stop", "journal"])
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x") is None
    autonomy.main(["stop"])
    assert (home / "STOP").read_text().split() == ["all", "journal"]
    assert autonomy.stopped_names() == frozenset({"all", "journal"})
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x"), "all is in STOP, so thymos must be stopped"
    assert autonomy.status(0)["all_stopped"] is True


def test_going_again_after_stop_all_is_seen_at_once(home):
    autonomy.main(["stop"])
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x")
    autonomy.main(["go"])
    autonomy.main(["stop", "journal"])
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x") is None


def test_a_person_editing_the_file_by_hand_is_seen(home):
    home.mkdir(parents=True, exist_ok=True)
    (home / "STOP").write_text("journal\n")
    assert autonomy.stopped_names() == frozenset({"journal"})
    (home / "STOP").write_text("all\n")
    assert autonomy.stopped_names() == frozenset({"all"})
