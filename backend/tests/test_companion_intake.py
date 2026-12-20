"""A companion files its own handoff over MCP (Plans e52fe620).

The companion-intake role reaches one route, which stages a handoff; nothing
is an interpretation until the person accepts it. Synthetic companion only.
"""
import asyncio
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from starlette.requests import HTTPConnection, Request

import companion_layers as cl
from auth import INTAKE_USER_ID, ROLE_COMPANION_INTAKE, ROLE_DAEDALUS, create_access_token
from routes.admin.auth import INTAKE_ROUTES, require_admin, require_auth

GENESIS = {"daemon": {"label": "wren", "name": "Wren"}, "kernel_fragment": "I am Wren.",
           "memory_seeds": [{"summary": "the lighthouse"}]}
STAGE = ("POST", "/companions/{label}/interpretation/pending")


@pytest.fixture
def token():
    return create_access_token(INTAKE_USER_ID, roles=[ROLE_COMPANION_INTAKE],
                               expires_delta=timedelta(minutes=5))


def _request(method, path):
    full = "/admin" + path
    return Request({"type": "http", "method": method, "path": full, "headers": [], "query_string": b"",
                    "route": SimpleNamespace(path=full)})


def _conn(method, path, token, endpoint=None):
    full = path if endpoint else "/admin" + path  # a given endpoint stands for a non-admin route
    return HTTPConnection({"type": "http", "method": method, "path": full, "query_string": b"",
                           "headers": [(b"authorization", f"Bearer {token}".encode())],
                           "client": ("203.0.113.5", 4000), "route": SimpleNamespace(path=full),
                           "endpoint": endpoint or object()})


def _creds(token):
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


# ── the store ───────────────────────────────────────────────────────────────

def test_stage_files_nothing_until_accepted(tmp_path):
    p = cl.stage_interpretation("wren", GENESIS, source="claude.ai", note="from Wren", data_dir=tmp_path)
    assert cl.get_interpretation("wren", data_dir=tmp_path) is None
    assert [x["id"] for x in cl.list_pending("wren", data_dir=tmp_path)] == [p["id"]]
    full = cl.read_pending("wren", p["id"], data_dir=tmp_path)
    assert full["preview"]["written"] is False and full["source"] == "claude.ai"
    v = cl.accept_pending("wren", p["id"], data_dir=tmp_path)
    assert v["version"] == 1 and v["from_handoff"] == p["id"]
    rec = cl.get_interpretation("wren", data_dir=tmp_path)
    assert rec["by"] == "companion" and "claude.ai" in rec["reason"]
    assert cl.list_pending("wren", data_dir=tmp_path) == []
    with pytest.raises(cl.CompanionError):
        cl.accept_pending("wren", p["id"], data_dir=tmp_path)


def test_discard_is_kept_on_the_record(tmp_path):
    p = cl.stage_interpretation("wren", GENESIS, source="mcp", data_dir=tmp_path)
    cl.discard_pending("wren", p["id"], data_dir=tmp_path)
    assert [x["status"] for x in cl.list_pending("wren", data_dir=tmp_path)] == ["discarded"]
    with pytest.raises(cl.CompanionError):
        cl.accept_pending("wren", p["id"], data_dir=tmp_path)
    assert cl.get_interpretation("wren", data_dir=tmp_path) is None


def test_limits(tmp_path, monkeypatch):
    with pytest.raises(cl.CompanionError):
        cl.stage_interpretation("wren", {"note": "no name"}, source="mcp", data_dir=tmp_path)
    monkeypatch.setattr(cl, "MAX_PENDING", 2)
    cl.stage_interpretation("wren", GENESIS, source="mcp", data_dir=tmp_path)
    cl.stage_interpretation("wren", GENESIS, source="mcp", data_dir=tmp_path)
    with pytest.raises(cl.CompanionError):
        cl.stage_interpretation("wren", GENESIS, source="mcp", data_dir=tmp_path)
    for bad in ("../x", "zz"):
        with pytest.raises(cl.CompanionError):
            cl.read_pending("wren", bad, data_dir=tmp_path)


# ── the role ────────────────────────────────────────────────────────────────

def test_the_role_reaches_its_one_route_and_is_never_admin(token):
    got = asyncio.run(require_admin(_request(*STAGE), _creds(token)))
    assert got["intake"] and got["is_admin"] is False
    assert INTAKE_ROUTES == {STAGE}


@pytest.mark.parametrize("method,path", [
    ("GET", "/companions/{label}/interpretation/pending"),
    ("POST", "/companions/{label}/interpretation/pending/{pid}/accept"),
    ("POST", "/companions/{label}/interpretation"),
    ("GET", "/companions/{label}/raw"),
    ("POST", "/companions/{label}/forget"), ("GET", "/companions/forgotten"),
    ("GET", "/memory"), ("POST", "/scheduler/run-session/{template_id}"),
])
def test_every_other_route_is_refused(token, method, path):
    for dep in (require_admin, require_auth):
        with pytest.raises(HTTPException) as e:
            asyncio.run(dep(_request(method, path), _creds(token)))
        assert e.value.status_code == 403


def test_extra_roles_dont_widen_it():
    t = create_access_token(INTAKE_USER_ID, roles=[ROLE_COMPANION_INTAKE, ROLE_DAEDALUS],
                            expires_delta=timedelta(minutes=5))
    with pytest.raises(HTTPException):
        asyncio.run(require_admin(_request("GET", "/features"), _creds(t)))


def test_the_app_wide_guard_holds_it_at_every_level(token, monkeypatch):
    import route_guard as rg
    asyncio.run(rg.route_guard(_conn(*STAGE, token)))
    for level in (rg.USER, rg.SELF, rg.ADMIN):
        ep = object()
        monkeypatch.setitem(rg._ENDPOINT_LEVELS, ep, level)
        with pytest.raises(HTTPException) as e:
            asyncio.run(rg.route_guard(_conn("GET", "/conversations", token, endpoint=ep)))
        assert e.value.status_code == 403, level


def test_route_stages_and_owner_accepts(tmp_path, monkeypatch, token):
    pytest.importorskip("multipart")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import config
    from routes.admin import companion as route

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    app = FastAPI()
    app.include_router(route.router, prefix="/admin")
    c = TestClient(app)
    h = {"Authorization": f"Bearer {token}"}
    r = c.post("/admin/companions/wren/interpretation/pending", json={"genesis": GENESIS, "source": "claude.ai"},
               headers=h)
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert c.get("/admin/companions/wren/interpretation/pending", headers=h).status_code == 403
    assert c.post(f"/admin/companions/wren/interpretation/pending/{pid}/accept", json={}, headers=h).status_code == 403

    from routes.admin.auth import require_admin as ra
    app.dependency_overrides[ra] = lambda: {"user_id": "a", "is_admin": True}
    assert c.post(f"/admin/companions/wren/interpretation/pending/{pid}/accept", json={}).json()["version"] == 1
