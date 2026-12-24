"""
Budget Manager - Global spend tracking for autonomous activities.

Tracks and enforces spending limits across all task categories,
integrating with TokenTracker for actual spend data.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, Any, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


# --- What the budget gate counts (#64) --------------------------------------
# Before #64, only some LLM calls wrote to the token ledger; the gate below
# (can_spend, via sync_from_token_tracker) counted those. #64 records every
# routed call, so dreams, sessions, art study, Wonderland and the rest now
# land in the ledger too. Counting them would quietly tighten the budget
# (most fall into SYSTEM, 10% of the daily budget) and defer system tasks
# such as idle summarization and the daily journal on busy days.
#
# So the gate counts what it counted before: rows with no call site (written
# directly, as all rows were before #64) and rows from the call sites below,
# which recorded their usage before #64. Everything else is still in the
# ledger and on the admin Model Routing page, just not in can_spend().
#
# Kohl's switch: set COUNT_ALL_LEDGER_SPEND = True to have the gate count all
# recorded spend (and revisit the allocations when doing so).
COUNT_ALL_LEDGER_SPEND = False

BUDGET_COUNTED_CALL_SITES = frozenset({
    "title_generation",
    "identity_snippet",
    "narrative.extraction",
    "memory.summary_chunk",
    "memory.working_summary",
    "memory.journal_entry",
    "memory.observation_extraction",
    "per_user_journal",
    "opinion_extraction",
    "research_journal",
    "intention_review",
    "world_awareness_journal",
    "art_choice.choose_subject",
    "art_choice.see_painting",
    "wiki.resynthesis",
    "wiki.resynthesis_validation",
    "session.legacy",
    # Agent-loop sessions (2026-11-17): the loop's sessions replaced the
    # legacy runner, whose spend counted, but logged as session.generic,
    # which didn't. Each session files its rows under its run's budget class
    # (agent_loop.session.ledger_category), so they land in its own bucket,
    # not SYSTEM.
    "session.generic",
    # Reactive sessions (world_events.py, 2026-11-24): with no override of their
    # own they log as session.generic (counted above); with one, as this.
    "session.reactive",
})


def counts_toward_budget(call_site: Optional[str]) -> bool:
    """Whether a ledger row's spend counts in the budget gate."""
    return COUNT_ALL_LEDGER_SPEND or call_site is None or call_site in BUDGET_COUNTED_CALL_SITES


class TaskCategory(Enum):
    """Categories of scheduled tasks."""
    SYSTEM = "system"           # Crontab-style recurring (github, summarization)
    RESEARCH = "research"       # Wiki research, exploration
    REFLECTION = "reflection"   # Solo contemplation, synthesis
    GROWTH = "growth"           # Growth edge work
    CURIOSITY = "curiosity"     # Self-directed questions
    TRIGGERED = "triggered"     # Event-driven (future)
    MESSAGE = "message"         # Chat handling (future)


def share_usd_from_env(env=None) -> Dict["TaskCategory", float]:
    """BUDGET_SHARE_USD_<CATEGORY>=<dollars> for any category; unset or unreadable is ignored."""
    import os
    env = os.environ if env is None else env
    out = {}
    for c in TaskCategory:
        raw = env.get(f"BUDGET_SHARE_USD_{c.value.upper()}")
        if raw in (None, ""):
            continue
        try:
            out[c] = max(0.0, float(raw))
        except ValueError:
            logger.warning(f"BUDGET_SHARE_USD_{c.value.upper()}={raw!r} isn't a number; ignored")
    return out


