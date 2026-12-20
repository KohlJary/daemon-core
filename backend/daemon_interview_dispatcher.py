"""A second daemon's own interview dispatcher (Plans da6eb8e8 / 73e9c66e).

daemon_factory.build() makes one for a daemon other than the process's own. It is the
stock InterviewDispatcher with these differences:

  - Its budget gate decides, before every call. Each prompt sent to a model is one
    call; before it, the daemon's own BudgetManager (cap DAILY_BUDGET_USD__<LABEL>, $0
    until set, so by default never) is synced from the daemon's own ledger and asked
    for that call's worst case: the prompt's length in tokens, generously counted, plus
    the protocol's whole max_tokens out, at the model's listed price. A call the gate
    won't pay for is recorded as a refused response and the rest of that model's
    interview stops. The gate counts interviews.dispatch (daemon_factory sets
    BudgetConfig.also_counts), so each answer's real cost is in the next check.
  - A model whose price isn't listed (token_tracker.COST_PER_1M_TOKENS) is refused,
    since the gate can't know what it would cost. A local model (ollama) costs nothing
    but still goes through the gate, which at $0 refuses even that.
  - Models are interviewed one after another, not all at once, so each check sees the
    spend before it.
  - It runs in the daemon's context (its ledger, its answers in its own interview
    folder) and as the autonomy piece daemon:<label>:interview, so the human's kill
    switch and the rate limit cover it.

Nothing starts it but the daemon's own run_interview tool. Nothing calls the factory
outside tests, so nothing changes for the process daemon.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import daemon_context
from interviews.dispatch import InterviewDispatcher, ModelConfig

# Budget bucket interview spend lands in: the ledger files interviews.dispatch rows
# under "interviews", which budget_category_for puts in SYSTEM.
_CATEGORY = "system"


def piece_name(label: str) -> str:
    """The autonomy piece its interviews run as (`python -m autonomy stop daemon:<label>`)."""
    return f"daemon:{label}:interview"


class NotAffordable(RuntimeError):
    """The daemon's own budget can't pay for the next interview call."""


def call_estimate_usd(config: ModelConfig, messages: List[Dict], system_prompt: Optional[str],
                      max_tokens: Optional[int]) -> Optional[float]:
    """Worst case for one call in USD, or None when the model's price isn't listed.
    Input counted at one token per 3 characters (generous for English), output as the
    whole max_tokens (4096 when the protocol doesn't say, the dispatcher's default)."""
    from token_tracker import _price, estimate_cost
    chars = len(system_prompt or "") + sum(len(str(m.get("content", ""))) for m in messages)
    if config.provider == "ollama":
        return 0.0
    if _price(config.provider, config.model_id) is None:
        return None
    return estimate_cost(config.provider, config.model_id, chars // 3 + 1, max_tokens or 4096)


class DaemonInterviewDispatcher(InterviewDispatcher):
    def __init__(self, *, label: str, budget_manager: Any, **kw: Any):
        super().__init__(**kw)
        self.label = label
        self.budget = budget_manager

    def _category(self):
        from scheduler.budget import TaskCategory
        return TaskCategory(_CATEGORY)

    async def _call_model(self, config: ModelConfig, messages: List[Dict],
                          system_prompt: Optional[str] = None, max_tokens: int = None,
                          temperature: float = None) -> Dict:
        estimate = call_estimate_usd(config, messages, system_prompt, max_tokens)
        if estimate is None:
            raise NotAffordable(f"{config.model_id} has no listed price, so this daemon's "
                                "budget can't pay for it.")
        self.budget.sync_from_token_tracker()
        if not self.budget.can_spend(self._category(), estimate):
            raise NotAffordable(
                f"This daemon's budget can't pay for the next call (about ${estimate:.4f}; "
                f"its daily cap is ${self.budget.config.daily_budget_usd:.2f}).")
        return await super()._call_model(config, messages, system_prompt, max_tokens, temperature)

    async def run_interview(self, protocol, model_config: ModelConfig) -> Dict:
        result = await super().run_interview(protocol, model_config)
        # The stock loop records each failed prompt and goes on; once the gate says no,
        # every later prompt would only be refused too, so say so once and stop there.
        for i, r in enumerate(result["responses"]):
            if r.get("error") and _is_refusal(r["error"]):
                result["budget_refused"] = r["error"]
                result["responses"] = result["responses"][:i + 1]
                if not any(x.get("response") for x in result["responses"]):
                    result["error"] = r["error"]   # nothing answered: reported, not saved
                break
        return result

    async def run_interview_batch(self, protocol, model_configs: List[ModelConfig] = None) -> List[Dict]:
        import autonomy
        from interviews.dispatch import DEFAULT_MODELS
        configs = list(model_configs if model_configs is not None else DEFAULT_MODELS)
        out = []
        with daemon_context.use(self.label), autonomy.piece(piece_name(self.label)):
            for config in configs:
                try:
                    out.append(await self.run_interview(protocol, config))
                except Exception as e:  # as the stock batch reports a model that failed
                    out.append({"model_name": config.name, "model_id": config.model_id,
                                "provider": config.provider, "protocol_id": protocol.id,
                                "protocol_version": protocol.version, "responses": [],
                                "error": str(e)})
        return out


def _is_refusal(error: str) -> bool:
    return "budget can't pay" in error


def build(label: str, values: dict) -> DaemonInterviewDispatcher:
    """The dispatcher for daemon `label`, on its budget gate (daemon_factory.build).
    Called inside its context. Built; it calls nothing until run_interview."""
    import os
    from config import OLLAMA_BASE_URL, ANTHROPIC_API_KEY
    return DaemonInterviewDispatcher(
        label=label,
        budget_manager=values["budget_manager"],
        anthropic_api_key=ANTHROPIC_API_KEY,
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        ollama_base_url=OLLAMA_BASE_URL,
    )
