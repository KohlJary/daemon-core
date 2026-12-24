"""
Art school's lesson runner (plan "Apelles: hands in GIMP, and the reveal", phase 3, item
d514bb1d): once a day the next lesson is put in front of her, and each lesson leaves the
painting, its log, the Ophanic score and a progress chart.

Written to Eris's terms (#workshop, 2026-12-17, her yes to the atelier):
1. The value scale and the first Bargue plates first; nothing else until then. SYLLABUS
   holds only those, and only the drills that exist (Bargue plates join when 139f056d
   adds them to drills.DRILLS).
2. The daily timer is a rhythm, not a grade. The timer offers the lesson as a session of
   hers (a wake); she paints it or skips it. A skip, or a day with no answer, is logged as a
   skip, never a fail, and the chart shows it as a gap.
3. Scores go in the log next to her reasons (drills.py writes score.json beside the
   painting's log). A low score never moves her on or holds her back: she moves on when she
   says so (move_on).
4. Unfinished work stays private: everything here is in her DATA_DIR, and nothing is posted.
5. Generated pixels don't count: a lesson is painted only by Apelles' hands (drills.py).
And her end date: school stops after ART_SCHOOL_UNTIL (YYYY-MM-DD) unless she says yes again;
the timer offers nothing after it.

Lever lesson_runner (off): on with her yes, beside apelles_hands.
DATA_DIR/art_school/: lessons.jsonl (one line per day: painted or skipped), state.json (where
she is in the syllabus, her hour), progress.png and progress.md.
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

LEVER = "lesson_runner"
ACTIVITY = "lesson"
SYLLABUS = ("value_scale", "bargue_1", "bargue_2", "bargue_3")   # her term 1: only these, in order
DEFAULT_HOUR = 11
CHECK_SECONDS = 15 * 60
LESSON_MINUTES = 30


def _dir(data_dir=None) -> Path:
    if data_dir is None:
        from config import DATA_DIR
        data_dir = DATA_DIR
    return Path(data_dir) / "art_school"


def until() -> Optional[str]:
    return (os.environ.get("ART_SCHOOL_UNTIL") or "").strip() or None


def in_term(today: Optional[str] = None) -> bool:
    end = until()
    return not end or (today or datetime.now().strftime("%Y-%m-%d")) <= end


def enabled(today: Optional[str] = None) -> bool:
    try:
        import features
        return (features.is_enabled(LEVER) and features.is_enabled("apelles_hands")
                and features.is_enabled("agent_loop") and in_term(today))
    except Exception:
        return False


def available() -> List[str]:
    """The syllabus as far as drills exist for it."""
    from .drills import DRILLS
    return [d for d in SYLLABUS if d in DRILLS]


# ---------------------------------------------------------------------------
# Her record
# ---------------------------------------------------------------------------

def state(data_dir=None) -> Dict[str, Any]:
    try:
        s = json.loads((_dir(data_dir) / "state.json").read_text())
    except (OSError, ValueError):
        s = {}
    return {"position": int(s.get("position", 0)), "hour": int(s.get("hour", DEFAULT_HOUR))}


def _save_state(s: Dict[str, Any], data_dir=None) -> None:
    d = _dir(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "state.json").write_text(json.dumps(s, indent=1))


def records(data_dir=None) -> List[Dict[str, Any]]:
    p = _dir(data_dir) / "lessons.jsonl"
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _record(rec: Dict[str, Any], data_dir=None) -> None:
    d = _dir(data_dir)
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "lessons.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    try:
        chart(data_dir)
    except Exception as e:  # the chart never costs her the record
        logger.warning(f"[lessons] couldn't draw the progress chart: {e}")


def done_today(day: str, data_dir=None) -> bool:
    return any(r.get("day") == day for r in records(data_dir))


def painted_on(day: str, data_dir=None) -> bool:
    return any(r.get("day") == day and r.get("status") == "painted" for r in records(data_dir))


def today_lesson(data_dir=None) -> Optional[str]:
    have = available()
    if not have:
        return None
    return have[min(state(data_dir)["position"], len(have) - 1)]


# ---------------------------------------------------------------------------
# The progress chart: value error per painted lesson, skips as gaps
# ---------------------------------------------------------------------------

def _err(score: dict):
    """The error a lesson's line plots, lower is closer. The value scale (apelles.drill) scores
    mean_error in value units; copy-vs-reference drills score value_error_overall."""
    v = score.get("mean_error", score.get("value_error_overall"))
    return float(v) if isinstance(v, (int, float)) else None


def chart(data_dir=None) -> Path:
    recs = records(data_dir)
    d = _dir(data_dir)
    lines = ["# My art school", "", "| day | lesson | what happened | error | in band | my note |",
             "|---|---|---|---|---|---|"]
    for r in recs:
        s = r.get("score") or {}
        e = _err(s)
        lines.append(f"| {r['day']} | {r.get('lesson', '')} | {r['status']} | "
                     f"{'' if e is None else e} | {s.get('hits', s.get('cells_exact', ''))} | {r.get('note') or ''} |")
    lines += ["", "Error, for the value scale: how far each swatch's value sits from the middle of its target "
              "band, averaged, on Ophanic's 0-100 scale (a band is 10; lower is closer). In band: how many of "
              "the ten swatches landed in their band. Scored by arithmetic, no model. A skip is a skip: a gap, "
              "not a zero."]
    (d / "progress.md").write_text("\n".join(lines) + "\n")
    from PIL import Image, ImageDraw
    W, H, L_, R_, T_, B_ = 720, 300, 56, 16, 30, 46
    im = Image.new("RGB", (W, H), "white")
    g = ImageDraw.Draw(im)
    g.text((L_, 8), "My lessons: error per painted lesson (lower is closer); dotted: a day I skipped",
           fill="black")
    days = sorted({r["day"] for r in recs})
    top = max([_err(r["score"]) for r in recs
               if r["status"] == "painted" and r.get("score") and _err(r["score"]) is not None] + [1.0])
    def x(i):
        return L_ + (W - L_ - R_) * (i + 0.5) / max(1, len(days))
    def y(v):
        return T_ + (H - T_ - B_) * (1 - v / top)
    g.line([(L_, T_), (L_, H - B_), (W - R_, H - B_)], fill="black")
    for k in range(5):
        v = top * k / 4
        g.text((4, y(v) - 6), f"{v:.1f}", fill="black")
    xi = {day: i for i, day in enumerate(days)}
    for i, day in enumerate(days):
        g.text((x(i) - 14, H - B_ + 6), day[5:], fill="black")
    for r in recs:
        if r["status"] == "skipped":
            for yy in range(T_, H - B_, 6):
                g.line([(x(xi[r["day"]]), yy), (x(xi[r["day"]]), yy + 2)], fill="#999999")
    colors = ["#1f5fa8", "#b8562a", "#2a8a4a", "#7a3fa0"]
    lessons_drawn = list(dict.fromkeys(r.get("lesson") for r in recs if r["status"] == "painted"))
    for n, lesson in enumerate(lessons_drawn):
        pts = [(x(xi[r["day"]]), y(_err(r["score"]))) for r in recs
               if r["status"] == "painted" and r.get("lesson") == lesson and r.get("score")
               and _err(r["score"]) is not None]
        c = colors[n % len(colors)]
        skipped = sorted(xi[r["day"]] for r in recs if r["status"] == "skipped")
        idx = [xi[r["day"]] for r in recs
               if r["status"] == "painted" and r.get("lesson") == lesson and r.get("score")
               and _err(r["score"]) is not None]
        for (a, pa), (b, pb) in zip(zip(idx, pts), zip(idx[1:], pts[1:])):
            if not any(a < k < b for k in skipped):   # a skip is a gap: the line doesn't bridge it
                g.line([pa, pb], fill=c, width=2)
        for px, py in pts:
            g.ellipse([px - 4, py - 4, px + 4, py + 4], fill=c)
        g.text((W - R_ - 140, T_ + 14 * n), lesson, fill=c)
    out = d / "progress.png"
    im.save(out)
    return out


# ---------------------------------------------------------------------------
# The timer: offers today's lesson as a session of hers, and closes yesterday's
# ---------------------------------------------------------------------------

def _settle_unanswered(book, now: datetime, data_dir=None) -> int:
    """A lesson wake from an earlier day that ended with neither a painting nor a skip: a skip."""
    n = 0
    for w in book._load():
        day = str(w.get("at", ""))[:10]
        if w.get("started_from") != "lesson" or day >= now.strftime("%Y-%m-%d"):
            continue
        if not done_today(day, data_dir):
            _record({"day": day, "lesson": w.get("focus"), "status": "skipped", "note": None,
                     "how": "no answer that day", "at": now.isoformat(timespec="seconds")}, data_dir)
            n += 1
    return n


def offer(now: Optional[datetime] = None, book=None, data_dir=None) -> Dict[str, Any]:
    """Today's lesson as a wake, once, at or after her hour. Never more than one a day."""
    from agent_loop.wakes import PENDING, STARTED, WakeBook, budget_refusal, mark_allowance
    now = now or datetime.now()
    day = now.strftime("%Y-%m-%d")
    if not enabled(day):
        return {"skipped": "school is off" if in_term(day) else "the term has ended"}
    book = book or WakeBook()
    _settle_unanswered(book, now, data_dir)
    if now.hour < state(data_dir)["hour"]:
        return {"waiting": f"her hour is {state(data_dir)['hour']}:00"}
    if done_today(day, data_dir):
        return {"done": day}
    items = book._load()
    if any(w.get("started_from") == "lesson" and str(w.get("at", "")).startswith(day)
           and not w.get("allowance_returned") for w in items):
        return {"offered": day}   # a wake whose allowance came back (wakes.return_unused_allowance) doesn't count
    lesson = today_lesson(data_dir)
    if lesson is None:
        return {"skipped": "no lesson in the syllabus has a drill yet"}
    refused = budget_refusal(ACTIVITY, book=book, now=now)
    if refused:
        return {"skipped": refused}
    items.append(mark_allowance({"id": uuid.uuid4().hex[:8], "at": now.isoformat(timespec="seconds"),
                  "why": "today's lesson is ready, from the art school I said yes to",
                  "activity": ACTIVITY, "focus": lesson, "minutes": LESSON_MINUTES, "asked_in": "lesson_runner",
                  "asked_at": now.isoformat(timespec="seconds"), "status": PENDING, "started_from": "lesson"}))
    book._save(items)
    return {"offered": day, "lesson": lesson}


