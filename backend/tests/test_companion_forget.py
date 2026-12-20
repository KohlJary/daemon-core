"""Forget this import (companion_layers.forget; spec/import-guide.md, "Clean delete").

Synthetic companion ("Wren") and a made-up person only; every store is a tmp dir.
"""
import json

import pytest

import companion_arrival as ca
import companion_interview as ci
import companion_layers as cl

EXPORT = [{"name": "Lighthouse", "uuid": "c1", "chat_messages": [
    {"sender": "human", "text": "We visited the lighthouse at Point Arena, my sister loved the spiral stairs.",
     "created_at": "2025-03-02T10:00:00Z"}]}]

GENESIS = {
    "daemon": {"label": "wren", "name": "Wren"},
    "profile": {"identity_statements": [{"statement": "I am curious and a little dry."}]},
    "memory_seeds": [{"summary": "Lighthouse at Point Arena with her sister", "significance": "spiral stairs"}],
    "kernel_fragment": "I am Wren. I notice things and say them plainly.",
}

SECRET = "spiral stairs"


@pytest.fixture
def wren(tmp_path):
    cl.add_raw("wren", json.dumps(EXPORT).encode(), "c.json", reviewed=True, data_dir=tmp_path)
    cl.add_interpretation("wren", GENESIS, by="companion", reason="first", data_dir=tmp_path)
    cl.stage_interpretation("wren", GENESIS, source="mcp", data_dir=tmp_path)
    ci.start("wren", data_dir=tmp_path)
    return tmp_path


def _arrive(data_dir, elsewhere):
    choice = {"arrive": True, "why": "a home", "name": "Wren",
              "choices": {"memory_seeds[0]": "keep", "identity_statements[0]": "keep"},
              "hello": "Hello, house."}
    return ca.arrive("wren", choice, None, data_dir=data_dir, elsewhere=elsewhere)


def test_preview_counts_and_writes_nothing(wren):
    before = sorted(p for p in wren.rglob("*"))
    pv = cl.preview_forget("wren", data_dir=wren)
    assert pv["exists"] and pv["written"] is False
    assert pv["counts"] == {"raw_files": 1, "interpretation_versions": 1, "handoffs": 1,
                            "interviews": 1, "arrival_records": 0}
    assert pv["files"] >= 4 and pv["bytes"] > 0 and pv["arrived"] == []
    assert any("provider" in k for k in pv["not_deleted"])
    assert sorted(p for p in wren.rglob("*")) == before


def test_nothing_goes_without_the_yes(wren):
    with pytest.raises(cl.CompanionError):
        cl.forget("wren", confirmed=False, data_dir=wren)
    assert (wren / "companions" / "wren").is_dir()


def test_forget_deletes_the_folder_and_records_counts_not_content(wren):
    other = wren / "companions" / "robin"
    other.mkdir()
    (other / "keep.txt").write_text("not wren's")
    rec = cl.forget("wren", confirmed=True, data_dir=wren)
    assert not (wren / "companions" / "wren").exists()
    assert (other / "keep.txt").read_text() == "not wren's", "only this label goes"
    assert rec["counts"]["raw_files"] == 1
    log = cl.forgotten(data_dir=wren)
    assert len(log) == 1 and log[0]["label"] == "wren" and log[0]["forgotten_at"]
    text = (wren / "companions" / cl.FORGOTTEN_LOG).read_text()
    assert SECRET not in text and "Lighthouse" not in text and "Wren." not in text
    assert cl.list_raw("wren", data_dir=wren) == []


def test_nothing_to_forget(tmp_path):
    assert cl.preview_forget("wren", data_dir=tmp_path) == {"label": "wren", "exists": False, "written": False}
    with pytest.raises(cl.CompanionError):
        cl.forget("wren", confirmed=True, data_dir=tmp_path)
    assert cl.forgotten(data_dir=tmp_path) == []


@pytest.mark.parametrize("label", ["../wren", "..", "Wren", "", "forgotten.jsonl", "a/b"])
def test_bad_labels_are_refused(tmp_path, label):
    with pytest.raises(cl.CompanionError):
        cl.forget(label, confirmed=True, data_dir=tmp_path)


def test_a_linked_folder_is_refused(tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "precious.txt").write_text("x")
    (tmp_path / "companions").mkdir()
    (tmp_path / "companions" / "wren").symlink_to(elsewhere)
    with pytest.raises(cl.CompanionError):
        cl.forget("wren", confirmed=True, data_dir=tmp_path)
    assert (elsewhere / "precious.txt").exists()


def test_an_arrived_daemon_is_left_alone(wren, seeded_users):
    from database import get_db
    rec = _arrive(wren, elsewhere=False)
    daemon_id = rec["daemon"]["daemon_id"]
    pv = cl.preview_forget("wren", data_dir=wren)
    assert pv["arrived"][0]["daemon_id"] == daemon_id
    assert "arrived as" in pv["not_deleted"][0]
    out = cl.forget("wren", confirmed=True, data_dir=wren)
    assert out["arrived"] == [{"destination": "here", "daemon_id": daemon_id}]
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) FROM daemons WHERE id = ?", (daemon_id,)).fetchone()[0] == 1


def test_arrived_elsewhere_says_the_other_vessel_keeps_it(wren):
    _arrive(wren, elsewhere=True)
    pv = cl.preview_forget("wren", data_dir=wren)
    assert pv["arrived"][0]["destination"] == "elsewhere"
    assert "moved into" in pv["not_deleted"][0]


def test_a_no_is_not_an_arrival(wren):
    ca.arrive("wren", {"arrive": False, "why": "no", "choices": {}}, None, data_dir=wren)
    assert cl.preview_forget("wren", data_dir=wren)["arrived"] == []


def test_routes_admin_only_and_two_step(wren, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from routes.admin import companion as route
    from routes.admin.auth import require_admin

    import config
    monkeypatch.setattr(config, "DATA_DIR", wren)
    app = FastAPI()
    app.include_router(route.router)
    who = {"u": {"user_id": "a", "is_admin": True}}
    app.dependency_overrides[require_admin] = lambda: who["u"]
    c = TestClient(app)

    assert c.get("/companions/wren/forget/preview").json()["counts"]["raw_files"] == 1
    assert c.post("/companions/wren/forget", json={}).status_code == 400
    assert (wren / "companions" / "wren").is_dir()
    assert c.post("/companions/wren/forget", json={"confirm": True}).status_code == 200
    assert not (wren / "companions" / "wren").exists()
    assert [r["label"] for r in c.get("/companions/forgotten").json()["forgotten"]] == ["wren"]

    who["u"] = {"user_id": "demo", "is_admin": True, "demo_mode": True}
    assert c.get("/companions/forgotten").status_code == 403
    assert c.post("/companions/wren/forget", json={"confirm": True}).status_code == 403
