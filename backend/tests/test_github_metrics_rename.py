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


def test_all_time_stats_take_the_latest_snapshot_of_a_day(monkeypatch):
    """An early snapshot can hold a partial day; the finalized count must win."""
    import contextlib, json
    import github_metrics as gm

    early = {"KohlJary/project-cass": {"clones_daily": [{"timestamp": "2026-01-01T00:00:00Z", "count": 3, "uniques": 1}]}}
    late = {"KohlJary/daemon-core": {"clones_daily": [{"timestamp": "2026-01-01T00:00:00Z", "count": 54, "uniques": 2}]}}

    class Cur:
        def fetchall(self):
            return [("2026-01-01", json.dumps(early)), ("2026-01-02", json.dumps(late))]

    class Conn:
        def execute(self, *a):
            return Cur()

    @contextlib.contextmanager
    def fake_db():
        yield Conn()

    import database
    monkeypatch.setattr(database, "get_db", fake_db)
    monkeypatch.setattr(database, "json_deserialize", json.loads)
    m = gm.GitHubMetricsManager.__new__(gm.GitHubMetricsManager)
    m._daemon_id = "d"
    monkeypatch.setattr(m, "get_current_metrics", lambda: {"repos": {"KohlJary/daemon-core": {}}})
    stats = m.get_all_time_repo_stats()
    assert stats["KohlJary/daemon-core"]["clones_count"] == 54
    assert stats["KohlJary/daemon-core"]["clones_uniques"] == 2
