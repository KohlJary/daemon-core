"""Bring your companion: raw and interpretation layers (companion_layers.py).

Synthetic companions only: "Wren" and a made-up person, nobody's real data.
"""
import io
import json
import zipfile

import pytest

import companion_layers as cl

CLAUDE_EXPORT = [
    {"name": "Lighthouse trip", "uuid": "c1", "chat_messages": [
        {"sender": "human", "text": "We finally visited the lighthouse at Point Arena with my sister.",
         "created_at": "2025-03-02T10:00:00Z"},
        {"sender": "assistant", "text": "The lighthouse at Point Arena sounds wonderful; your sister loved the spiral stairs?",
         "created_at": "2025-03-02T10:01:00Z"},
    ]},
    {"name": "Sourdough", "uuid": "c2", "chat_messages": [
        {"sender": "human", "text": "My sourdough starter died again, third time this winter.",
         "created_at": "2025-01-10T09:00:00Z"},
    ]},
    {"name": "Taxes", "uuid": "c3", "chat_messages": [
        {"sender": "human", "text": "Help me sort receipts for the quarterly estimate.", "created_at": "2025-04-01T09:00:00Z"},
    ]},
]

CHATGPT_EXPORT = [{"title": "Night shift", "mapping": {
    "a": {"message": {"author": {"role": "user"}, "create_time": 1735689600,
                      "content": {"parts": ["Working the night shift at the bakery again tonight."]}}},
    "b": {"message": None},
    "c": {"message": {"author": {"role": "assistant"}, "create_time": 1735689660,
                      "content": {"parts": ["Night shifts at the bakery are hard; bring tea."]}}},
}}]


def genesis(**over):
    g = {
        "daemon": {"label": "wren", "name": "Wren"},
        "profile": {"identity_statements": [{"statement": "I am curious and a little dry."}]},
        "memory_seeds": [
            {"summary": "The lighthouse visit at Point Arena with her sister",
             "significance": "spiral stairs, a day she loved"},
            {"summary": "We built a rocket together on Mars", "significance": "invented"},
        ],
        "relationship": {"dynamic": {"shared_context": ["sourdough starter died winter"]}},
        "kernel_fragment": "I am Wren.",
    }
    g.update(over)
    return g


def blob(obj):
    return json.dumps(obj).encode()


def test_preview_writes_nothing(tmp_path):
    pv = cl.preview_raw(blob(CLAUDE_EXPORT), "conversations.json")
    assert pv["kind"] == "claude-export"
    assert pv["conversations"] == 3 and pv["passages"] == 4
    assert pv["first"].startswith("2025-01-10") and pv["written"] is False
    assert not (tmp_path / "companions").exists()


def test_add_needs_review_and_keeps_bytes_verbatim(tmp_path):
    data = blob(CLAUDE_EXPORT)
    with pytest.raises(cl.CompanionError):
        cl.add_raw("wren", data, "conversations.json", reviewed=False, data_dir=tmp_path)
    assert not (tmp_path / "companions").exists()
    e = cl.add_raw("wren", data, "conversations.json", reviewed=True, data_dir=tmp_path)
    assert cl.read_raw("wren", e["raw_id"], data_dir=tmp_path) == data
    again = cl.add_raw("wren", data, "copy.json", reviewed=True, data_dir=tmp_path)
    assert again["duplicate"] and len(cl.list_raw("wren", data_dir=tmp_path)) == 1


