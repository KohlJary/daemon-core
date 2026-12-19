# Operator

The operator tool: a fresh app for whoever runs a house, replacing admin-frontend view by view
(Plans 5a2d9d07, "Babelr as the daemon frontend", phase 6). The drawings it's built from are in
[`admin-frontend/layouts/operator/`](../admin-frontend/layouts/operator/). Everything that's the
daemon's own (its day, feelings, self-model, goals, journals, dreams, notes about people) goes to
Babelr's daemon plugins, not here.

## What's built

| View | State | Reads |
|---|---|---|
| Shell (bar, nav, sign-in, access screen) | built | `/admin/features`, `/admin/autonomy?log=0`, `/admin/scheduler/budget`, `POST /admin/auth/login` |
| Levers | built, read-only | `/admin/features`, `/admin/autonomy?log=20` |
| Spend | built, read-only | `/admin/llm-config?days=N`, `/admin/scheduler/budget`, `/admin/system/health` |
| Users | built, read-only | `/admin/users`, `/admin/users/pending` |
| Rhythm | built, read-only | `/admin/scheduler/{status,approvals,history}`, `/admin/grimoire/{status,spells,spells/{name},spells/{name}/source,execution-log}` |
| Chains | built, read-only, no preview | `/admin/daemons`, `/admin/chains/active?daemon_id=` (not `/admin/chains` or `/templates`: those seed defaults on a GET) |
| Tests | built, read-only, no run button | `/testing/{health,run/tests,run/history,drift/alerts,probes,probes/history}` (not `/testing/run/quick`, a GET that runs tests, or `/fingerprint/current`, which generates one). Probe scores only, never the daemon's answers |
| Retrieval | drawn, not built | says where its page still is in admin-frontend |

**Nothing here writes**, apart from signing in. Lever writes and pressing STOP are deliberately
not offered (see the calls on the Plans item). Changing a call site's model, approving or
rejecting a user, setting passwords, pausing a category, answering an approval and casting a spell
are still done in admin-frontend; each view says so. So is the chain preview, which assembles the
daemon's identity and retrieved memories (whether the operator sees those is a call on the item).

It takes an admin login and keeps the token in `sessionStorage` (gone when the tab closes). A
401 or 403 from any route shows the access screen instead of a half-empty view.

## Run it

```bash
npm install
npm run dev                                  # http://localhost:5180, proxies /admin and /testing to :8000
VESSEL_URL=http://127.0.0.1:8299 npm run dev # point it at another vessel
npm test                                     # the views' logic (vitest)
npm run build                                # typecheck and build to dist/
```

Nothing serves `dist/` yet; deploying it beside or instead of admin-frontend is a later step.

## Kept in step with the vessel

`src/api.ts` lists the fields each view reads.
`backend/tests/smoke/test_operator_contract.py` boots the real app under `CASS_PROFILE=test` and
checks those routes still serve them, and that every one refuses a non-admin. Change both together.
