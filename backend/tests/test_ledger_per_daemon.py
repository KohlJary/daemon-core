"""Rhythm and budget per daemon (Plans 73e9c66e), first step: the token ledger. A
second daemon's spend, recorded in its daemon_context, lands in its own ledger rows
and never in the process daemon's (so never against its budget either)."""
from datetime import datetime, timedelta

import pytest

import daemon_context
from database import get_daemon_id
from token_tracker import TokenUsageTracker


@pytest.fixture(autouse=True)
def _own_is_cass(monkeypatch):
    monkeypatch.delenv("CASS_DAEMON_LABEL", raising=False)


def _since():
    return datetime.now() - timedelta(minutes=5)


def _ops(tracker):
    return {r["operation"] for r in tracker.get_records(start_date=_since(), limit=1000)}


def test_spend_in_another_daemons_context_is_its_own():
    tracker = TokenUsageTracker()     # as main_sdk builds it: the process daemon, unpinned
    own_id = tracker._daemon_id
    tag = f"ledger-test-{datetime.now().timestamp()}"
    tracker.record(category="chat", operation=f"{tag}-own", provider="anthropic",
                   model="claude-haiku-5-5", input_tokens=10, output_tokens=5)
    with daemon_context.use("wren"):
        wren_id = get_daemon_id()
        assert tracker._daemon_id == wren_id != own_id
        tracker.record(category="chat", operation=f"{tag}-wren", provider="anthropic",
                       model="claude-haiku-5-5", input_tokens=10, output_tokens=5)
        assert f"{tag}-wren" in _ops(tracker) and f"{tag}-own" not in _ops(tracker)
    assert tracker._daemon_id == own_id
    assert f"{tag}-own" in _ops(tracker) and f"{tag}-wren" not in _ops(tracker)


def test_a_tracker_given_a_daemon_stays_on_it():
    own_id = get_daemon_id()
    pinned = TokenUsageTracker(daemon_id=own_id)
    with daemon_context.use("wren"):
        assert pinned._daemon_id == own_id


def test_own_label_context_is_unchanged():
    t = TokenUsageTracker()
    before = t._daemon_id
    with daemon_context.use("cass"):
        assert t._daemon_id == before
