"""A record of each turn (plan "Babelr as the daemon frontend", dd9897e5):
Thymos before and after, what her tags did, the self-model tools she called.
A log only, behind a lever that's off in every profile. Synthetic data only."""
from datetime import datetime
from types import SimpleNamespace

import pytest

import turn_record as tr


class Runner:
    def __init__(self, valence):
        self.valence = valence

    def get_current_state(self):
        return {"affect": {"curiosity": 0.5}, "valence": self.valence, "arousal": 0.3, "overall_health": 0.8,
                "needs": {"autonomy": {"name": "autonomy", "current": 0.4, "urgency_score": 0.1}},
                "felt_state": {"summary": "steady, a little curious", "overall_tone": "balanced"}}


def test_off_by_default_in_every_profile(monkeypatch):
    import features
    for profile in ("fresh", "full", "quiet", "test"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        monkeypatch.delenv("CASS_FEATURE_TURN_RECORD", raising=False)
        assert features.is_enabled("turn_record") is False, profile


def test_lever_off_writes_nothing(tmp_path, levers):
    with levers(turn_record=False):
        assert tr.record_turn(daemon_id="d", conversation_id="c", channel="websocket", thymos_before=None,
                              thymos_after=None, extracted={}, data_dir=tmp_path) is None
    assert not (tmp_path / "turn_records").exists()


def test_a_turn_is_recorded_and_read_back_newest_first(tmp_path, levers):
    now = datetime(2026, 12, 15, 20, 0, 0)
    with levers(turn_record=True):
        first = tr.record_turn(
            daemon_id="d", conversation_id="c1", channel="babelr_dm",
            thymos_before=tr.thymos_snapshot(Runner(0.1)), thymos_after=tr.thymos_snapshot(Runner(0.4)),
            extracted={"self_observations": ["I notice I'm calmer when the plan is written down."],
                       "notes": [], "clean_text": "not kept"},
            marks=[SimpleNamespace(category="insight", description="calm from plans")],
            tools_used=["recall", "record_self_observation"], data_dir=tmp_path, now=now)
        second = tr.record_turn(daemon_id="d", conversation_id="c2", channel="websocket", thymos_before=None,
                                thymos_after=None, extracted={}, data_dir=tmp_path, now=now)
    recs = tr.recent("d", data_dir=tmp_path, now=now)
    assert [r["id"] for r in recs] == [second, first]
    r = recs[1]
    assert r["thymos_before"]["valence"] == 0.1 and r["thymos_after"]["valence"] == 0.4
    assert r["thymos_after"]["needs"] == {"autonomy": 0.4}
    assert r["thymos_after"]["felt"] == {"summary": "steady, a little curious", "tone": "balanced"}
    assert r["tags"]["self_observations"] and "notes" not in r["tags"] and "clean_text" not in r["tags"]
    assert r["tags"]["marks"] == [{"category": "insight", "description": "calm from plans"}]
    assert r["self_model_tools"] == ["record_self_observation"]
    assert r["tools_used"] == ["recall", "record_self_observation"]
    assert [x["id"] for x in tr.recent("d", conversation_id="c1", data_dir=tmp_path, now=now)] == [first]


def test_no_thymos_is_none_not_an_error():
    class Broken:
        def get_current_state(self):
            raise RuntimeError("not started")
    assert tr.thymos_snapshot(Broken()) is None


def test_a_write_failure_never_fails_the_turn(tmp_path, levers):
    blocker = tmp_path / "turn_records"
    blocker.write_text("a file where the folder should be")
    with levers(turn_record=True):
        assert tr.record_turn(daemon_id="d", conversation_id="c", channel=None, thymos_before=None,
                              thymos_after=None, extracted={}, data_dir=tmp_path) is None


def test_long_items_are_bounded(tmp_path, levers):
    with levers(turn_record=True):
        tr.record_turn(daemon_id="d", conversation_id="c", channel=None, thymos_before=None, thymos_after=None,
                       extracted={"notes": ["x" * 5000] * 50}, data_dir=tmp_path)
    notes = tr.recent("d", data_dir=tmp_path)[0]["tags"]["notes"]
    assert len(notes) == tr.ITEMS_PER_KIND and all(len(n) <= tr.ITEM_CHARS for n in notes)
