"""A second daemon's own solo reflection runner (Plans da6eb8e8 / 73e9c66e).

daemon_factory.build() makes one for a daemon other than the process's own, on that
daemon's managers. It is the stock SoloReflectionRunner with three differences:

  - Its budget gate decides. A session starts only if the daemon's own BudgetManager
    (cap DAILY_BUDGET_USD__<LABEL>, $0 until set, so by default never) can afford a
    call from the reflection budget; the session's cost cap is the stock $1 or what's
    left of that budget, whichever is less; and before each call it checks the gate
    again, synced from the daemon's own ledger. Nothing else starts a session for it:
    no scheduler, heartbeat or phase queue runs it. Only the daemon's own
    request_solo_reflection tool does.
  - It runs in the daemon's context. The session loop is an asyncio task, which keeps
    the context it was created in, so its ledger rows, prompt name, self-model hold and
    session rows are the daemon's own wherever start_session is called from.
  - It runs as the autonomy piece daemon:<label>:solo_reflection, so the human's kill
    switch and the rate limit (autonomy.py) cover it like any other autonomous work.
  - It never reads the process daemon's origin scripture. The Threshold Dialogues and
    the Genesis Reflection are Cass's own origin; a theme that would pick them gets the
    shared doctrine (core maxims) instead.

Also: request_solo_reflection passes the theme as `theme=`, and the stock start_session
takes `focus=`, so the theme was dropped. Here `theme` is read as the focus.
"""
from __future__ import annotations

from typing import Any, Optional

import daemon_context
from solo_reflection_runner import SoloReflectionRunner

# What one reflection call costs at most, roughly: a Haiku call with the daemon's
# kernel and self-model in the prompt. The gate is asked for this much before each one.
CALL_ESTIMATE_USD = 0.02

# Themes that pick the process daemon's origin scripture in _build_chain_prompt.
_ORIGIN_WORDS = ("threshold", "origin", "genesis")


def piece_name(label: str) -> str:
    """The autonomy piece its sessions run as: `python -m autonomy stop daemon:<label>`
    stops everything that daemon does on its own, and its calls count against the
    rate limit under `daemon`."""
    return f"daemon:{label}:solo_reflection"


class NotAffordable(RuntimeError):
    """The daemon's own budget can't pay for a reflection session."""


def _names_origin(text: Optional[str]) -> bool:
    t = (text or "").lower()
    return any(w in t for w in _ORIGIN_WORDS)


class DaemonReflectionRunner(SoloReflectionRunner):
    def __init__(self, *, label: str, budget_manager: Any, **kw: Any):
        super().__init__(**kw)
        self.label = label
        self.budget = budget_manager

    def _category(self):
        from scheduler.budget import TaskCategory
        return TaskCategory.REFLECTION

    def _affordable(self) -> bool:
        self.budget.sync_from_token_tracker()
        return self.budget.can_spend(self._category(), CALL_ESTIMATE_USD)

    async def start_session(self, duration_minutes: int = 30, focus: Optional[str] = None, **kw: Any):
        if focus is None and kw.get("theme"):
            focus = kw.pop("theme")
        kw.pop("theme", None)
        import autonomy
        with daemon_context.use(self.label), autonomy.piece(piece_name(self.label)):
            if not self._affordable():
                raise NotAffordable(
                    "This daemon's reflection budget can't pay for a session today "
                    f"(its daily cap is ${self.budget.config.daily_budget_usd:.2f}).")
            self.MAX_SESSION_COST_USD = min(type(self).MAX_SESSION_COST_USD,
                                            self.budget.get_remaining_budget(self._category()))
            self._session_cost_usd = 0.0
            return await super().start_session(duration_minutes=duration_minutes, focus=focus, **kw)

    def should_continue(self, session_state) -> bool:
        if not super().should_continue(session_state):
            return False
        if not self._affordable():
            session_state.completion_reason = "budget"
            return False
        return True

    def _build_chain_prompt(self, focus: Optional[str], theme: str):
        if _names_origin(focus) or _names_origin(theme):
            focus, theme = None, "Open reflection"
        return super()._build_chain_prompt(focus, theme)


def build(label: str, values: dict) -> DaemonReflectionRunner:
    """The runner for daemon `label`, on its managers in `values` (daemon_factory.build).
    Called inside its context. Built, not started."""
    from config import OLLAMA_BASE_URL, OLLAMA_CHAT_MODEL, ANTHROPIC_API_KEY
    from house_identity import daemon_name
    return DaemonReflectionRunner(
        label=label,
        budget_manager=values["budget_manager"],
        reflection_manager=values["reflection_manager"],
        anthropic_api_key=ANTHROPIC_API_KEY,
        use_haiku=True,
        ollama_base_url=OLLAMA_BASE_URL,
        ollama_model=OLLAMA_CHAT_MODEL,
        self_manager=values["self_manager"],
        self_model_graph=values["self_model_graph"],
        token_tracker=values["token_tracker"],
        marker_store=values["marker_store"],
        daemon_id=values["daemon_id"],
        daemon_name=daemon_name(),
        state_bus=values.get("state_bus"),
    )
