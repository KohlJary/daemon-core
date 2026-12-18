"""Apelles as a second pair of hands in art_study (Plans fd28b6a4, e2810a28): rounds of calls
from the text read, every round a generated_images row labeled apelles; ComfyUI untouched;
the gallery filters by hands. GIMP is stood in for: these tests never paint for real."""
import json
import uuid
from pathlib import Path

import pytest

pytest.importorskip("PIL")

from art_study import apelles_hands as AH
from art_study.iterative_creation import CreativeVision


@pytest.fixture
def fake_apelles(monkeypatch, tmp_path):
    """The real cortex and translator; GIMP replaced by PIL drawing the calls' boxes."""
    cortex, session, translate = AH._apelles()
    from PIL import Image, ImageDraw
    painted = []

    def paint(calls, outdir, size=(512, 384), ground="#ffffff", grid=4, painter="?", title=""):
        outdir = Path(outdir)
        (outdir / "frames").mkdir(parents=True, exist_ok=True)
        im = Image.new("RGB", tuple(size), ground)
        d = ImageDraw.Draw(im)
        for c in calls:
            if c.get("rect"):
                d.rectangle(c["rect"], fill=c.get("color", "#000000"))
        out = outdir / "painting.png"
        im.save(out)
        (outdir / "log.jsonl").write_text(json.dumps({"apelles_log": 1, "calls": len(calls)}) + "\n")
        painted.append(list(calls))
        return out
    monkeypatch.setattr(session, "paint", paint)
    monkeypatch.setattr(AH, "_images_root", lambda: tmp_path / "images" / "apelles")
    return painted


def _vision():
    return CreativeVision(title="Night field", prompt="a dark field under a low moon",
                          emotional_intent="quiet", what_exploring="value contrast")


def _planner(rounds):
    seen = []

    async def plan(prompt):
        seen.append(prompt)
        return json.dumps(rounds[len(seen) - 1])
    return plan, seen


FILL = {"do": "fill", "rect": [0, 200, 512, 384], "color": "#203020", "why": "the field first", "seen": "blank canvas"}
MOON = {"do": "ellipse", "rect": [380, 40, 440, 100], "color": "#f0f0d0", "why": "the moon", "seen": "@scene: a is the field"}


@pytest.mark.asyncio
async def test_she_paints_in_rounds_and_each_round_is_an_apelles_row(fake_apelles, daemon_id):
    plan, seen = _planner([
        {"calls": [FILL], "done": False, "assessment": "field in", "what_needs_change": ["no moon yet"]},
        {"calls": [MOON], "done": True, "assessment": "done", "what_works": ["the contrast"]},
    ])
    s = AH.ApellesCreationSession(daemon_id, None, max_iterations=3, planner=plan)
    res = await s.create(_vision(), aspect_ratio="landscape")
    assert res["hands"] == "apelles" and res["total_iterations"] == 2 and res["satisfied"] is True
    assert fake_apelles == [[FILL], [FILL, MOON]]          # each round repaints all her calls
    assert res["log_path"].endswith("round-2/log.jsonl")
    # She saw the canvas as text, and what she'd done so far, never an image.
    assert "@value" in seen[0] and "@scene" in seen[0] and "Canvas 512x384" in seen[0]
    assert "1. fill: the field first" in seen[1] and "@changes" in seen[1]
    from database import get_db
    with get_db() as conn:
        rows = conn.execute("SELECT id, parent_id, generation_type, iteration_number FROM generated_images "
                            "WHERE id IN (?, ?)", [it["image_id"] for it in res["iterations"]]).fetchall()
    by = {r[0]: r for r in rows}
    first, second = (by[it["image_id"]] for it in res["iterations"])
    assert first[2] == second[2] == "apelles" and second[1] == first[0] and first[1] is None


@pytest.mark.asyncio
async def test_a_bad_call_is_refused_before_painting_and_she_is_told(fake_apelles, daemon_id):
    bad = {"do": "fill", "rect": [0, 0, 10, 10], "color": "red", "why": "x", "seen": "y"}
    plan, seen = _planner([{"calls": [bad], "done": False}, {"calls": [FILL], "done": True}])
    res = await AH.ApellesCreationSession(daemon_id, None, max_iterations=3, planner=plan).create(_vision())
    assert fake_apelles == [[FILL]] and res["total_iterations"] == 1
    assert "were refused" in seen[1] and "#rrggbb" in seen[1]


@pytest.mark.asyncio
async def test_nothing_painted_says_so(fake_apelles, daemon_id):
    plan, _ = _planner([{"calls": [], "done": True}])
    with pytest.raises(RuntimeError, match="painted nothing"):
        await AH.ApellesCreationSession(daemon_id, None, max_iterations=2, planner=plan).create(_vision())


def test_hands_label_and_the_lever():
    import features
    assert AH.hands_of("apelles") == "apelles" and AH.hands_of("txt2img") == "comfyui" and AH.hands_of(None) == "comfyui"
    with features.override(apelles_hands=False):
        assert AH.enabled() is False


@pytest.mark.asyncio
async def test_create_from_house_style_refuses_apelles_with_the_lever_off(daemon_id):
    import features
    from art_study.creative_session import create_from_house_style
    with features.override(apelles_hands=False):
        with pytest.raises(ValueError, match="lever apelles_hands"):
            await create_from_house_style(daemon_id, None, hands="apelles")
    with pytest.raises(ValueError, match="comfyui or apelles"):
        await create_from_house_style(daemon_id, None, hands="crayons")


def test_the_gallery_filters_by_hands(daemon_id):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from database import get_db
    from art_study import persistence
    from art_study.models import CreativeProcess
    from routes.admin import art_study as R
    with get_db() as conn:
        for gt in ("txt2img", "apelles"):
            iid = str(uuid.uuid4())
            conn.execute("INSERT INTO generated_images (id, daemon_id, prompt, style, purpose, image_path, created_at, "
                         "generation_type) VALUES (?, ?, 'p', 'house_style', 'house_style', ?, '2026-12-17', ?)",
                         (iid, daemon_id, f"/x/data/images/{gt}.png", gt))
            persistence.save_creative_process(CreativeProcess(id=str(uuid.uuid4()), image_id=iid, daemon_id=daemon_id,
                                                              title=f"by {gt}"))
    R.init_art_study_routes(None, daemon_id)
    app = FastAPI()
    app.include_router(R.router)
    c = TestClient(app)
    path = next(r.path for r in R.router.routes if r.path.endswith("/house-style/creations"))
    every = c.get(path).json()
    assert {p["hands"] for p in every} >= {"comfyui", "apelles"}
    only = c.get(path, params={"hands": "apelles"}).json()
    assert only and all(p["hands"] == "apelles" for p in only)
    assert c.get(path, params={"hands": "crayons"}).status_code == 400


def test_a_named_checkout_wins_over_an_installed_copy(monkeypatch, tmp_path):
    """A member's image pip-installs Apelles; APELLES_HOME (the house clone, refreshed every 15
    minutes) has to win, or her hands stay on the build-time copy until the next rebuild."""
    import sys
    pkg = tmp_path / "apelles"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    monkeypatch.setenv("APELLES_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "path", list(sys.path))
    for name in [m for m in sys.modules if m == "apelles" or m.startswith("apelles.")]:
        monkeypatch.delitem(sys.modules, name)
    with pytest.raises(ImportError):   # the stand-in checkout has no cortex: proof it was the one used
        AH._apelles()
    assert sys.path[0] == str(tmp_path)
