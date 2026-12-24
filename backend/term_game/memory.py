"""A terminal-game run becomes the daemon's own experience, as dwarf_fortress/memory.py does:
the whole run as a receipt (DATA_DIR/term_game/runs/<run_id>.json) and one memory (type
"term_game") with its own words and the last of the game's lines, quoted and marked as the
game's. No model retells the run."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

MEMORY_TYPE = "term_game"
GAME_LINES = 12


def data_dir(base: Optional[Path] = None) -> Path:
    if base is None:
        from config import DATA_DIR
        base = Path(DATA_DIR)
    return Path(base) / "term_game"


def document(run: Dict[str, Any]) -> str:
    title = run.get("title") or run.get("game") or "a game"
    lines = [f"I played {title} as {run.get('player') or 'myself'}: {len(run.get('actions') or [])} actions. "
             f"It ended: {run.get('ending') or 'I left it'}."]
    if run.get("summary"):
        lines.append(f"How it went, in my words: {run['summary']}")
    notes = run.get("notes") or []
    if notes:
        lines.append("What I noted as I went:")
        lines += [f"- {n['text']}" for n in notes]
    said = (run.get("game_messages") or [])[-GAME_LINES:]
    if said:
        lines.append("The last of the game's own lines (the game's words, not mine):")
        lines += [f"> {m}" for m in said]
    return "\n".join(lines)


def save_run(run: Dict[str, Any], base: Optional[Path] = None) -> Path:
    d = data_dir(base) / "runs"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{run['run_id']}.json"
    path.write_text(json.dumps(run, indent=2, ensure_ascii=False))
    return path


def remember(run: Dict[str, Any], memory, *, base: Optional[Path] = None) -> Dict[str, Any]:
    path = save_run(run, base)
    out: Dict[str, Any] = {"receipt": str(path), "remembered": False}
    if not (run.get("actions") or run.get("notes")):
        return out   # a run that never reached the game isn't an experience
    if memory is None:
        logger.warning("[term_game] no memory in this context; run %s kept only as a file", run["run_id"])
        return out
    meta = {"type": MEMORY_TYPE, "run_id": run["run_id"], "timestamp": run.get("ended") or run["started"],
            "game": run.get("game") or "", "daemon_id": run.get("daemon_id") or ""}
    try:
        memory.collection.add(documents=[document(run)], metadatas=[meta], ids=[f"tg_{run['run_id']}"])
        out["remembered"] = True
    except Exception as e:
        logger.error(f"[term_game] couldn't keep run {run['run_id']} in memory: {e}")
        out["error"] = str(e)
    return out


def past_runs(n: int = 3, base: Optional[Path] = None) -> List[Dict[str, Any]]:
    """The last few runs, newest first: which game, how it ended, the daemon's own words."""
    d = data_dir(base) / "runs"
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.json"), reverse=True)[:n]:
        try:
            r = json.loads(p.read_text())
        except Exception:
            continue
        out.append({"run_id": r.get("run_id"), "game": r.get("game"), "title": r.get("title"),
                    "ending": r.get("ending"), "last_words": (r.get("game_messages") or [])[-2:],
                    "summary": r.get("summary"), "notes": [x["text"] for x in (r.get("notes") or [])][-5:]})
    return out
