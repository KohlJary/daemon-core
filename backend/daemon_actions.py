"""A second daemon's own action registry (Plans 73e9c66e / da6eb8e8).

The process daemon's registry (scheduler.actions.get_action_registry) is one global,
on main_sdk's managers and its GenericSessionRunner, and an action that is a Heartbeat
job runs as that job, on the process daemon's budget gate. Another daemon's queued
work can't go there. `build(label, values)` makes it a registry of its own:

  - An allowlist, OTHER_DAEMON_ACTIONS. Only actions whose handlers touch nothing but
    the managers handed to them are in it: its own self-model observations, insights
    and growth edges, and its own goals (rows under its id). Everything else (sessions
    on the shared runner, research, world, web, outreach, email, art study, RSS,
    Wonderland, creative, journals and dreams) answers "not one this daemon can run".
  - session.reflection runs on its own reflection runner (daemon_reflection_runner):
    its own budget gate is asked before the session and before every call, so at the
    $0 default it says so and spends nothing. It waits for the session to end, so the
    work unit records what it cost.
  - Its managers are its own (daemon_factory.build's values); no runners are shared.
  - It never runs an action as a Heartbeat job, and every action runs in its context.
  - The feature levers still apply, as for every action.

Nothing ticks a second daemon's phase queue yet, and the queue holds its work until
the daemon's own Synkratos is running (scheduling/phase_queue.py), so building this
starts nothing.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import daemon_context
from scheduler.actions import ActionRegistry, ActionResult

OTHER_DAEMON_ACTIONS = frozenset({
    "self.add_observation",
    "self.record_insight",
    "self.update_growth_edge",
    "goals.create",
    "goals.start",
    "goals.progress",
    "goals.complete",
    "goals.abandon",
    "session.reflection",
})


class DaemonActionRegistry(ActionRegistry):
    def __init__(self, label: str):
        super().__init__()
        self.label = label

    def _heartbeat_job(self, action_id: str):
        return None

    async def execute(self, action_id: str, duration_minutes: Optional[int] = None,
                      **kwargs) -> ActionResult:
        if action_id not in self._definitions:
            return ActionResult(success=False,
                                message=f"{action_id} is not one this daemon can run")
        with daemon_context.use(self.label):
            return await super().execute(action_id, duration_minutes=duration_minutes, **kwargs)


async def _reflection_action(context: Dict[str, Any]) -> ActionResult:
    """A solo reflection session on the daemon's own runner, paid from its own gate."""
    from daemon_reflection_runner import NotAffordable
    runner = context["managers"].get("reflection_runner")
    if runner is None:
        return ActionResult(success=False, message="no reflection runner of its own")
    try:
        session = await runner.start_session(duration_minutes=context["duration_minutes"],
                                             focus=context.get("focus"))
    except NotAffordable as e:
        return ActionResult(success=False, message=str(e), data={"abort_sequence": True})
    except RuntimeError as e:   # one already running
        return ActionResult(success=False, message=str(e))
    if runner._current_task is not None:
        await runner._current_task
    return ActionResult(success=True, message="Reflection session finished",
                        cost_usd=getattr(runner, "_session_cost_usd", 0.0),
                        data={"session_id": getattr(session, "id", None)})


def build(label: str, values: Dict[str, Any]) -> DaemonActionRegistry:
    """Daemon `label`'s registry, on its managers in `values` (daemon_factory.build)."""
    registry = DaemonActionRegistry(label)
    registry.load_definitions()
    registry._definitions = {k: v for k, v in registry._definitions.items()
                             if k in OTHER_DAEMON_ACTIONS}
    registry.set_managers({k: v for k, v in values.items()
                           if k not in ("create_tool_context", "tool_executors")})
    registry.register_handler("session.reflection", _reflection_action)
    return registry
