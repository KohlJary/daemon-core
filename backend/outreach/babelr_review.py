"""
The daemon's outreach drafts, reviewed in Babelr (plan "Babelr as the daemon
frontend", phase 3, item Approvals).

Babelr's Review plugin (packages/plugins/review) is a generic inbox: an agent
pushes drafts, and its sponsor approves, holds, vetoes or edits them. Babelr
never names a daemon, so the bridge lives here: it pushes this daemon's drafts
that are waiting on review, and applies its sponsor's decisions through
OutreachManager, the same calls the admin routes make. Track records,
autonomy levels and outreach events behave exactly as when a draft is decided
in admin-frontend.

  approve  -> approve_draft (the reason, if any, as feedback)
  veto     -> reject_draft (the reason as feedback)
  edit     -> request_revision, with the reviewer's text as feedback. The
              daemon rewrites it in its own words; the reviewer's text is
              never sent in its name.
  hold     -> nothing; it stays pending, in both places

A draft decided anywhere else (admin-frontend, or gone) has its Review item
closed with no decision, which Review shows as "decided elsewhere". Sending
is unchanged: an approved draft goes out by whatever sends it today.

Off unless the "outreach_review_babelr" lever is on. It rides on the Babelr
organ's client (the daemon's own agent account), whose reviewer is that
account's sponsor; the daemon never picks who reviews. The token needs
plugins:read and plugins:write, which a house's vessel token doesn't carry
by default.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

BASE = "/plugins/review"
REF_PREFIX = "outreach-"
REVIEWER_ID = "babelr-review"
# Review's ref rule (manifest.ts REF_RE); outreach ids are "draft-<12 hex>".
_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
# Review's limits (manifest.ts LIMITS).
_LIMITS = {"title": 300, "meta": 500, "why": 4000, "body": 100_000}
INTERVAL_SECONDS = 60


def ref_for(draft_id: str) -> Optional[str]:
    ref = f"{REF_PREFIX}{draft_id}"
    return ref if _REF_RE.match(ref) else None


def _cut(text: str, what: str) -> str:
    limit = _LIMITS[what]
    return text if len(text) <= limit else text[: limit - 1] + "…"


def item_for(draft: Any, opsec_flags: Callable[[str], List[Dict]]) -> Dict[str, str]:
    """The Review item for a draft: what the reviewer reads before deciding."""
    meta = [str(draft.draft_type).replace("_", " ")]
    if draft.recipient or draft.recipient_name:
        who = draft.recipient_name or ""
        if draft.recipient:
            who = f"{who} <{draft.recipient}>".strip()
        meta.append(f"to {who}")
    if draft.autonomy_level:
        meta.append(f"autonomy: {draft.autonomy_level}")

    why: List[str] = []
    if draft.emergence_type:
        why.append(f"How it came up: {draft.emergence_type}.")
    if draft.source_goal_id:
        why.append(f"Goal: {draft.source_goal_id}.")
    flags = opsec_flags(f"{draft.subject or ''}\n{draft.content or ''}") or []
    if flags:
        why.append("Lines a stranger might feel watched by:")
        for f in flags[:10]:
            why.append(f"- {f.get('category', 'flag')}: \"{f.get('line', '')}\" ({f.get('reason', '')})")

    body = draft.content or ""
    if draft.subject:
        body = f"Subject: {draft.subject}\n\n{body}"

    return {
        "title": _cut(draft.title or "(untitled draft)", "title"),
        "meta": _cut(" · ".join(meta), "meta"),
        "why": _cut("\n".join(why), "why"),
        "body": _cut(body or "(empty)", "body"),
    }


def _apply(manager: Any, draft_id: str, item: Dict) -> Optional[Any]:
    decision = item.get("decision")
    reason = (item.get("reason") or "").strip()
    if decision == "approve":
        return manager.approve_draft(draft_id, reviewer_id=REVIEWER_ID, feedback=reason or None)
    if decision == "veto":
        return manager.reject_draft(draft_id, reviewer_id=REVIEWER_ID, feedback=reason or None)
    if decision == "edit":
        parts = [reason] if reason else []
        parts.append("Their edit, to rewrite in your own words:\n\n" + (item.get("editedBody") or ""))
        return manager.request_revision(draft_id, reviewer_id=REVIEWER_ID, feedback="\n\n".join(parts))
    return None  # hold, or undecided


def sync_once(client: Any, manager: Any,
              opsec_flags: Optional[Callable[[str], List[Dict]]] = None) -> Dict[str, int]:
    """One pass: push what's pending, apply what's decided, close what's settled.

    `client` has Babelr's agent `_req(method, path, body=None)`; `manager` is
    this daemon's OutreachManager. Raises whatever the client raises (a 403
    means the token lacks plugins scopes; a 404, no Review plugin).
    """
    if opsec_flags is None:
        from outreach.manager import opsec_flags_for as opsec_flags
    counts = {"pushed": 0, "applied": 0, "closed": 0}

    pending = {d.id: d for d in manager.list_drafts(status="pending_review", limit=200)}

    # Decisions first, so a draft decided in Review isn't pushed again this pass.
    items = client._req("GET", f"{BASE}/items") or []
    for item in items:
        ref = item.get("ref") or ""
        if not ref.startswith(REF_PREFIX):
            continue  # another of this agent's items; not ours to touch
        draft_id = ref[len(REF_PREFIX):]
        if draft_id not in pending:
            client._req("DELETE", f"{BASE}/items/{ref}")
            counts["closed"] += 1
            continue
        if _apply(manager, draft_id, item) is not None:
            pending.pop(draft_id, None)
            client._req("DELETE", f"{BASE}/items/{ref}")
            counts["applied"] += 1

    for draft_id, draft in pending.items():
        ref = ref_for(draft_id)
        if not ref:
            logger.warning(f"[outreach-review] draft id {draft_id!r} can't be a Review ref; skipped")
            continue
        res = client._req("PUT", f"{BASE}/items/{ref}", item_for(draft, opsec_flags)) or {}
        if res.get("changed"):
            counts["pushed"] += 1
    return counts


def _failure(e: BaseException) -> str:
    status = getattr(e, "status", None) or getattr(e, "status_code", None)
    text = str(e)
    if status == 403 or " 403" in text or text.startswith("403"):
        return ("the daemon's Babelr token can't use plugins (it needs plugins:read and "
                "plugins:write), or its account has no sponsor to review for")
    if status == 404 or " 404" in text or text.startswith("404"):
        return "this Babelr has no Review plugin"
    return text[:300]


async def run(get_client: Callable[[], Any], get_manager: Callable[[], Any],
              interval: float = INTERVAL_SECONDS,
              sleep: Callable[[float], Any] = asyncio.sleep) -> None:
    """Sync every `interval` seconds while the lever stays on. Waits quietly for
    the organ's client; logs a failure once until it changes."""
    import features
    last_error: Optional[str] = None
    while features.is_enabled("outreach_review_babelr"):
        client = get_client()
        if client is not None:
            try:
                counts = await asyncio.to_thread(sync_once, client, get_manager())
                if any(counts.values()):
                    logger.info(f"[outreach-review] {counts}")
                last_error = None
            except Exception as e:  # noqa: BLE001  a bad pass never stops the loop
                why = _failure(e)
                if why != last_error:
                    last_error = why
                    from strict import report_swallowed
                    report_swallowed(e, f"[outreach-review] sync failed: {why}", logger, logging.WARNING)
        await sleep(interval)


def start() -> Optional["asyncio.Task"]:
    """Start the loop if the lever is on, on the Babelr organ's client."""
    import features
    if not features.is_enabled("outreach_review_babelr"):
        return None

    def get_client():
        from babelr_organ import organ
        o = organ._organ
        return getattr(o, "client", None) if o is not None else None

    def get_manager():
        from database import get_daemon_id
        from outreach.manager import OutreachManager
        return OutreachManager(get_daemon_id())

    logger.info("[outreach-review] drafts waiting on review go to Babelr's Review")
    return asyncio.create_task(run(get_client, get_manager))