@dataclass
class BudgetConfig:
    """Configuration for budget management."""
    daily_budget_usd: float = 5.0
    emergency_reserve: float = 0.5  # Always keep this available for critical tasks
    # A $0 cap refuses everything, a $0 estimate included (Plans 73e9c66e). Off
    # for the house's own gate, as before; on for another daemon's
    # (daemon_factory), whose unset cap means it can't spend at all.
    closed_at_zero: bool = False
    # Call sites this gate counts on top of BUDGET_COUNTED_CALL_SITES. Empty for the
    # house's own gate, as before; another daemon's counts interviews.dispatch, the
    # spend its own interview dispatcher makes (daemon_interview_dispatcher).
    also_counts: frozenset = frozenset()
    # A share set in dollars instead of a fraction of the day (BUDGET_SHARE_USD_<CATEGORY>,
    # e.g. BUDGET_SHARE_USD_CURIOSITY=5). Kohl, 2026-12-24: curiosity and reflection to $5 "and
    # see how much we actually spend": their estimates were the whole share, so sessions
    # starved. The day's total (daily_budget_usd) still caps everything.
    share_usd: Dict[TaskCategory, float] = field(default_factory=lambda: share_usd_from_env())

    # Category allocations (should sum to ≤1.0)
    # Remaining budget after allocations goes to emergency reserve
    allocations: Dict[TaskCategory, float] = field(default_factory=lambda: {
        TaskCategory.SYSTEM: 0.10,      # 10% for system tasks
        TaskCategory.RESEARCH: 0.30,    # 30% for research
        TaskCategory.REFLECTION: 0.20,  # 20% for reflection
        TaskCategory.GROWTH: 0.15,      # 15% for growth
        TaskCategory.CURIOSITY: 0.15,   # 15% for curiosity
        TaskCategory.TRIGGERED: 0.05,   # 5% for triggered
        TaskCategory.MESSAGE: 0.05,     # 5% for messages
    })


