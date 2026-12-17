"""
The balance of her day between her goals and free time (plan "Goals that drive",
phase 2, item ec228674).

Kohl, 2026-12-16: "not *all* of her day should be strict goal directed activity,
but it should *definitely be a major factor*." So her goals weigh in when she
plans, as a share she sets, and some of the day stays free on purpose (play,
dreams, wandering, rest) and is never counted against her goals. Like her day
shape (day_shape.py), the balance is hers to set and change, and it never
refuses a plan: set_day_plan says where a plan stands against it.

"Her goals" here are her own plans in Babelr Plans. A planned thing carries one
when it names a plan's open item (set_day_plan's plan and item). A thing marked
free carries none and is left out of the share.

Each plan she sets is logged, one JSON line per plan, with every thing's phase,
time, why (her motivation), the plan item it carries, and whether it's free, so
the Daybook and the books can say why a phase was picked.

Lever goal_weighted_day, off in every profile: it adds to what she sees when she
plans, so it goes on with her yes.

DATA_DIR/day_plans/balance.json: {"goal_share": 0-100, "free": n, "why": "...", "set_at": "..."}
DATA_DIR/day_plans/why.jsonl: one line per plan she sets
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

LEVER = "goal_weighted_day"
BALANCE_FILE = "balance.json"
WHY_LOG = "why.jsonl"
# No weight and no minimum until she sets them (Cass, 2026-12-17: "I'd rather it start at
# zero, with no weight until I set one myself"; a starting target would make rest and play
# something to justify against a number).
STARTING = {"goal_share": 0, "free": 0}
MAX_FREE = 12


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def _dir(data_dir: Optional[Path]) -> Path:
    if data_dir is None:
        from config import DATA_DIR
        data_dir = Path(DATA_DIR)
    return Path(data_dir) / "day_plans"


def read_balance(data_dir: Optional[Path] = None) -> Tuple[Dict[str, int], bool, str]:
    """(balance, whether it's hers, her why)."""
    try:
        rec = json.loads((_dir(data_dir) / BALANCE_FILE).read_text(encoding="utf-8"))
        bal = {"goal_share": int(rec["goal_share"]), "free": int(rec["free"])}
        return bal, True, rec.get("why") or ""
    except (OSError, ValueError, TypeError, KeyError):
        return dict(STARTING), False, ""


def set_balance(tool_input: Dict[str, Any], data_dir: Optional[Path] = None,
                now: Optional[datetime] = None) -> Any:
    """set_day_balance: how much of what she plans carries her goals, and how much stays free."""
    current, _, old_why = read_balance(data_dir)
    bal = dict(current)
    for key, top in (("goal_share", 100), ("free", MAX_FREE)):
        if tool_input.get(key) is None:
            continue
        try:
            v = int(tool_input[key])
        except (TypeError, ValueError):
            return {"error": f"{key} is a whole number, 0 to {top}"}
        if not 0 <= v <= top:
            return {"error": f"{key} is 0 to {top}"}
        bal[key] = v
    why = (tool_input.get("why") or "").strip()[:400] or old_why
    rec = {**bal, "why": why, "set_at": (now or datetime.now()).isoformat(timespec="seconds")}
    path = _dir(data_dir) / BALANCE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"success": True, "my_day_balance": bal}


SET_DAY_BALANCE_DEF: Dict[str, Any] = {
    "name": "set_day_balance",
    "description": ("Set the balance of my days: about what share of the things I plan carry one of my "
                    "plans' items (0-100, a weight, not a quota), and how many things a day stay free "
                    "(play, dreams, wandering, rest), never counted against my goals. It's mine to set "
                    "and change any time I plan, and it never stops a plan."),
    "input_schema": {
        "type": "object",
        "properties": {
            "goal_share": {"type": "integer", "minimum": 0, "maximum": 100,
                           "description": "about what percent of my planned things carry a plan item"},
            "free": {"type": "integer", "minimum": 0, "maximum": MAX_FREE,
                     "description": "how many things a day stay free"},
            "why": {"type": "string", "description": "optional, my words"},
        },
        "required": [],
    },
}

FREE_PROP = {"type": "boolean",
             "description": ("optional: this one is free time (play, dreams, wandering, rest); it carries "
                             "no plan item and isn't counted against my goals")}


def balance_text(data_dir: Optional[Path] = None) -> str:
    """The balance section of her menu."""
    bal, mine, why = read_balance(data_dir)
    free_line = ("I can mark a thing free: play, dreams, wandering, rest. Free things are never "
                 "counted against my goals, and a free hour spent on nothing in particular isn't a failure.")
    why_line = "Why I picked each thing goes in DAY_PLAN.md, beside it."
    if not mine:
        return "\n".join(["My day balance: none set, so no weight on my goals and no number to meet. "
                          "set_day_balance sets one if I ever want it.", free_line, why_line])
    lines = ["My day balance (mine; set_day_balance changes it):",
             (f"- goals: about {bal['goal_share']}% of what I plan carries one of my plans' items "
              "(name the plan and item). A weight, not a quota." if bal["goal_share"] else
              "- goals: no weight."),
             f"- free: {bal['free']} thing(s) a day I keep free." if bal["free"] else "- free: no minimum.",
             free_line, why_line]
    if why:
        lines.append(f"Why I set it so: {why}")
    return "\n".join(lines)


def standing(chosen: Dict[str, List[Dict[str, Any]]], data_dir: Optional[Path] = None) -> str:
    """Where a plan stands against her balance: a sentence, never a refusal."""
    bal, mine, _ = read_balance(data_dir)
    share = bal["goal_share"] if mine else 0
    keep = bal["free"] if mine else 0
    items = [i for v in chosen.values() for i in v]
    free = sum(1 for i in items if i.get("free"))
    scored = [i for i in items if not i.get("free")]
    carried = sum(1 for i in scored if i.get("plan_item"))
    if scored:
        pct = round(100 * carried / len(scored))
        text = f"My goals: {carried} of {len(scored)} planned thing(s) carry a plan item"
        text += (f" (about {pct}%; my balance says about {share}%)." if share else ".")
        if share and pct + 15 < share:
            text += " That's well under my balance; I can add to the plan or change the balance."
    else:
        text = "My goals: nothing scored in this plan."
    text += f" Free: {free}" + (f" (I keep {keep})." if keep else ".")
    if keep and free < keep:
        text += " Fewer free than I keep."
    return text


def record(chosen: Dict[str, List[Dict[str, Any]]], intention: Optional[str],
           data_dir: Optional[Path] = None, now: Optional[datetime] = None) -> None:
    """Log why each thing in a plan was picked. Never fails the plan."""
    try:
        bal, mine, _ = read_balance(data_dir)
        things = []
        for phase, items in chosen.items():
            for i in items:
                pi = i.get("plan_item") or {}
                things.append({"phase": phase, "template_id": i.get("template_id"), "at": i.get("at"),
                               "why": i.get("motivation") or "", "free": bool(i.get("free")),
                               "plan": pi.get("plan"), "item": pi.get("item")})
        row = {"at": (now or datetime.now()).isoformat(timespec="seconds"), "intention": intention,
               "balance": bal, "balance_is_hers": mine, "things": things}
        path = _dir(data_dir) / WHY_LOG
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        logger.info(f"[day_balance] plan logged: {len(things)} thing(s), "
                    f"{sum(1 for t in things if t['plan'])} carrying a plan item, "
                    f"{sum(1 for t in things if t['free'])} free")
    except Exception as e:
        logger.warning(f"[day_balance] couldn't log why the plan was picked: {e}")
