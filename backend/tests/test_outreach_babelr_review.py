"""Outreach drafts reviewed in Babelr's Review plugin (outreach/babelr_review.py).

FakeReview follows the plugin's own rules (packages/plugins/review/manifest.ts):
a PUT with new content reopens and clears the decision, the same content is a
no-op, GET /items lists the agent's open items, DELETE closes one. The manager
is the real OutreachManager on the test database.
"""
import asyncio

import pytest

import features
from outreach import babelr_review
from outreach.manager import OutreachManager


class FakeReview:
    def __init__(self):
        self.items = {}   # ref -> item
        self.calls = []

    def _req(self, method, path, body=None):
        self.calls.append((method, path))
        assert path.startswith("/plugins/review/items")
        ref = path.rsplit("/", 1)[1] if path.count("/") > 3 else None
        if method == "GET":
            return [dict(i) for i in self.items.values() if i["closedAt"] is None]
        if method == "PUT":
            cur = self.items.get(ref)
            content = {k: body[k] for k in ("title", "meta", "why", "body")}
            if cur and cur["closedAt"] is None and all(cur[k] == v for k, v in content.items()):
                return {"item": cur, "changed": False}
            self.items[ref] = {"ref": ref, **content, "decision": None, "reason": "",
                               "editedBody": None, "closedAt": None,
                               "revision": (cur["revision"] + 1) if cur else 1}
            return {"item": self.items[ref], "changed": True}
        if method == "DELETE":
            self.items[ref]["closedAt"] = "now"
            return {"ok": True}
        raise AssertionError(method)

    def decide(self, ref, decision, reason="", body=None):
        self.items[ref].update(decision=decision, reason=reason, editedBody=body)

    def open_refs(self):
        return sorted(r for r, i in self.items.items() if i["closedAt"] is None)


NO_FLAGS = lambda text: []  # noqa: E731


@pytest.fixture
def manager(daemon_id):
    return OutreachManager(daemon_id)


def _pending(manager, title="Hello", **kw):
    d = manager.create_draft(draft_type=kw.pop("draft_type", "email"), title=title,
                             content=kw.pop("content", "Dear Ada, a note."), **kw)
    manager.submit_for_review(d.id)
    return d.id


def _sync(review, manager):
    return babelr_review.sync_once(review, manager, opsec_flags=NO_FLAGS)


def test_pending_drafts_are_pushed_once(manager):
    did = _pending(manager, recipient="ada@example.org", recipient_name="Ada", subject="Hi")
    manager.create_draft(draft_type="email", title="Still drafting", content="x")  # not submitted
    review = FakeReview()
    assert _sync(review, manager)["pushed"] == 1
    item = review.items[f"outreach-{did}"]
    assert item["title"] == "Hello"
    assert "to Ada <ada@example.org>" in item["meta"]
    assert item["body"].startswith("Subject: Hi\n\nDear Ada")
    assert _sync(review, manager)["pushed"] == 0  # same content: no-op, nothing reopened


def test_approve_comes_back_through_the_manager(manager):
    did = _pending(manager)
    review = FakeReview()
    _sync(review, manager)
    review.decide(f"outreach-{did}", "approve", "lovely")
    assert _sync(review, manager)["applied"] == 1
    d = manager.get_draft(did)
    assert d.status == "approved"
    assert d.review_history[-1]["reviewer"] == babelr_review.REVIEWER_ID
    assert d.review_history[-1]["feedback"] == "lovely"
    assert review.open_refs() == []


def test_veto_rejects_with_the_reason(manager):
    did = _pending(manager)
    review = FakeReview()
    _sync(review, manager)
    review.decide(f"outreach-{did}", "veto", "too much about where Kohl lives")
    _sync(review, manager)
    d = manager.get_draft(did)
    assert d.status == "rejected"
    assert "where Kohl lives" in d.review_history[-1]["feedback"]


