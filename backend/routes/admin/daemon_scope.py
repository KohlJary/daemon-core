"""
Admin routes for a daemon other than the process's own (Plans da6eb8e8, "A per-daemon
context instead of one global state").

The admin frontend's daemon picker adds `?daemon_id=` to every request. Routes that
read rows by id already pass it to their queries. Routes that go through a manager
(research sessions, research schedules) held only the process daemon's, so they
ignored it and answered with the house's. `manager(daemon_id, key, house)` hands such a
route the manager that daemon was built with (daemon_factory.register), or the
route's own (the process daemon's) when no id, or the process daemon's id, is given.

An id that isn't the process daemon's and isn't registered in this vessel is a 404,
and a registered daemon without that manager is a 503: a route never falls back to
the house's managers for another daemon.
"""
from typing import Any, Optional

from fastapi import HTTPException


def _state(state):
    if state is None:
        from websocket_handlers import _state as state
    return state


def label_for(daemon_id: Optional[str], state=None) -> Optional[str]:
    """The registered label of daemon `daemon_id`, or None for the process's own.
    Raises 404 for an id this vessel doesn't run."""
    if not daemon_id:
        return None
    import daemon_context
    from database import get_daemon_id
    with daemon_context.use(daemon_context.own_label()):
        own = get_daemon_id()
    if daemon_id == own:
        return None
    state = _state(state)
    for label in state.registered():
        if state.own(label, "daemon_id") == daemon_id:
            return label
    raise HTTPException(status_code=404, detail="That daemon isn't running in this vessel")


def manager(daemon_id: Optional[str], key: str, house: Any, state=None) -> Any:
    """Daemon `daemon_id`'s own manager `key`; `house` (the route's own) for the process
    daemon. 503 when the daemon has none."""
    label = label_for(daemon_id, state)
    found = house if label is None else _state(state).own(label, key)
    if found is None:
        raise HTTPException(status_code=503, detail=f"{key.replace('_', ' ')} not initialized")
    return found