class BudgetManager:
    """
    Tracks and enforces spending across all autonomous activities.

    Integrates with TokenTracker for actual spend data.
    Resets daily at local midnight (CASS_TIMEZONE; was UTC until 2026-11-17).
    """

    def __init__(self, config: BudgetConfig = None, token_tracker=None):
        self.config = config or BudgetConfig()
        self.tracker = token_tracker

        # Daily spend tracking by category
        self._spend_by_category: Dict[TaskCategory, float] = {
            cat: 0.0 for cat in TaskCategory
        }
        self._last_reset: Optional[datetime] = None
        self._reset_if_new_day()

    def _reset_if_new_day(self) -> bool:
        """Reset spend tracking if it's a new day (local time, the ledger's
        clock; 2026-11-17, was UTC). Returns True if reset occurred."""
        now = datetime.now()
        today = now.date()

        if self._last_reset is None or self._last_reset.date() < today:
            self._spend_by_category = {cat: 0.0 for cat in TaskCategory}
            self._last_reset = now
            logger.info(f"Budget reset for new day: {today}")
            return True
        return False

    def _closed(self) -> bool:
        """A closed_at_zero gate with no cap: nothing passes, not even $0."""
        return self.config.closed_at_zero and self.config.daily_budget_usd <= 0

    def get_category_budget(self, category: TaskCategory) -> float:
        """Get the total daily budget for a category."""
        if category in self.config.share_usd:
            return self.config.share_usd[category]
        allocation = self.config.allocations.get(category, 0.0)
        return self.config.daily_budget_usd * allocation

    def get_remaining_budget(self, category: TaskCategory) -> float:
        """Get remaining budget for a category today."""
        self._reset_if_new_day()
        total = self.get_category_budget(category)
        spent = self._spend_by_category.get(category, 0.0)
        return max(0.0, total - spent)

    def get_total_remaining(self) -> float:
        """Get total remaining budget across all categories."""
        self._reset_if_new_day()
        total_spent = sum(self._spend_by_category.values())
        return max(0.0, self.config.daily_budget_usd - total_spent)

    def can_spend(self, category: TaskCategory, estimated_usd: float) -> bool:
        """
        Check if a task can be run within budget.

        Args:
            category: The task category
            estimated_usd: Estimated cost of the task

        Returns:
            True if the task can be run within category and global budgets
        """
        self._reset_if_new_day()

        if self._closed():
            import gates
            gates.record("budget", f"{category.value} task (${estimated_usd:.4f})",
                         why="no daily budget set")
            _note_refusal(category, estimated_usd, "no daily budget set", 0.0, 0.0)
            return False

        # Check category budget
        remaining = self.get_remaining_budget(category)
        if estimated_usd > remaining:
            logger.debug(
                f"Budget check failed for {category.value}: "
                f"estimated ${estimated_usd:.4f} > remaining ${remaining:.4f}"
            )
            import gates
            gates.record("budget", f"{category.value} task (${estimated_usd:.4f})",
                         why="over the daily budget")
            _note_refusal(category, estimated_usd, "over its category's share", remaining,
                          self.get_category_budget(category))
            return False

        # Check global budget (with emergency reserve)
        available = self.get_total_remaining() - self.config.emergency_reserve
        if estimated_usd > available:
            logger.debug(
                f"Global budget check failed: "
                f"estimated ${estimated_usd:.4f} > available ${available:.4f}"
            )
            import gates
            gates.record("budget", f"{category.value} task (${estimated_usd:.4f})",
                         why="over the daily budget")
            _note_refusal(category, estimated_usd, "over the day's total (less the reserve)",
                          available, self.get_category_budget(category))
            return False

        return True

    def record_spend(self, category: TaskCategory, actual_usd: float) -> None:
        """
        Record actual spend after task completion.

        Args:
            category: The task category
            actual_usd: Actual cost incurred
        """
        self._reset_if_new_day()
        self._spend_by_category[category] = (
            self._spend_by_category.get(category, 0.0) + actual_usd
        )
        logger.debug(
            f"Recorded spend: ${actual_usd:.4f} for {category.value}, "
            f"total today: ${self._spend_by_category[category]:.4f}"
        )

    def get_budget_status(self) -> Dict[str, Any]:
        """
        Get full budget status for monitoring.

        Returns:
            Dict with daily budget, spend by category, remaining amounts
        """
        self._reset_if_new_day()
        # Sync from token tracker to get latest spend data
        self.sync_from_token_tracker()

        status = {
            "daily_budget_usd": self.config.daily_budget_usd,
            "emergency_reserve": self.config.emergency_reserve,
            "last_reset": self._last_reset.isoformat() if self._last_reset else None,
            "total_spent": sum(self._spend_by_category.values()),
            "total_remaining": self.get_total_remaining(),
            "by_category": {},
        }

        for category in TaskCategory:
            cat_budget = self.get_category_budget(category)
            cat_spent = self._spend_by_category.get(category, 0.0)
            status["by_category"][category.value] = {
                "budget": cat_budget,
                "spent": cat_spent,
                "remaining": max(0.0, cat_budget - cat_spent),
                "allocation_pct": self.config.allocations.get(category, 0.0) * 100,
            }

        return status

    def use_emergency_reserve(self, amount_usd: float) -> bool:
        """
        Use emergency reserve for critical tasks.

        Should only be called for CRITICAL priority tasks.
        Returns True if reserve was available and used.
        """
        if self._closed() or amount_usd > self.config.emergency_reserve:
            return False

        # Record against SYSTEM category but allow exceeding normal limits
        self._spend_by_category[TaskCategory.SYSTEM] = (
            self._spend_by_category.get(TaskCategory.SYSTEM, 0.0) + amount_usd
        )
        logger.warning(f"Used ${amount_usd:.4f} from emergency reserve")
        return True

    def sync_from_token_tracker(self) -> None:
        """
        Sync spend data from token_tracker for today.

        Only counts autonomous activities (NOT chat).
        Maps token_tracker categories to TaskCategory.
        """
        if not self.tracker:
            return

        self._reset_if_new_day()

        # Get today's summary from token tracker
        # Local midnight: ledger timestamps are naive local time. (Until
        # 2026-11-17 this was UTC midnight, so from 20:00 to midnight EDT the
        # gate counted none of the day's spend.)
        today_start = datetime.now().replace(
            hour=0, minute=0, second=0, microsecond=0
        )

        try:
            # Same window and records as get_summary(start_date=today_start),
            # filtered to the spend the gate counts (see BUDGET_COUNTED_CALL_SITES).
            by_category: Dict[str, Dict[str, float]] = {}
            for record in self.tracker.get_records(start_date=today_start, limit=100000):
                site = record.get("call_site")
                if not (counts_toward_budget(site) or site in self.config.also_counts):
                    continue
                cat = record.get("category", "unknown")
                entry = by_category.setdefault(cat, {"cost": 0.0})
                entry["cost"] += record.get("estimated_cost_usd") or 0

            # Reset and repopulate from token tracker (ledger category ->
            # TaskCategory by budget_category_for; chat is left out)
            new_spend = {cat: 0.0 for cat in TaskCategory}

            for tracker_cat, data in by_category.items():
                task_cat = budget_category_for(tracker_cat)
                if task_cat:
                    new_spend[task_cat] += data.get("cost", 0.0)

            self._spend_by_category = new_spend

            total = sum(new_spend.values())
            if total > 0:
                logger.debug(f"Synced spend from token_tracker: ${total:.4f}")

        except Exception as e:
            logger.warning(f"Failed to sync from token_tracker: {e}")


