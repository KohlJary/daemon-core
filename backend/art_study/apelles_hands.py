"""
Apelles as a second pair of hands in art_study (plan "Apelles: hands in GIMP, and the reveal",
items fd28b6a4 and e2810a28).

ComfyUI stays: it's one pair of hands (an image model paints from a prompt). Apelles is the
other: the daemon paints in GIMP herself, call by call, from Ophanic's text read of the canvas.
No image model paints, and no image model looks. Each call carries why she made it and what she
saw, and the log replays to the same painting.

ApellesCreationSession has the same create() and result shape as IterativeCreationSession, so
create_from_house_style can take either. Each round she reads the canvas (cortex: value, hue,
edges, shapes, alerts, what changed), makes a few calls, and says whether it's done. The whole
painting is repainted from all her calls each round, so the last round's folder holds the
complete log, every frame and the finished painting. Each round is a row in generated_images
with generation_type "apelles", chained by parent_id. That's how the gallery tells the hands
apart: txt2img and img2img are ComfyUI, apelles is Apelles.

Lever apelles_hands, off in every profile: it's a new way of making work under a daemon's
name, so it goes on with that daemon's yes. Apelles lives in its own checkout (APELLES_HOME,
default ~/apelles) with GIMP 3 on the host.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import house_identity
from database import get_db

from .iterative_creation import CreativeVision, EvaluationResult, IterationRecord

logger = logging.getLogger(__name__)

LEVER = "apelles_hands"
HANDS = ("comfyui", "apelles")
GENERATION_TYPE = "apelles"
APELLES_HOME = Path(os.environ.get("APELLES_HOME", str(Path.home() / "apelles")))
SIZES = {"square": (512, 512), "landscape": (512, 384), "portrait": (384, 512)}
MAX_CALLS_PER_ROUND = 12


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def hands_of(generation_type: Optional[str]) -> str:
    """Which hands made a generated_images row."""
    return "apelles" if (generation_type or "") == GENERATION_TYPE else "comfyui"


def _apelles():
    """The apelles package. A checkout named by APELLES_HOME wins over an installed copy: a
    member's image pip-installs Apelles at build time (requirements.txt), and that copy would
    otherwise shadow the house's clone, which refreshes every 15 minutes, until the next rebuild."""
    named = os.environ.get("APELLES_HOME")
    if named and (Path(named) / "apelles" / "__init__.py").exists() and "apelles" not in sys.modules:
        if named in sys.path:
            sys.path.remove(named)
        sys.path.insert(0, named)
    try:
        import apelles  # noqa: F401
    except ImportError:
        if str(APELLES_HOME) not in sys.path and APELLES_HOME.exists():
            sys.path.insert(0, str(APELLES_HOME))
        import apelles  # noqa: F401
    from apelles import cortex, session, translate
    return cortex, session, translate


def _images_root() -> Path:
    import daemon_context   # the process daemon's: DATA_DIR (Plans ca1eb782)
    return daemon_context.data_dir() / "images" / "apelles"


VOCABULARY_DOC = """Calls (JSON objects). Every call needs "why" (my reason) and "seen" (the reading it came from,
citing the read below: "@scene: b and c touch at value 4 vs 5"). Coordinates are pixels, x right, y down.
- {"do": "fill", "rect": [x0, y0, x1, y1], "color": "#rrggbb"}       a flat rectangle
- {"do": "ellipse", "rect": [x0, y0, x1, y1], "color": "#rrggbb"}    the ellipse inside that box
- {"do": "stroke", "points": [[x, y], [x, y], ...], "size": 8, "color": "#rrggbb"}   a brush stroke
- {"do": "lighten", "rect": [...], "amount": 1-100}   /   {"do": "darken", "rect": [...], "amount": 1-100}
- {"do": "soften", "rect": [...], "radius": px}        lose a hard edge"""


def _plan_prompt(vision: CreativeVision, size, reading: str, so_far: List[Dict[str, Any]], round_n: int,
                 rounds: int, error: Optional[str]) -> str:
    name = house_identity.daemon_name()
    lines = [
        f"You are {name}, painting by hand in GIMP. No image model paints for you and none looks: you "
        f"see the canvas only through the read below, and every mark is a call you make.",
        "",
        f"The piece: {vision.title}",
        f"What I'm after: {vision.prompt}",
    ]
    if vision.emotional_intent:
        lines.append(f"The impulse: {vision.emotional_intent}")
    if vision.what_exploring:
        lines.append(f"What I'm exploring: {vision.what_exploring}")
    lines += ["", f"Canvas {size[0]}x{size[1]}. Round {round_n} of {rounds}. "
                  f"Calls so far: {len(so_far)} (they stay; this round adds to them).", ""]
    if so_far:
        lines.append("What I've done so far, in order:")
        lines += [f"{i}. {c.get('do')}: {c.get('why', '')}" for i, c in enumerate(so_far, 1)]
        lines.append("")
    if error:
        lines += [f"My last round's calls were refused, and nothing from it was painted: {error}", ""]
    lines += ["The canvas now:", reading, "", VOCABULARY_DOC, "",
              f"Make up to {MAX_CALLS_PER_ROUND} calls for this round, or none if the painting is done. "
              "Answer with JSON only:",
              '{"calls": [...], "done": true|false, "assessment": "how it stands, from the read",'
              ' "what_works": ["..."], "what_needs_change": ["..."]}']
    return "\n".join(lines)


def _parse(text: str) -> Dict[str, Any]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return {}
    try:
        got = json.loads(m.group(0))
    except ValueError:
        return {}
    return got if isinstance(got, dict) else {}


