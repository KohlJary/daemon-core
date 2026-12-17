"""
Drills: copy a reference by hand, scored through Ophanic (plan "Apelles: hands in GIMP, and the
reveal", phase 3: df5855d7 scoring, and the drill session fd28b6a4 shrank the lesson runner to).

The first drill is the value scale: nine flat steps from black to white, left to right, the first
exercise of a drawing course. The target is drawn here from a fixed spec, so it's exact and needs
no download. Bargue plates and museum copies (139f056d) slot in as other targets later; the
scoring doesn't change.

Scoring is deterministic, no model: both images are read by cortex at the same grid, and
- value error by region: the mean |copy digit - reference digit| in each of a 3x3 grid of regions,
  and overall;
- shape overlay: for each large shape in the reference (3% or more of the canvas), the share of
  its cells that the copy puts in one shape, and the mean over shapes.
The score is written to score.json beside the painting's log, with the drill it came from, so it
sits next to her reasons without changing the log replay reads.

Behind the same lever as Apelles' hands (apelles_hands): a drill is Apelles painting.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .apelles_hands import ApellesCreationSession, _apelles, enabled
from .iterative_creation import CreativeVision

VALUE_STEPS = 9
LARGE = 0.03


def value_scale_spec(size: Tuple[int, int] = (512, 384), steps: int = VALUE_STEPS) -> List[Dict[str, Any]]:
    """The value scale as rectangles: steps flat grays, black to white, left to right, on a band."""
    w, h = size
    top, bottom = h // 3, 2 * h // 3
    out = []
    for i in range(steps):
        x0, x1 = i * w // steps, (i + 1) * w // steps
        v = round(255 * i / (steps - 1))
        out.append({"rect": [x0, top, x1, bottom], "color": f"#{v:02x}{v:02x}{v:02x}"})
    return out


def draw_target(spec: List[Dict[str, Any]], size: Tuple[int, int], path, ground: str = "#ffffff") -> Path:
    from PIL import Image, ImageDraw
    im = Image.new("RGB", size, ground)
    d = ImageDraw.Draw(im)
    for r in spec:
        x0, y0, x1, y1 = r["rect"]
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=r["color"])
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)
    return path


def score(copy, reference, cols: int = 32, rows: int = 24) -> Dict[str, Any]:
    """Copy against reference through cortex: value error by region, and shape overlay."""
    cortex, _, _ = _apelles()
    rc = cortex.perceive(str(copy), cols=cols, rows=rows, fold=True)
    rr = cortex.perceive(str(reference), cols=cols, rows=rows, fold=True)
    diff = abs(rc.value.astype(int) - rr.value.astype(int))
    regions = {}
    for gy in range(3):
        for gx in range(3):
            ys = slice(gy * rows // 3, (gy + 1) * rows // 3)
            xs = slice(gx * cols // 3, (gx + 1) * cols // 3)
            regions[f"r{gy + 1}c{gx + 1}"] = round(float(diff[ys, xs].mean()), 2)
    overlays = _overlay(rr, rc)
    reverse = _overlay(rc, rr)
    edges = _edges(rr.edge, rc.edge)
    return {
        "grid": f"{cols}x{rows}",
        "value_error_overall": round(float(diff.mean()), 3),
        "value_error_by_region": regions,
        "cells_exact": round(float((diff == 0).mean()), 3),
        "shape_overlay_mean": round(sum(o["share_in_one_copy_shape"] for o in overlays) / len(overlays), 3) if overlays else None,
        "shapes": overlays,
        # Both ways (2026-12-17): a blank canvas is one shape, so every reference shape lands
        # "in one copy shape" and the forward mean is 1.0. Measured from the copy's side, the
        # blank's one shape spreads over all of the reference's.
        "shape_overlay_reverse_mean": _mean(reverse),
        "shape_overlay_both": min(_mean(overlays) or 0, _mean(reverse) or 0) if overlays and reverse else None,
        **edges,
        "how": "cortex.perceive on both at the same grid; value digits 0-9; edges: the reference's edge "
               "cells against the copy's, one cell of slack; no model",
    }


def _mean(overlays: List[Dict[str, Any]]) -> Optional[float]:
    return round(sum(o["share_in_one_copy_shape"] for o in overlays) / len(overlays), 3) if overlays else None


def _overlay(a, b) -> List[Dict[str, Any]]:
    """For each large shape in read `a`, the share of its cells that read `b` puts in one shape."""
    out = []
    for s in a.shapes:
        if s.share < LARGE:
            continue
        labs = [int(b.labels[y, x]) for y, x in s.cells if b.labels[y, x] >= 0]
        best = max(labs.count(l) for l in set(labs)) if labs else 0
        out.append({"shape": s.letter, "value": s.value, "share_in_one_copy_shape": round(best / len(s.cells), 3)})
    return out


def _edges(ref_edge, copy_edge) -> Dict[str, Any]:
    """Edge cells of the reference against the copy's, each allowed one cell of slack.

    The channel a blank can't pass (Bargue outline plates are mostly paper, so value error
    barely tells a blank from a copy). An edge cell is one at or above the reference's own
    median edge + 2 (at least 3), so paper grain isn't an edge; the copy is held to the same
    threshold. Recall: the share of the reference's edges the copy has; precision: the share
    of the copy's edges the reference has; edge_f1 combines them. A blank scores 0."""
    import numpy as np
    t = max(3, int(np.median(ref_edge)) + 2)
    er, ec = ref_edge >= t, copy_edge >= t

    def grow(m):
        o = m.copy()
        o[1:] |= m[:-1]; o[:-1] |= m[1:]; o[:, 1:] |= m[:, :-1]; o[:, :-1] |= m[:, 1:]
        return o
    recall = float((er & grow(ec)).sum() / er.sum()) if er.sum() else None
    precision = float((ec & grow(er)).sum() / ec.sum()) if ec.sum() else 0.0
    f1 = (2 * recall * precision / (recall + precision)) if recall and precision else 0.0
    return {"edge_threshold": t, "edge_cells_reference": int(er.sum()),
            "edge_recall": None if recall is None else round(recall, 3),
            "edge_precision": round(precision, 3), "edge_f1": round(f1, 3)}