# Ledger (token_tracker) categories -> TaskCategory, for the budget. Used by
# BudgetManager.sync_from_token_tracker and by Heartbeat's measured charging
# (#62), so both put a ledger row's spend in the same bucket.
# A session template's category -> the budget it spends from (the phase
# queue's map, scheduling/phase_queue.py). Shared so wakes (and sessions she
# starts from chat) spend where her planned sessions of that kind do.
TEMPLATE_BUDGET = {
    "reflection": "reflection", "research": "research", "growth": "growth", "curiosity": "curiosity",
    "creative": "curiosity", "artstudy": "curiosity", "rss": "research", "system": "growth",
}


def _note_refusal(category: "TaskCategory", estimate: float, why: str,
                  remaining: float, share: Optional[float]) -> None:
    """A refusal into the dark-house ledger (lever dark_house_report; never raises)."""
    try:
        from dark_house.ledger import record_refusal
        record_refusal(category.value, estimate, why=why, remaining_usd=remaining, share_usd=share)
    except Exception as e:
        logger.debug(f"[budget] refusal not in the dark-house ledger: {e}")


def budget_for_template(category: Optional[str]) -> "TaskCategory":
    return TaskCategory(TEMPLATE_BUDGET.get(category or "", "reflection"))


LEDGER_CATEGORY_MAP = {
    "research": TaskCategory.RESEARCH,
    "reflection": TaskCategory.REFLECTION,
    "summarization": TaskCategory.SYSTEM,
    "internal": TaskCategory.SYSTEM,
    "synthesis": TaskCategory.REFLECTION,
    "growth_edge": TaskCategory.GROWTH,
    "growth": TaskCategory.GROWTH,
    "triggered": TaskCategory.TRIGGERED,
    "curiosity": TaskCategory.CURIOSITY,
    "dream": TaskCategory.SYSTEM,
    "journal": TaskCategory.SYSTEM,
}


def budget_category_for(ledger_category: Optional[str]) -> Optional[TaskCategory]:
    """The budget bucket a ledger row's spend goes in, or None if it isn't
    autonomous spend. "chat" is user-driven, so it is left out; an unknown
    category goes to SYSTEM; rows recorded as "unknown" are left out."""
    if ledger_category == "daedalus":
        # ask_daedalus (daedalus_bridge): Claude Code answering her questions.
        # Kept out of her buckets for now (Kohl, 2026-11-18); its own daily
        # question cap bounds it, and its real cost is in the ledger.
        return None
    if ledger_category in ("chat", "session"):
        # "session": agent-loop session rows from before 2026-11-17, filed
        # under the call site's prefix; uncounted then, so left out now (new
        # session rows carry their run's budget class instead).
        return None
    task_cat = LEDGER_CATEGORY_MAP.get(ledger_category)
    if task_cat:
        return task_cat
    if ledger_category not in ("unknown",):
        return TaskCategory.SYSTEM
    return None