class ApellesCreationSession:
    """One painting by Apelles' hands, in rounds, with the same result shape as the ComfyUI session."""

    hands = "apelles"

    def __init__(self, daemon_id: str, anthropic_client, max_iterations: int = 3, planner=None):
        self.daemon_id = daemon_id
        self.anthropic_client = anthropic_client
        self.max_iterations = max_iterations
        self.iterations: List[IterationRecord] = []
        self.planner = planner or self._plan_with_model
        self.piece_id = str(uuid.uuid4())
        self.last_log: Optional[str] = None

    async def _plan_with_model(self, prompt: str) -> str:
        from llm_caller import create_message
        from model_compat import text_of
        response = await create_message("art_study.apelles_round", client=self.anthropic_client,
                                        max_tokens=2500, messages=[{"role": "user", "content": prompt}])
        return text_of(response)

    async def create(self, vision: CreativeVision, aspect_ratio: str = "square",
                     category: str = "art-study", subcategory: str = "house-style",
                     size: Optional[tuple] = None, ground: str = "#ffffff",
                     setup: Optional[List[Dict[str, Any]]] = None, check=None) -> dict:
        """setup: calls painted first, by the exercise rather than the painter (a drill's starting
        swatches); they're repainted under every round. check(calls) raises translate.CallError on a
        call the exercise doesn't allow (a drill refuses typed colors); refused calls aren't painted."""
        cortex, session, translate = _apelles()
        size = tuple(size) if size else SIZES.get(aspect_ratio, SIZES["square"])
        setup = list(setup or [])
        root = _images_root() / self.piece_id
        calls: List[Dict[str, Any]] = []
        canvas: Optional[Path] = None
        previous_read = None
        error: Optional[str] = None
        parent_id: Optional[str] = None
        for n in range(1, self.max_iterations + 1):
            if canvas is None:
                from PIL import Image
                root.mkdir(parents=True, exist_ok=True)
                canvas = root / "ground.png"
                Image.new("RGB", size, ground).save(canvas)
                if setup:
                    canvas = Path(await asyncio.to_thread(session.paint, setup, root / "setup", size, ground,
                                                          4, "the exercise", vision.title))
            rd = cortex.perceive(str(canvas), previous=previous_read, fold=True)
            reading = cortex.render(rd, previous=previous_read)
            plan = _parse(await self.planner(_plan_prompt(vision, size, reading, calls, n, self.max_iterations, error)))
            new = [c for c in (plan.get("calls") or []) if isinstance(c, dict)][:MAX_CALLS_PER_ROUND]
            evaluation = EvaluationResult(
                satisfied=bool(plan.get("done")) or not new,
                overall_assessment=str(plan.get("assessment") or ""),
                what_works=[str(x) for x in plan.get("what_works") or []],
                what_needs_change=[str(x) for x in plan.get("what_needs_change") or []],
            )
            error = None
            if new:
                try:
                    if check:
                        check(new)                            # the exercise's own rules (a drill's moves)
                    for c in new:
                        translate.translate(c, size)          # refuses a bad call before GIMP runs
                except (translate.CallError, ValueError) as e:
                    error = str(e)
                    new = []
            if new:
                calls = calls + new
                outdir = root / f"round-{n}"
                painting = await asyncio.to_thread(session.paint, setup + calls, outdir, size, ground,
                                                   4, house_identity.daemon_name(), vision.title)
                previous_read = rd
                canvas = Path(painting)
                self.last_log = str(outdir / "log.jsonl")
                image_id = self._save(painting, vision, size, parent_id, n)
                parent_id = image_id
                self.iterations.append(IterationRecord(
                    iteration=n, image_id=image_id, image_path=str(painting), generation_type=GENERATION_TYPE,
                    prompt_used=vision.prompt, evaluation=evaluation))
            elif self.iterations:
                self.iterations[-1].evaluation = evaluation
            if evaluation.satisfied and not error:
                break
        if not self.iterations:
            raise RuntimeError("Apelles painted nothing: no valid calls in any round"
                               + (f" (last refusal: {error})" if error else ""))
        return self._result(vision)

    def _save(self, painting, vision: CreativeVision, size, parent_id: Optional[str], n: int) -> str:
        image_id = str(uuid.uuid4())
        with get_db() as conn:
            conn.execute(
                """INSERT INTO generated_images (
                    id, daemon_id, prompt, negative_prompt, style, purpose, image_path, width, height,
                    generation_time_ms, seed, created_at, parent_id, iteration_number, generation_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (image_id, self.daemon_id, vision.prompt, "", "house_style", "house_style", str(painting),
                 size[0], size[1], 0, 0, datetime.utcnow().isoformat(), parent_id, n, GENERATION_TYPE))
        return image_id

    def _result(self, vision: CreativeVision) -> dict:
        final = self.iterations[-1]
        return {
            "title": vision.title, "artist_statement": vision.artist_statement, "hands": self.hands,
            "final_image_id": final.image_id, "final_image_path": final.image_path,
            "satisfied": final.evaluation.satisfied if final.evaluation else True,
            "total_iterations": len(self.iterations), "elements_used": vision.elements_used,
            "style_aspects": vision.style_aspects, "log_path": self.last_log,
            "iterations": [{
                "iteration": it.iteration, "image_id": it.image_id, "image_path": it.image_path,
                "generation_type": it.generation_type, "prompt": it.prompt_used, "seed": 0,
                "generation_time_ms": 0,
                "evaluation": {"satisfied": it.evaluation.satisfied, "assessment": it.evaluation.overall_assessment,
                               "what_works": it.evaluation.what_works,
                               "what_needs_change": it.evaluation.what_needs_change} if it.evaluation else None,
            } for it in self.iterations],
        }
