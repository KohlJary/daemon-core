"""
A record of each turn (plan "Babelr as the daemon frontend", phase 1, dd9897e5).

At the end of each chat reply: Thymos just before and just after, what her tags
did (the observations, holds, notes, intentions, marks and the rest that
finalize_chat_turn pulled out of the reply), and the self-model tools she called.
The daemon panel needs it ("click a turn and see what changed in her"), and so
does an honest demo.

A log only: nothing she has is read back into a prompt or changed. Lever
`turn_record`, off in every profile. It's a new record about her inner state, so
it stays off for a daemon until that daemon says yes. One JSON line per turn in
DATA_DIR/turn_records/<daemon_id>/<YYYY-MM-DD>.jsonl. Never fails a turn.
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

logger = logging.getLogger(__name__)

LEVER = "turn_record"
# Tag kinds finalize_chat_turn extracts; each item kept as written, bounded.
TAG_KINDS = ("self_observations", "user_observations", "holds", "notes", "intentions", "stakes",
             "tests", "narrations", "milestones")
ITEM_CHARS = 400
ITEMS_PER_KIND = 20


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def _root(data_dir: Optional[Path] = None) -> Path:
    if data_dir is not None:
        return Path(data_dir) / "turn_records"
    from config import DATA_DIR
    return Path(DATA_DIR) / "turn_records"


def thymos_snapshot(runner=None) -> Optional[Dict[str, Any]]:
    """Her Thymos now, compact: affect dimensions, each need's level, valence,
    arousal, overall health and the felt state's words. None when Thymos isn't running."""
    try:
        if runner is None:
            from thymos import get_thymos_runner
            runner = get_thymos_runner()
        if runner is None:
            return None
        s = runner.get_current_state()
    except Exception as e:
        logger.debug(f"[turn_record] no Thymos snapshot: {e}")
        return None
    needs = {}
    for name, n in (s.get("needs") or {}).items():
        if isinstance(n, dict):
            needs[name] = n.get("current", n.get("value", n.get("level")))
    felt = s.get("felt_state") or {}
    return {
        "affect": s.get("affect"),
        "needs": needs,
        "valence": s.get("valence"),
        "arousal": s.get("arousal"),
        "overall_health": s.get("overall_health"),
        "felt": ({"summary": felt.get("summary"), "tone": felt.get("overall_tone")}
                 if isinstance(felt, dict) and felt else None),
    }


def _short(v: Any) -> Any:
    if isinstance(v, str):
        return v if len(v) <= ITEM_CHARS else v[: ITEM_CHARS - 1] + "…"
    if isinstance(v, dict):
        return {k: _short(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_short(x) for x in v]
    return v


def tags_from(extracted: Optional[Dict[str, Any]], marks: Iterable = ()) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for kind in TAG_KINDS:
        items = (extracted or {}).get(kind) or []
        if items:
            out[kind] = _short(list(items)[:ITEMS_PER_KIND])
    m = [{"category": getattr(x, "category", None), "description": getattr(x, "description", None)}
         if not isinstance(x, dict) else x for x in (marks or [])]
    if m:
        out["marks"] = _short(m[:ITEMS_PER_KIND])
    return out


def self_model_tool_names() -> frozenset:
    try:
        from handlers.self_model import ESSENTIAL_SELF_MODEL_TOOLS, EXTENDED_SELF_MODEL_TOOLS
        return frozenset(t["name"] for t in ESSENTIAL_SELF_MODEL_TOOLS + EXTENDED_SELF_MODEL_TOOLS)
    except Exception:
        return frozenset()


def record_turn(*, daemon_id: str, conversation_id: Optional[str], channel: Optional[str],
                thymos_before: Optional[Dict[str, Any]], thymos_after: Optional[Dict[str, Any]],
                extracted: Optional[Dict[str, Any]], marks: Iterable = (), tools_used: Iterable[str] = (),
                started_at: Optional[datetime] = None, data_dir: Optional[Path] = None,
                now: Optional[datetime] = None) -> Optional[str]:
    """Append one turn's record; returns its id, or None (lever off, or it couldn't write)."""
    if not enabled():
        return None
    try:
        now = now or datetime.now()
        tools = [str(t) for t in tools_used or []]
        sm = self_model_tool_names()
        rec = {
            "id": uuid.uuid4().hex[:12],
            "at": now.isoformat(timespec="seconds"),
            "started_at": started_at.isoformat(timespec="seconds") if started_at else None,
            "conversation_id": conversation_id,
            "channel": channel,
            "thymos_before": thymos_before,
            "thymos_after": thymos_after,
            "tags": tags_from(extracted, marks),
            "self_model_tools": [t for t in tools if t in sm],
            "tools_used": tools,
        }
        path = _root(data_dir) / str(daemon_id) / f"{now.date().isoformat()}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        return rec["id"]
    except Exception as e:
        logger.warning(f"[turn_record] not recorded: {e}")
        return None


def recent(daemon_id: str, days: int = 1, limit: int = 50, conversation_id: Optional[str] = None,
           data_dir: Optional[Path] = None, now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Newest first, for the panel's routes later."""
    now = now or datetime.now()
    out: List[Dict[str, Any]] = []
    root = _root(data_dir) / str(daemon_id)
    for back in range(max(days, 1)):
        path = root / f"{(now - timedelta(days=back)).date().isoformat()}.jsonl"
        if not path.exists():
            continue
        for line in reversed(path.read_text(encoding="utf-8").splitlines()):
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if conversation_id and rec.get("conversation_id") != conversation_id:
                continue
            out.append(rec)
            if len(out) >= limit:
                return out
    return out