DRILLS = {
    # The value scale is Apelles' own drill (apelles.drill, 787b250): swatches start as pigment
    # colors and the only moves are lighten and darken, so it can't be passed by typing a hex.
    # A painter who could type #1a1a1a scored 10/10 on the old copy-the-scale version without
    # looking (RoboKohl, 2026-12-17).
    "value_scale": {
        "title": "Value scale",
        "apelles_drill": "value-scale",
        "exploring": "seeing and placing values: value is independent of hue",
    },
}
# Bargue plates and master copies (139f056d) will use score() above, copy against reference.
# The rule they carry over from the value scale: the painter sees the reference only through
# cortex, never its pixels or hex.


async def run_drill(daemon_id: str, anthropic_client, drill: str = "value_scale", max_iterations: int = 3,
                    planner=None, mode: str = "grays", seed: int = 1) -> Dict[str, Any]:
    """One drill, painted by Apelles' hands. The value scale is set up, refereed and scored by
    apelles.drill (mode "grays" is the warm-up, "hues" the skill)."""
    if not enabled():
        raise ValueError("drills paint with Apelles' hands, which aren't switched on (lever apelles_hands)")
    if drill not in DRILLS:
        raise ValueError(f"no drill {drill!r}; drills: {', '.join(DRILLS)}")
    d = DRILLS[drill]
    _apelles()                                   # puts apelles on the path
    from apelles import drill as ad
    spec = ad.new(mode, seed)
    session = ApellesCreationSession(daemon_id, anthropic_client, max_iterations=max_iterations, planner=planner)
    vision = CreativeVision(title=f"Drill: {d['title']} ({mode})", prompt=ad.brief(spec), what_exploring=d["exploring"])
    result = await session.create(vision, category="art-study", subcategory="drill", size=tuple(spec["size"]),
                                  ground=spec["ground"], setup=ad.setup_calls(spec),
                                  check=lambda calls: ad.check(spec, calls))
    folder = Path(result["final_image_path"]).parent
    s = ad.score(spec, result["final_image_path"])
    (folder / "score.json").write_text(json.dumps({"drill": drill, **s}, indent=1) + "\n")
    (folder / "score.md").write_text(ad.render_score(s))
    return {**result, "drill": drill, "score": s}
