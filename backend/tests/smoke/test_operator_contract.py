"""
The operator tool's first views (operator-frontend/, Plans 5a2d9d07) read these admin routes.

Each test boots the real app under CASS_PROFILE=test and checks that the fields the tool reads
are there, so a route change that would blank a view fails here instead of in a browser. The
field lists mirror operator-frontend/src/api.ts; change both together.
"""


def _get(app, admin, path):
    _, token = admin
    r = app.get(path, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, (path, r.status_code, r.text[:200])
    return r.json()


def test_bar_and_levers_fields(booted_app, smoke_admin):
    features = _get(booted_app, smoke_admin, "/admin/features")
    assert isinstance(features["profile"], str)
    row = features["levers"][0]
    assert {"name", "enabled", "source", "default", "env_var", "tags", "description", "where"} <= set(row)

    autonomy = _get(booted_app, smoke_admin, "/admin/autonomy?log=20")
    assert {"stopped", "all_stopped", "calls_per_hour", "log"} <= set(autonomy)

    budget = _get(booted_app, smoke_admin, "/admin/scheduler/budget")
    assert {"daily_budget_usd", "total_spent", "total_remaining", "by_category"} <= set(budget)


def test_spend_fields(booted_app, smoke_admin):
    config = _get(booted_app, smoke_admin, "/admin/llm-config?days=1")
    assert config["call_sites"], "no call sites listed"
    site = config["call_sites"][0]
    assert {"call_site", "effective", "pinned", "pinned_reason", "override", "usage"} <= set(site)
    assert {"calls", "input_tokens", "output_tokens", "cost_usd"} <= set(site["usage"])
    assert isinstance(config["other_usage"], dict)

    health = _get(booted_app, smoke_admin, "/admin/system/health")
    assert {"status", "components"} <= set(health)


def test_users_fields(booted_app, smoke_admin):
    users = _get(booted_app, smoke_admin, "/admin/users")["users"]
    me = next(u for u in users if u["id"] == smoke_admin[0])
    assert {"id", "display_name", "created_at", "is_admin", "has_password"} <= set(me)

    pending = _get(booted_app, smoke_admin, "/admin/users/pending")
    assert isinstance(pending["users"], list)


def test_every_route_the_tool_reads_refuses_a_non_admin(booted_app, smoke_user):
    _, token = smoke_user
    for path in ("/admin/features", "/admin/autonomy", "/admin/scheduler/budget",
                 "/admin/llm-config", "/admin/system/health", "/admin/users", "/admin/users/pending"):
        for headers in ({}, {"Authorization": f"Bearer {token}"}):
            r = booted_app.get(path, headers=headers)
            assert r.status_code in (401, 403), (path, bool(headers), r.status_code)