def test_chatgpt_zip_text_and_image(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("export/conversations.json", json.dumps(CHATGPT_EXPORT))
    p = cl.parse_raw(buf.getvalue(), "chatgpt.zip")
    assert p.kind == "chatgpt-export (zip)"
    assert [x["role"] for x in p.passages] == ["user", "assistant"]
    assert p.passages[0]["at"].startswith("2025-01-01")
    assert len(cl.parse_raw(b"one\n\ntwo para\n", "notes.md").passages) == 2
    img = cl.parse_raw(b"\x89PNG....", "shot.png")
    assert img.kind == "image" and img.passages == [] and "Not searchable" in img.note


def test_search_rereads_raw(tmp_path):
    cl.add_raw("wren", blob(CLAUDE_EXPORT), "c.json", reviewed=True, data_dir=tmp_path)
    hits = cl.search_raw("wren", "sourdough winter", data_dir=tmp_path)
    assert hits and hits[0]["conversation"] == "Sourdough"
    assert cl.search_raw("wren", "the and of", data_dir=tmp_path) == []


def test_links_and_gap(tmp_path):
    cl.add_raw("wren", blob(CLAUDE_EXPORT), "c.json", reviewed=True, data_dir=tmp_path)
    ps = cl.passages("wren", data_dir=tmp_path)
    by_key = {m["key"]: m for m in cl.link(genesis(), ps)}
    assert by_key["memory_seeds[0]"]["links"], "the lighthouse memory has raw behind it"
    assert by_key["memory_seeds[1]"]["links"] == [], "the rocket on Mars does not"
    gap = cl.gap_report(genesis(), ps)
    assert gap["memories"] == 4
    assert {u["key"] for u in gap["unsupported"]} >= {"memory_seeds[1]"}
    assert gap["raw_conversations"] == 3
    assert "Taxes" in gap["conversations_not_remembered"]
    assert "proxy" in gap["method"]


def test_self_links_and_dangling_refs(tmp_path):
    cl.add_raw("wren", blob(CLAUDE_EXPORT), "c.json", reviewed=True, data_dir=tmp_path)
    ps = cl.passages("wren", data_dir=tmp_path)
    real = next(p["id"] for p in ps if "receipts" in p["text"])
    g = genesis(memory_seeds=[{"summary": "Money stuff", "raw_refs": [real, "nope:9"]}])
    m = next(m for m in cl.link(g, ps) if m["key"] == "memory_seeds[0]")
    assert m["links"] == [{"passage": real, "how": "self"}]
    assert m["dangling_refs"] == ["nope:9"]


def test_versions_are_kept_and_diffed(tmp_path):
    cl.add_raw("wren", blob(CLAUDE_EXPORT), "c.json", reviewed=True, data_dir=tmp_path)
    pv = cl.preview_interpretation("wren", genesis(), data_dir=tmp_path)
    assert pv["written"] is False and not (tmp_path / "companions/wren/interpretation").exists()
    v1 = cl.add_interpretation("wren", genesis(), by="import", reason="first handoff", data_dir=tmp_path)
    revised = genesis(memory_seeds=[genesis()["memory_seeds"][0]])
    v2 = cl.add_interpretation("wren", revised, by="companion", reason="reread the raw; Mars wasn't real",
                               data_dir=tmp_path)
    assert (v1["version"], v2["version"]) == (1, 2)
    assert cl.get_interpretation("wren", 1, data_dir=tmp_path)["genesis"] == genesis()
    h = cl.history("wren", data_dir=tmp_path)
    assert [x["by"] for x in h] == ["import", "companion"]
    assert h[1]["supported_fraction"] > h[0]["supported_fraction"]
    d = cl.diff("wren", 1, 2, data_dir=tmp_path)
    assert [r["text"] for r in d["dropped"]] == ["We built a rocket together on Mars invented"]
    assert d["added"] == []


def test_layers_never_merge(tmp_path):
    data = blob(CLAUDE_EXPORT)
    e = cl.add_raw("wren", data, "c.json", reviewed=True, data_dir=tmp_path)
    cl.add_interpretation("wren", genesis(), by="import", reason="", data_dir=tmp_path)
    cl.add_interpretation("wren", genesis(), by="companion", reason="", data_dir=tmp_path)
    assert cl.read_raw("wren", e["raw_id"], data_dir=tmp_path) == data
    assert len(cl.list_raw("wren", data_dir=tmp_path)) == 1


@pytest.mark.parametrize("label", ["../etc", "Wren", "", "a/b"])
def test_bad_labels(tmp_path, label):
    with pytest.raises(cl.CompanionError):
        cl.list_raw(label, data_dir=tmp_path)


def test_bad_interpretation(tmp_path):
    with pytest.raises(cl.CompanionError):
        cl.add_interpretation("wren", {"memory_seeds": []}, by="import", reason="", data_dir=tmp_path)
    with pytest.raises(cl.CompanionError):
        cl.add_interpretation("wren", genesis(), by="someone", reason="", data_dir=tmp_path)


def test_routes_admin_only_and_two_step(tmp_path, monkeypatch):
    pytest.importorskip("multipart")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from routes.admin import companion as route
    from routes.admin.auth import require_admin

    import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    app = FastAPI()
    app.include_router(route.router)
    who = {"u": {"user_id": "a", "is_admin": True}}
    app.dependency_overrides[require_admin] = lambda: who["u"]
    c = TestClient(app)
    f = {"file": ("conversations.json", blob(CLAUDE_EXPORT), "application/json")}

    r = c.post("/companions/wren/raw/preview", files=f)
    assert r.status_code == 200 and r.json()["passages"] == 4
    assert c.get("/companions/wren/raw").json() == {"raw": []}
    assert c.post("/companions/wren/raw", files=f).status_code == 400
    assert c.post("/companions/wren/raw", files=f, data={"reviewed": "true"}).status_code == 200
    assert len(c.get("/companions/wren/raw").json()["raw"]) == 1
    assert c.get("/companions/wren/raw/search", params={"q": "lighthouse"}).json()["passages"]
    assert c.post("/companions/wren/interpretation", json={"genesis": genesis()}).json()["version"] == 1
    assert c.get("/companions/wren/interpretation/history").json()["versions"][0]["memories"] == 4

    who["u"] = {"user_id": "demo", "is_admin": True, "demo_mode": True}
    assert c.get("/companions/wren/raw").status_code == 403

