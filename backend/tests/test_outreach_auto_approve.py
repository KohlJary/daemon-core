"""Outreach auto-approval is a lever: off on a fresh install, kept under full."""
from types import SimpleNamespace

import features
from outreach.review_queue import ReviewQueue


def _queue(graduated=True):
    q = ReviewQueue.__new__(ReviewQueue)
    q.get_track_record = lambda draft_type: {"graduated": graduated}
    return q


def _draft():
    return SimpleNamespace(draft_type="blog_post", autonomy_level="graduated")


def test_fresh_install_reviews_every_draft(monkeypatch):
    monkeypatch.delenv("CASS_PROFILE", raising=False)
    monkeypatch.delenv("CASS_FEATURE_OUTREACH_AUTO_APPROVE", raising=False)
    assert features.is_enabled("outreach_auto_approve") is False
    assert _queue()._can_auto_approve(_draft()) is False


def test_full_keeps_track_record_approval(monkeypatch):
    monkeypatch.setenv("CASS_PROFILE", "full")
    monkeypatch.delenv("CASS_FEATURE_OUTREACH_AUTO_APPROVE", raising=False)
    assert _queue(graduated=True)._can_auto_approve(_draft()) is True
    assert _queue(graduated=False)._can_auto_approve(_draft()) is False