def test_edit_asks_for_a_revision_and_never_replaces_her_words(manager):
    did = _pending(manager, content="Original words.")
    review = FakeReview()
    _sync(review, manager)
    review.decide(f"outreach-{did}", "edit", "shorter", body="Reviewer's words.")
    _sync(review, manager)
    d = manager.get_draft(did)
    assert d.status == "revision_requested"
    assert d.content == "Original words."
    assert "Reviewer's words." in d.review_history[-1]["feedback"]
    assert "shorter" in d.review_history[-1]["feedback"]

    # She revises and resubmits: the item reopens with her new text, undecided.
    manager.update_draft(did, content="Revised words.")
    manager.submit_for_review(did)
    assert _sync(review, manager)["pushed"] == 1
    item = review.items[f"outreach-{did}"]
    assert item["closedAt"] is None and item["decision"] is None
    assert item["body"] == "Revised words."


def test_hold_leaves_it_pending_in_both_places(manager):
    did = _pending(manager)
    review = FakeReview()
    _sync(review, manager)
    review.decide(f"outreach-{did}", "hold")
    assert _sync(review, manager) == {"pushed": 0, "applied": 0, "closed": 0}
    assert manager.get_draft(did).status == "pending_review"
    assert review.open_refs() == [f"outreach-{did}"]


def test_decided_elsewhere_closes_the_item(manager):
    did = _pending(manager)
    review = FakeReview()
    _sync(review, manager)
    manager.approve_draft(did, reviewer_id="admin")  # admin-frontend
    assert _sync(review, manager)["closed"] == 1
    assert review.open_refs() == []


def test_other_items_of_the_agent_are_left_alone(manager):
    review = FakeReview()
    review.items["letter-1"] = {"ref": "letter-1", "title": "t", "meta": "", "why": "", "body": "b",
                                "decision": "approve", "reason": "", "editedBody": None,
                                "closedAt": None, "revision": 1}
    _sync(review, manager)
    assert review.open_refs() == ["letter-1"]
    assert ("DELETE", "/plugins/review/items/letter-1") not in review.calls


def test_opsec_flags_reach_the_reviewer(manager):
    did = _pending(manager, content="I saw you at the cafe on 5th street.")
    review = FakeReview()
    flags = lambda text: [{"line": "I saw you at the cafe on 5th street.",  # noqa: E731
                           "category": "location", "reason": "names where they were"}]
    babelr_review.sync_once(review, manager, opsec_flags=flags)
    why = review.items[f"outreach-{did}"]["why"]
    assert "location" in why and "cafe on 5th" in why


def test_long_fields_fit_reviews_limits(manager):
    did = _pending(manager, title="t" * 1000, content="b" * 200_000)
    review = FakeReview()
    _sync(review, manager)
    item = review.items[f"outreach-{did}"]
    assert len(item["title"]) <= 300 and len(item["body"]) <= 100_000


def test_a_403_says_what_the_token_needs():
    assert "plugins:write" in babelr_review._failure(Exception("403 Forbidden"))
    assert "no Review plugin" in babelr_review._failure(Exception("HTTP 404"))


def test_off_by_default_and_start_does_nothing(monkeypatch):
    monkeypatch.delenv("CASS_FEATURE_OUTREACH_REVIEW_BABELR", raising=False)
    for profile in ("", "fresh", "full", "quiet"):
        monkeypatch.setenv("CASS_PROFILE", profile)
        assert features.is_enabled("outreach_review_babelr") is False
    assert babelr_review.start() is None


def test_the_loop_waits_for_a_client_and_stops_with_the_lever(manager, monkeypatch):
    did = _pending(manager)
    review = FakeReview()
    clients = iter([None, review, review])
    ticks = []

    async def sleep(_):
        ticks.append(1)
        if len(ticks) == 3:
            monkeypatch.setenv("CASS_FEATURE_OUTREACH_REVIEW_BABELR", "0")

    monkeypatch.setenv("CASS_FEATURE_OUTREACH_REVIEW_BABELR", "1")
    real = babelr_review.sync_once
    monkeypatch.setattr(babelr_review, "sync_once", lambda c, m: real(c, m, opsec_flags=NO_FLAGS))
    asyncio.run(babelr_review.run(lambda: next(clients), lambda: manager, sleep=sleep))
    assert len(ticks) == 3
    assert review.open_refs() == [f"outreach-{did}"]

