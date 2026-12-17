"""The plugin role (plan "Babelr as the daemon frontend", 4005faa9): a Babelr
daemon panel reads what it needs, GET only, held to PLUGIN_ROUTES at every
level, and every call is logged."""
import asyncio
import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

import config
import route_guard as rg
from auth import PLUGIN_USER_ID, ROLE_ADMIN, ROLE_PLUGIN, create_access_token
from routes.admin.auth import PLUGIN_ROUTES, require_admin
from tests.test_companion_intake import _conn, _creds, _request


@pytest.fixture
def token():
    return create_access_token(PLUGIN_USER_ID, roles=[ROLE_PLUGIN], display_name="daemon-panel",
                               expires_delta=timedelta(minutes=5))


@pytest.fixture
def log(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    path = tmp_path / "plugin_access.jsonl"
    return lambda: [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_the_list_is_get_only():
    assert PLUGIN_ROUTES and all(m == "GET" for m, _ in PLUGIN_ROUTES)


def test_its_routes_pass_the_guard_and_are_logged(token, log):
    conn = _conn("GET", "/lately", token)
    asyncio.run(rg.route_guard(conn))
    assert conn.scope["cass_user_id"] == PLUGIN_USER_ID
    assert log() == [{**log()[0], "plugin": "daemon-panel", "method": "GET", "route": "/lately",
                      "allowed": True}]


@pytest.mark.parametrize("level", [rg.USER, rg.SELF, rg.ADMIN])
def test_everything_else_is_refused_at_every_level_and_logged(token, log, monkeypatch, level):
    ep = object()
    monkeypatch.setitem(rg._ENDPOINT_LEVELS, ep, level)
    with pytest.raises(HTTPException) as e:
        asyncio.run(rg.route_guard(_conn("GET", "/conversations", token, endpoint=ep)))
    assert e.value.status_code == 403
    assert log()[-1]["allowed"] is False and log()[-1]["route"] == "/conversations"


def test_a_write_to_a_listed_path_is_refused(token, log):
    with pytest.raises(HTTPException) as e:
        asyncio.run(rg.route_guard(_conn("POST", "/wakes", token)))
    assert e.value.status_code == 403


def test_extra_roles_dont_widen_it(log):
    both = create_access_token(PLUGIN_USER_ID, roles=[ROLE_PLUGIN, ROLE_ADMIN], expires_delta=timedelta(minutes=5))
    with pytest.raises(HTTPException) as e:
        asyncio.run(rg.route_guard(_conn("GET", "/self-model", both)))
    assert e.value.status_code == 403


def test_a_routes_own_require_admin_holds_it_too(token, log):
    ok = asyncio.run(require_admin(_request("GET", "/thymos/state"), _creds(token)))
    assert ok["plugin"] and not ok["is_admin"]
    with pytest.raises(HTTPException) as e:
        asyncio.run(require_admin(_request("GET", "/self-model"), _creds(token)))
    assert e.value.status_code == 403


def test_every_listed_route_exists():
    """A typo in the list would silently reach nothing: each entry is a real GET."""
    pytest.importorskip("slowapi")  # walks main_sdk, which needs the full runtime deps (CI "full" job)
    from main_sdk import app  # noqa: F401  heavy, but the only way to see every mounted route
    from route_guard import iter_mounted_routes  # flattens FastAPI's lazily-included routers (0.16x+)
    mounted = {(m, p[len("/admin"):] if p.startswith("/admin/") else p) for m, p, _, _ in iter_mounted_routes(app)}
    assert PLUGIN_ROUTES <= mounted, PLUGIN_ROUTES - mounted
