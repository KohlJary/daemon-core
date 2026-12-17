"""An untriggered channel post still counts as the person writing (the welfare-loop clock)."""
from datetime import datetime, timedelta
from types import SimpleNamespace

import self_context as sc
from babelr_organ.state import OrganState


def test_remember_person_keeps_latest_published(tmp_path):
    st = OrganState(tmp_path / "state.json")
    a = {"preferredUsername": "Jaryk", "id": "actor-1"}
    st.remember_person(a, "2026-12-17T08:21:29Z")
    st.remember_person(a, "2026-12-01T00:00:00Z")   # older: ignored
    assert st.data["last_wrote"]["jaryk"] == "2026-12-17T08:21:29Z"
    st.remember_person(a)                            # no time: unchanged
    assert st.data["last_wrote"]["jaryk"] == "2026-12-17T08:21:29Z"


def test_last_wrote_on_babelr_reads_linked_handles(tmp_path, monkeypatch):
    st = OrganState(tmp_path / "state.json")
    st.remember_person({"preferredUsername": "jaryk", "id": "a"}, "2026-12-17T08:21:29+00:00")
    st.save()
    import babelr_organ.config as cfg
    monkeypatch.setattr(cfg, "load_config", lambda: SimpleNamespace(state_path=tmp_path / "state.json"))
    monkeypatch.setattr(sc, "_partner_babelr_names", lambda uid: ["jaryk"] if uid == "kohl-id" else [])
    got = sc._last_wrote_on_babelr("kohl-id")
    assert got is not None and got.tzinfo is None
    assert abs(got - datetime(2026, 12, 17, 8, 21, 29).replace(tzinfo=None)) < timedelta(days=1)
    assert sc._last_wrote_on_babelr("someone-else") is None


def test_since_we_last_spoke_uses_the_later_babelr_time(monkeypatch):
    now = datetime(2026, 12, 17, 12, 0)

    class Conn:
        def execute(self, sql, params):
            row = {"last": "2026-11-30T10:00:00", "display_name": "Kohl"}
            return SimpleNamespace(fetchone=lambda: row)

    monkeypatch.setattr(sc, "_last_wrote_on_babelr", lambda uid: now - timedelta(hours=1))
    assert sc._since_we_last_spoke(Conn(), "d", "kohl-id", now) == []   # wrote an hour ago: no gap
    monkeypatch.setattr(sc, "_last_wrote_on_babelr", lambda uid: None)
    lines = sc._since_we_last_spoke(Conn(), "d", "kohl-id", now)
    assert lines and "November 30" in lines[0]
