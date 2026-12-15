"""
Memory writeback: a run becomes the daemon's own experience.

Two things are kept when a run ends:
  - the whole run, as a receipt: DATA_DIR/dwarf_fortress/runs/<run_id>.json
    (every action and its result, every note, DF's own messages, any errors);
  - one memory in the daemon's memory store (type "dwarf_fortress"), recalled like
    its other memories: who it played, what it noted in its own words, how it
    summed the run up, and the last of DF's messages, quoted and marked as DF's.

Nothing is written that the daemon didn't write or DF didn't print. No model is
asked to retell the run.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

MEMORY_TYPE = "dwarf_fortress"
DF_LINES = 12      # DF messages quoted in the memory


def data_dir(base: Optional[Path] = None) -> Path:
    if base is None:
        from config import DATA_DIR
        base = Path(DATA_DIR)
    return Path(base) / "dwarf_fortress"


def document(run: Dict[str, Any]) -> str:
    who = run.get("adventurer") or "an adventurer"
    dates = run.get("game_dates") or []
    when = f" (in-game {dates[0]}" + (f" to {dates[-1]})" if len(dates) > 1 else ")") if dates else ""
    lines = [f"I played Dwarf Fortress in adventure mode as {who}{when}: "
             f"{len(run.get('actions') or [])} actions."]
    if run.get("summary"):
        lines.append(f"How it went, in my words: {run['summary']}")
    notes = run.get("notes") or []
    if notes:
        lines.append("What I noted as I went:")
        lines += [f"- {n['text']}" for n in notes]
    df_lines = (run.get("df_messages") or [])[-DF_LINES:]
    if df_lines:
        lines.append("The last of the game's own messages (DF's words, not mine):")
        lines += [f"> {m}" for m in df_lines]
    return "\n".join(lines)


def save_run(run: Dict[str, Any], base: Optional[Path] = None) -> Path:
    d = data_dir(base) / "runs"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{run['run_id']}.json"
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False))
    return path


def remember(run: Dict[str, Any], memory, *, base: Optional[Path] = None) -> Dict[str, Any]:
    """Keep the run. `memory` is the daemon's memory (anything with .collection.add, as
    in social/remember.py); None keeps only the receipt file."""
    path = save_run(run, base)
    out: Dict[str, Any] = {"receipt": str(path), "remembered": False}
    if not (run.get("actions") or run.get("notes")):
        return out   # nothing happened; a run that never reached the game isn't an experience
    if memory is None:
        logger.warning("[dwarf_fortress] no memory in this context; run %s kept only as a file", run["run_id"])
        return out
    meta = {"type": MEMORY_TYPE, "run_id": run["run_id"], "timestamp": run.get("ended") or run["started"],
            "adventurer": run.get("adventurer") or "", "daemon_id": run.get("daemon_id") or ""}
    try:
        memory.collection.add(documents=[document(run)], metadatas=[meta], ids=[f"df_{run['run_id']}"])
        out["remembered"] = True
    except Exception as e:
        logger.error(f"[dwarf_fortress] couldn't keep run {run['run_id']} in memory: {e}")
        out["error"] = str(e)
    return out


def past_runs(n: int = 3, base: Optional[Path] = None) -> List[Dict[str, Any]]:
    """The last few runs, newest first: who, when, and the daemon's own summary and notes."""
    d = data_dir(base) / "runs"
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.json"), reverse=True)[:n]:
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        out.append({"run_id": r.get("run_id"), "adventurer": r.get("adventurer"),
                    "game_dates": (r.get("game_dates") or [])[-1:], "summary": r.get("summary"),
                    "notes": [x["text"] for x in (r.get("notes") or [])][-5:]})
    return out
