"""
Outreach review in Babelr (lever "outreach_review_babelr"): one cycle.

A draft goes up for review; one pass pushes it to a fake Babelr Review, the
sponsor approves it there, and the next pass brings the approval back through
OutreachManager and closes the item. No LLM, no network: the Babelr client is
a fake, and nothing is sent anywhere (approving is not sending). The bridge
doesn't start with the lever off.
"""
import asyncio

from outreach import babelr_review
from outreach.manager import OutreachManager


class FakeReview:
    def __init__(self):
        self.items = {}

    def _req(self, method, path, body=None):
        ref = path.rsplit("/", 1)[1]
        if method == "GET":
            return [i for i in self.items.values() if not i.get("closed")]
        if method == "PUT":
            new = ref not in self.items
            self.items.setdefault(ref, {"ref": ref, "decision": None, "reason": "", **body})
            return {"changed": new}
        if method == "DELETE":
            self.items[ref]["closed"] = True
            return {}


def test_one_review_cycle(levers, daemon_id):
    manager = OutreachManager(daemon_id)
    draft = manager.create_draft(draft_type="email", title="Hello", content="Dear Ada.")
    manager.submit_for_review(draft.id)
    review = FakeReview()
    with levers(outreach_review_babelr=True):
        assert babelr_review.sync_once(review, manager)["pushed"] == 1
        review.items[f"outreach-{draft.id}"]["decision"] = "approve"
        assert babelr_review.sync_once(review, manager)["applied"] == 1
    assert manager.get_draft(draft.id).status == "approved"
    assert review.items[f"outreach-{draft.id}"]["closed"]


def test_bridge_starts_only_with_its_lever(levers):
    async def check():
        with levers(outreach_review_babelr=False):
            assert babelr_review.start() is None
    asyncio.run(check())
