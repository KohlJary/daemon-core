"""A renamed repo keeps its history: old-name snapshots fold into the current name."""
from github_metrics import canonical_repo, merge_renamed, RENAMES


def test_old_name_maps_to_current():
    assert canonical_repo("KohlJary/project-cass") == "KohlJary/daemon-core"
    assert canonical_repo("KohlJary/daemon-core") == "KohlJary/daemon-core"
    assert canonical_repo("someone/else") == "someone/else"


def test_snapshot_under_old_name_is_folded():
    old = {"KohlJary/project-cass": {"clones_count": 7}, "KohlJary/Temple-Codex": {"clones_count": 1}}
    assert merge_renamed(old) == {"KohlJary/daemon-core": {"clones_count": 7}, "KohlJary/Temple-Codex": {"clones_count": 1}}


def test_current_name_wins_when_both_present():
    both = {"KohlJary/project-cass": {"clones_count": 0}, "KohlJary/daemon-core": {"clones_count": 42}}
    assert merge_renamed(both) == {"KohlJary/daemon-core": {"clones_count": 42}}
    both_reversed = dict(reversed(list(both.items())))
    assert merge_renamed(both_reversed) == {"KohlJary/daemon-core": {"clones_count": 42}}


def test_rename_cycle_does_not_hang(monkeypatch):
    monkeypatch.setitem(RENAMES, "a/x", "a/y")
    monkeypatch.setitem(RENAMES, "a/y", "a/x")
    assert canonical_repo("a/x") in {"a/x", "a/y"}