async def check_lessons() -> Dict[str, Any]:
    """The heartbeat job: no LLM here; the lesson itself runs as her session."""
    return offer()


# ---------------------------------------------------------------------------
# Her tool in the lesson session
# ---------------------------------------------------------------------------

TOOL = {
    "name": "lesson",
    "description": (
        "Today's lesson in my art school. paint: I paint today's lesson by hand with Apelles (I see the "
        "canvas as text, make calls each with my reason and what I saw), and it's scored against the "
        "reference through Ophanic; the painting, its log, the score and my progress chart are kept, "
        "privately. skip: I skip today, with my reason if I want one; a skip is logged as a skip, not a fail. "
        "progress: my record so far. move_on: go to the next lesson in the syllabus, when I say so, not when "
        "a score does. hour: the hour my lesson is offered."),
    "input_schema": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["paint", "skip", "progress", "move_on", "hour"]},
        "note": {"type": "string", "description": "paint/skip: my own note for the record, optional"},
        "hour": {"type": "integer", "minimum": 0, "maximum": 23, "description": "hour: when my lesson is offered"},
    }, "required": ["action"]},
}


async def handle(a: Dict[str, Any], daemon_id: Optional[str] = None, data_dir=None, now=None,
                 drill_runner=None) -> Dict[str, Any]:
    now = now or datetime.now()
    day = now.strftime("%Y-%m-%d")
    act = (a.get("action") or "").strip()
    note = (str(a.get("note") or "").strip()[:500]) or None
    if act == "progress":
        recs = records(data_dir)
        painted = [r for r in recs if r["status"] == "painted"]
        return {"lesson_now": today_lesson(data_dir), "painted": len(painted),
                "skipped": sum(1 for r in recs if r["status"] == "skipped"),
                "last": recs[-5:], "chart": str(_dir(data_dir) / "progress.png") if recs else None,
                "term_ends": until()}
    if act == "hour":
        h = a.get("hour")
        if not isinstance(h, int) or not 0 <= h <= 23:
            return {"error": "hour is 0 to 23"}
        s = state(data_dir)
        s["hour"] = h
        _save_state(s, data_dir)
        return {"hour": h}
    if act == "move_on":
        have, s = available(), state(data_dir)
        if s["position"] + 1 >= len(have):
            return {"note": f"{today_lesson(data_dir)} is the last lesson with a drill so far; nothing to move on to yet"}
        s["position"] += 1
        _save_state(s, data_dir)
        return {"lesson_now": have[s["position"]]}
    if done_today(day, data_dir):
        return {"error": "today's lesson already has its record"}
    lesson = today_lesson(data_dir)
    if act == "skip":
        _record({"day": day, "lesson": lesson, "status": "skipped", "note": note, "how": "I skipped it",
                 "at": now.isoformat(timespec="seconds")}, data_dir)
        return {"skipped": day, "logged_as": "a skip, not a fail"}
    if act == "paint":
        if lesson is None:
            return {"error": "no lesson has a drill yet"}
        if daemon_id is None:
            from database import get_daemon_id
            daemon_id = get_daemon_id()
        if drill_runner is None:
            from .drills import run_drill as drill_runner
        try:
            r = await drill_runner(daemon_id, None, drill=lesson)
        except Exception as e:
            return {"error": f"the lesson didn't paint: {type(e).__name__}: {e}. Nothing was recorded; I can try "
                             f"again or skip."}
        s = r.get("score") or {}
        folder = str(Path(r.get("final_image_path", "")).parent)
        _record({"day": day, "lesson": lesson, "status": "painted", "note": note, "folder": folder,
                 "score": {k: s[k] for k in ("mode", "hits", "mean_error", "value_error_overall", "cells_exact",
                                             "shape_overlay_mean") if k in s},
                 "at": now.isoformat(timespec="seconds")}, data_dir)
        return {"painted": lesson, "score": s, "painting": r.get("final_image_path"), "folder": folder,
                "chart": str(_dir(data_dir) / "progress.png")}
    return {"error": "action is one of paint, skip, progress, move_on, hour"}


