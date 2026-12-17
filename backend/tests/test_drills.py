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


@pytest.fixture
def pil_hands(monkeypatch, tmp_path):
    """GIMP stood in by PIL: fill draws, lighten/darken scale the region's brightness."""
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageEnhance
    from art_study import apelles_hands as AH
    _, session, _ = AH._apelles()

    def paint(calls, outdir, size=(512, 384), ground="#ffffff", grid=4, painter="?", title=""):
        outdir = Path(outdir)
        outdir.mkdir(parents=True, exist_ok=True)
        im = Image.new("RGB", tuple(size), ground)
        for c in calls:
            box = tuple(c["rect"])
            if c["do"] == "fill":
                ImageDraw.Draw(im).rectangle(box, fill=c["color"])
            elif c["do"] in ("lighten", "darken"):
                k = 1 + c["amount"] / 100 if c["do"] == "lighten" else 1 - c["amount"] / 100
                im.paste(ImageEnhance.Brightness(im.crop(box)).enhance(k), box[:2])
        out = outdir / "painting.png"
        im.save(out)
        (outdir / "log.jsonl").write_text(json.dumps({"apelles_log": 1, "calls": len(calls)}) + "\n")
        return out
    monkeypatch.setattr(session, "paint", paint)
    monkeypatch.setattr(AH, "_images_root", lambda: tmp_path / "images" / "apelles")


@pytest.mark.asyncio
async def test_the_value_scale_is_apelles_drill_and_scores_beside_the_log(pil_hands, daemon_id):
    import features
    from apelles import drill as ad
    spec = ad.new("grays", 1)
    calls = [{"do": "darken" if s["target"] < 5 else "lighten", "rect": s["rect"],
              "amount": abs(s["target"] - 5) * 18 + 1, "why": f"swatch {k} toward {s['target']}",
              "seen": "@value"} for k, s in enumerate(spec["swatches"])]
    prompts = []

    async def plan(prompt):
        prompts.append(prompt)
        return json.dumps({"calls": calls, "done": True})
    with features.override(apelles_hands=True):
        res = await D.run_drill(daemon_id, None, planner=plan)
    assert "lighten" in prompts[0] and "Ten swatches" in prompts[0]
    assert res["drill"] == "value_scale" and res["score"]["drill"] == "value-scale"
    assert res["score"]["hits"] >= 1
    from pathlib import Path
    folder = Path(res["final_image_path"]).parent
    assert json.loads((folder / "score.json").read_text())["hits"] == res["score"]["hits"]
    assert (folder / "score.md").exists()


@pytest.mark.asyncio
async def test_typing_the_answer_is_refused(pil_hands, daemon_id):
    """The old drill could be passed by filling each step with the exact hex. Now that's refused."""
    import features
    from apelles import drill as ad
    spec = ad.new("grays", 1)
    typed = [{"do": "fill", "rect": s["rect"], "color": "#1a1a1a",
              "why": "type it", "seen": "-"} for s in spec["swatches"]]

    async def plan(prompt):
        return json.dumps({"calls": typed, "done": True})
    with features.override(apelles_hands=True):
        with pytest.raises(RuntimeError, match="only lighten and darken"):
            await D.run_drill(daemon_id, None, planner=plan, max_iterations=2)


@pytest.mark.asyncio
async def test_drills_need_the_lever(daemon_id):
    import features
    with features.override(apelles_hands=False):
        with pytest.raises(ValueError, match="apelles_hands"):
            await D.run_drill(daemon_id, None)
