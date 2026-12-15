"""Reference daemons' stores never run on their own (reference_store_guard.py)."""
import json

import pytest

import features
from reference_store_guard import ReferenceStoreRefused, check, forbidden_on


@pytest.fixture
def store(tmp_path):
    (tmp_path / "BENCHMARK_PERSON.json").write_text(json.dumps({"label": "synthetic history"}))
    return tmp_path


@pytest.mark.parametrize("lever", ["agent_loop", "autonomous_scheduling", "heartbeat", "scheduler",
                                   "day_phases", "job_daily_journal", "goal_orchestrator"])
def test_autonomy_on_a_reference_store_is_refused(store, monkeypatch, lever):
    monkeypatch.setenv("CASS_PROFILE", "test")
    with features.override(**{lever: True}):
        with pytest.raises(ReferenceStoreRefused, match=lever):
            check(store)


def test_full_profile_on_a_reference_store_is_refused(store, monkeypatch):
    monkeypatch.setenv("CASS_PROFILE", "full")
    with pytest.raises(ReferenceStoreRefused):
        check(store)


def test_every_benchmark_config_may_boot_a_reference_store(store, monkeypatch):
    """Cells start from CASS_PROFILE=test plus the config's levers: none of them may
    turn on anything autonomous (the Thymos tick is the one allowed)."""
    from benchmarks.spec import TIER3_CONFIGS
    monkeypatch.setenv("CASS_PROFILE", "test")
    for name, config in TIER3_CONFIGS.items():
        with features.override(**config.levers):
            assert forbidden_on() == [], name
            check(store)


def test_an_ordinary_data_dir_is_not_checked(tmp_path, monkeypatch):
    monkeypatch.setenv("CASS_PROFILE", "full")
    check(tmp_path)