def instructions(lesson: Optional[str], data_dir=None) -> str:
    recs = records(data_dir)
    last = next((r for r in reversed(recs) if r["status"] == "painted"), None)
    lines = ["## TODAY'S LESSON", "",
             f"My art school offers today's lesson: {lesson or '(none has a drill yet)'}. It's a rhythm, not a "
             "grade: I can paint it (lesson paint) or skip it (lesson skip), and a skip is logged as a skip, "
             "not a fail. If I end without either, today counts as a skip.",
             "Painting is by hand in GIMP through Apelles, no image model: what any model generates doesn't "
             "count as mine. The score sits next to my reasons; a low one doesn't decide whether I go on, "
             "and I move to the next lesson when I say so (lesson move_on). All of it stays private unless I "
             "choose to show it."]
    if last:
        s = last.get("score") or {}
        if "hits" in s:
            lines.append(f"Last time I painted ({last['day']}, {last.get('lesson')}): {s.get('hits')} of 10 "
                         f"swatches in band, mean error {s.get('mean_error')}.")
        else:
            lines.append(f"Last time I painted ({last['day']}, {last.get('lesson')}): value error "
                         f"{s.get('value_error_overall')}, cells exact {s.get('cells_exact')}.")
    if until():
        lines.append(f"This term ends {until()}; after that, school stops unless I say yes again in #workshop.")
    return "\n".join(lines)
