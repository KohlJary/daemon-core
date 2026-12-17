"""Drills scored through Ophanic (Plans df5855d7; the drill session fd28b6a4 asked for): deterministic,
no model; a perfect copy scores 0 error, and a bad one says where."""
import json

import pytest

pytest.importorskip("PIL")

from art_study import drills as D
from tests.test_apelles_hands import fake_apelles  # noqa: F401  (GIMP stood in by PIL)

SIZE = (512, 384)


def test_a_perfect_copy_scores_zero_and_every_shape_overlays(tmp_path):
    spec = D.value_scale_spec(SIZE)
    assert len(spec) == 9 and spec[0]["color"] == "#000000" and spec[-1]["color"] == "#ffffff"
    ref = D.draw_target(spec, SIZE, tmp_path / "ref.png")
    s = D.score(ref, ref)
    assert s["value_error_overall"] == 0 and s["cells_exact"] == 1.0 and s["shape_overlay_mean"] == 1.0


def test_a_copy_with_the_dark_end_wrong_says_where(tmp_path):
    spec = D.value_scale_spec(SIZE)
    ref = D.draw_target(spec, SIZE, tmp_path / "ref.png")
    bad = [dict(r) for r in spec]
    for r in bad[:3]:
        r["color"] = "#999999"          # the three darkest steps painted mid gray
    copy = D.draw_target(bad, SIZE, tmp_path / "copy.png")
    s = D.score(copy, ref)
    by = s["value_error_by_region"]
    assert s["value_error_overall"] > 0
    assert by["r2c1"] > by["r2c3"] == 0      # the error is at the left of the band, none at the right
    assert by["r1c1"] == 0                   # above the band, nothing changed


@pytest.mark.asyncio
async def test_a_drill_paints_then_scores_beside_the_log(fake_apelles, daemon_id):
    import features
    spec = D.value_scale_spec(SIZE)
    calls = [{"do": "fill", "rect": r["rect"], "color": r["color"], "why": f"step {i}", "seen": "the band"}
             for i, r in enumerate(spec)]

    async def plan(prompt):
        assert "nine flat steps" in prompt
        return json.dumps({"calls": calls, "done": True})
    with features.override(apelles_hands=True):
        res = await D.run_drill(daemon_id, None, planner=plan)
    assert res["drill"] == "value_scale" and res["score"]["value_error_overall"] == 0
    from pathlib import Path
    saved = json.loads((Path(res["final_image_path"]).parent / "score.json").read_text())
    assert saved["drill"] == "value_scale" and saved["cells_exact"] == 1.0


@pytest.mark.asyncio
async def test_drills_need_the_lever(daemon_id):
    import features
    with features.override(apelles_hands=False):
        with pytest.raises(ValueError, match="apelles_hands"):
            await D.run_drill(daemon_id, None)
