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



def test_chains_fields(booted_app, smoke_admin):
    """Chains reads only routes that don't seed: /admin/chains and /templates seed defaults on a
    GET, so the view uses the active chain alone."""
    daemons = _get(booted_app, smoke_admin, "/admin/daemons")["daemons"]
    assert daemons and {"id", "label", "name"} <= set(daemons[0])
    _, token = smoke_admin
    r = booted_app.get(f"/admin/chains/active?daemon_id={daemons[0]['id']}",
                       headers={"Authorization": f"Bearer {token}"})
    assert r.status_code in (200, 404), r.text[:200]  # 404: no active chain, which the view says
    if r.status_code == 200:
        chain = r.json()
        assert {"id", "name", "description", "token_estimate", "nodes", "updated_at"} <= set(chain)
        if chain["nodes"]:
            assert {"template_slug", "template_name", "template_category", "order_index", "enabled",
                    "locked", "conditions", "token_estimate"} <= set(chain["nodes"][0])

def test_every_route_the_tool_reads_refuses_a_non_admin(booted_app, smoke_user):
    _, token = smoke_user
    for path in ("/admin/features", "/admin/autonomy", "/admin/scheduler/budget",
                 "/admin/llm-config", "/admin/system/health", "/admin/users", "/admin/users/pending",
                 "/admin/scheduler/status", "/admin/scheduler/history", "/admin/scheduler/approvals",
                 "/admin/grimoire/status", "/admin/grimoire/spells", "/admin/grimoire/execution-log",
                 "/admin/chains/active?daemon_id=x"):
        for headers in ({}, {"Authorization": f"Bearer {token}"}):
            r = booted_app.get(path, headers=headers)
            assert r.status_code in (401, 403), (path, bool(headers), r.status_code)


def test_rhythm_fields(booted_app, smoke_admin):
    status = _get(booted_app, smoke_admin, "/admin/scheduler/status")
    assert {"enabled", "running", "is_idle", "system_tasks", "queues", "budget"} <= set(status)
    for q in status["queues"].values():
        assert {"pending", "running", "paused"} <= set(q)

    assert isinstance(_get(booted_app, smoke_admin, "/admin/scheduler/history?limit=20")["history"], list)
    approvals = _get(booted_app, smoke_admin, "/admin/scheduler/approvals")
    assert {"approvals", "count", "counts_by_type"} <= set(approvals)

    grimoire = _get(booted_app, smoke_admin, "/admin/grimoire/status")
    assert {"spells_loaded", "shadow_mode", "timer_spells_count"} <= set(grimoire)
    spells = _get(booted_app, smoke_admin, "/admin/grimoire/spells")
    assert spells, "the repo's spells should load"
    assert {"name", "priority", "cooldown_minutes", "tags", "trigger_count", "statement_count"} <= set(spells[0])
    detail = _get(booted_app, smoke_admin, f"/admin/grimoire/spells/{spells[0]['name']}")
    assert {"description", "triggers", "statements", "cooldown_remaining_seconds", "last_executed"} <= set(detail)
    assert {"type", "target", "condition"} <= set(detail["triggers"][0])
    source = _get(booted_app, smoke_admin, f"/admin/grimoire/spells/{spells[0]['name']}/source")
    assert isinstance(source["source"], str)
    assert isinstance(_get(booted_app, smoke_admin, "/admin/grimoire/execution-log?limit=30"), list)


TESTS_ROUTES = ("/testing/health", "/testing/run/tests", "/testing/run/history?limit=20",
                "/testing/drift/alerts?limit=20", "/testing/probes", "/testing/probes/history?limit=10")


def test_tests_fields(booted_app, smoke_admin):
    """Tests (layouts/operator/tests.oph) reads only routes that run nothing: no /run/quick (a GET
    that runs the fingerprint tests), no /fingerprint/current (it generates one)."""
    health = _get(booted_app, smoke_admin, "/testing/health")
    assert {"status", "baseline_set"} <= set(health)
    tests = _get(booted_app, smoke_admin, "/testing/run/tests")["tests"]
    assert tests and {"id", "name", "description", "category", "severity"} <= set(tests[0])
    assert isinstance(_get(booted_app, smoke_admin, "/testing/run/history?limit=20")["results"], list)
    assert isinstance(_get(booted_app, smoke_admin, "/testing/drift/alerts?limit=20")["alerts"], list)
    probes = _get(booted_app, smoke_admin, "/testing/probes")["probes"]
    assert probes and {"id", "category", "name", "description", "weight"} <= set(probes[0])
    # /probes/history used to be shadowed by /probes/{probe_id} and answered 404.
    assert isinstance(_get(booted_app, smoke_admin, "/testing/probes/history?limit=10")["results"], list)


def test_tests_routes_refuse_a_non_admin(booted_app, smoke_user):
    _, token = smoke_user
    for path in TESTS_ROUTES:
        for headers in ({}, {"Authorization": f"Bearer {token}"}):
            r = booted_app.get(path, headers=headers)
            assert r.status_code in (401, 403), (path, bool(headers), r.status_code)
