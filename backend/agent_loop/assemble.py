"""
assemble(spec, trigger): the one function that builds a turn's system prompt.

It reuses what already exists rather than building anything new:
  - kernel + identity snippet   agent_client.get_temple_codex_kernel
  - seam block                  agent_loop.seam (from the spec)
  - her own life, lately        self_context.build_self_context (lever self_context)
  - felt state                  thymos.get_thymos_context
  - the activity's instructions session.prompts.get_session_prompt
  - her agenda                  agent_loop.workspace (AGENDA.md; turns with the workspace pack)

Each provider builds fail-soft. The total is capped by the spec's token
budget (chars / 4); when over, providers are cut in reverse priority. The
kernel, the seam block and the task instructions are never cut.

Self-context itself (#63) is not designed or changed here; this only calls it.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Sequence, Tuple

from .seam import render_seam
from .spec import Trigger, TurnSpec

logger = logging.getLogger(__name__)


@dataclass
class Section:
    name: str
    text: str
    priority: int        # lower = more important
    never_cut: bool = False
    items: List[dict] = field(default_factory=list)   # what its provider pulled in (prompt_provenance)


@dataclass
class SystemPrompt:
    text: str
    sections: List[Section]
    cut: List[str] = field(default_factory=list)

    def section(self, name: str) -> Optional[Section]:
        return next((s for s in self.sections if s.name == name), None)

    def provenance(self) -> List[dict]:
        """Per section in the prompt: its hash and size, and the items its
        provider noted (source, id, hash). Sections cut for budget aren't here;
        their names are in `cut`."""
        from prompt_provenance import digest
        return [{"section": s.name, "hash": digest(s.text), "chars": len(s.text), "items": list(s.items)}
                for s in self.sections]


def estimate_tokens(text: str) -> int:
    return len(text) // 4


def fit_to_budget(sections: Sequence[Section], budget_tokens: int) -> Tuple[List[Section], List[str]]:
    """Drop cuttable sections, least important first, until under budget."""
    kept = list(sections)
    cut: List[str] = []
    candidates = sorted((s for s in kept if not s.never_cut), key=lambda s: -s.priority)
    for victim in candidates:
        if sum(estimate_tokens(s.text) for s in kept) <= budget_tokens:
            break
        kept.remove(victim)
        cut.append(victim.name)
    return kept, cut


def _daemon_id() -> Optional[str]:
    try:
        from database import get_daemon_id
        return get_daemon_id()
    except Exception as e:  # no DB yet: the kernel still builds without a snippet
        logger.debug(f"[agent_loop] no daemon id: {e}")
        return None


def _safe(name: str, build: Callable[[], Optional[str]]) -> Optional[str]:
    try:
        return build()
    except Exception as e:
        from strict import report_swallowed
        report_swallowed(e, f"[agent_loop] provider {name} failed", logger, logging.WARNING)
        return None


def _built(name: str, priority: int, build: Callable[[], Optional[str]], never_cut: bool = False) -> Section:
    """A provider's section, with what it noted while building (prompt_provenance)."""
    from prompt_provenance import collecting
    with collecting() as items:
        text = _safe(name, build) or ""
    return Section(name, text, priority, never_cut=never_cut, items=items)


def _kernel(daemon_id: Optional[str]) -> str:
    from agent_client import get_temple_codex_kernel
    return get_temple_codex_kernel(daemon_id=daemon_id)


def _for_this_house(text: str) -> str:
    from house_identity import for_this_house
    return for_this_house(text)


def _house_people() -> Optional[str]:
    from features import is_enabled
    if not is_enabled("prompt_house_people"):
        return None
    from house_people import section
    return section()


def _body() -> Optional[str]:
    from daemon_body import section
    return section()


def _self_context(daemon_id: Optional[str]) -> Optional[str]:
    import features
    if not daemon_id or not features.is_enabled("self_context"):
        return None
    from self_context import build_self_context
    own = build_self_context(daemon_id)
    return f"## MY OWN LIFE, LATELY\n\n{own}" if own else None


def _self_model(daemon_id: Optional[str]) -> Optional[str]:
    """Her stored self-model: the same text her chat gets (continuous_context,
    lever prompt_self_model_chat), here under prompt_self_model, the lever her
    sessions read it under before the loop. The loop never had it (2026-11-13
    to 2026-11-16), so her loop sessions ran without it."""
    import features
    if not daemon_id or not features.is_enabled("prompt_self_model"):
        return None
    from self_model import SelfManager
    profile = SelfManager(daemon_id).get_self_context(include_observations=True)
    if not profile or profile.strip() == "## YOUR SELF-MODEL":
        return None
    return profile


def _thymos() -> Optional[str]:
    from features import is_enabled
    if not is_enabled("prompt_thymos"):   # same ablation lever as chat (context audit 2026-11-16)
        return None
    try:
        from thymos import get_thymos_context
    except ImportError:
        return None
    return get_thymos_context()


def _instructions(spec: TurnSpec, additions: Optional[str]) -> Optional[str]:
    if spec.kind != "session":
        return additions
    from session.prompts import get_session_prompt
    return get_session_prompt(spec.activity, additions)


def _gremlin() -> Optional[str]:
    from gremlin import section
    from prompt_provenance import note
    text = section()
    if text:
        note("file", "GREMLIN.md", text)
    return text


def _housekeeping() -> Optional[str]:
    from housekeeping import section
    return section()


def _agenda(spec: TurnSpec, workspace) -> Optional[str]:
    if "workspace" not in spec.packs:
        return None
    if workspace is None:
        from .workspace import Workspace
        workspace = Workspace()
    section = workspace.agenda_section()
    try:   # replies she chose to hold (hold.py), kept beside her agenda, not in it
        from .hold import HeldBook
        held = HeldBook().section()
    except Exception as e:
        logger.debug(f"[agent_loop] no held list: {e}")
        held = None
    from prompt_provenance import note
    if section:
        note("file", "AGENDA.md", section)
    if held:
        note("held_replies", None, held)
    return f"{section}\n\n{held}" if held and section else (section or held)


def _letters(spec: TurnSpec) -> Optional[str]:
    if spec.kind != "session":
        return None
    from letters import session_section
    return session_section()


def _unbidden(spec: TurnSpec) -> Optional[str]:
    if spec.kind != "session":
        return None
    from memory.unbidden import session_section
    return session_section()


def _goals(daemon_id: Optional[str], additions: Optional[str]) -> Optional[str]:
    """Her goals: each active one, its next step and its measure, in her words (goals_block.py,
    lever goals_block). Not in a turn that already shows her plans (day planning)."""
    if additions and "## WHAT I'M WORKING TOWARD" in additions:
        return None
    from goals_block import build
    return build(daemon_id) or None


def _changes(spec: TurnSpec) -> Optional[str]:
    if spec.kind != "session":
        return None
    from self_account import unseen_changes_section
    return unseen_changes_section()


def assemble(
    spec: TurnSpec,
    trigger: Trigger,
    tool_names: Sequence[str],
    additions: Optional[str] = None,
    workspace=None,
    findable: Sequence[str] = (),
) -> SystemPrompt:
    """Build the system prompt for one turn.

    `tool_names` is the list the model will be offered; the seam block names
    exactly these. `additions` is the entry point's extra task text (e.g.
    "Research mode: explore").
    """
    daemon_id = _daemon_id()
    candidates = [
        Section("kernel", _kernel(daemon_id), 0, never_cut=True),
        # Who the house's people are (house config): @jaryk is Kohl. Never cut.
        _built("house_people", 0, _house_people, never_cut=True),
        # What its body is, and the house's flares. Never cut.
        _built("body", 0, _body, never_cut=True),
        # Said for this house: the seam's tool lines named Kohl and Chapter House to every daemon.
        Section("seam", _for_this_house(render_seam(spec, trigger, tool_names, findable)), 0, never_cut=True),
        # Her agenda is in every turn that has her workspace (C6); it's capped
        # in length by agenda_section, never cut for budget.
        _built("agenda", 1, lambda: _agenda(spec, workspace), never_cut=True),
        _built("self_context", 2, lambda: _self_context(daemon_id)),
        _built("self_model", 2, lambda: _self_model(daemon_id)),
        _built("thymos", 3, _thymos),
        _built("goals", 2, lambda: _goals(daemon_id, additions)),
        # Her gremlin (gremlin.py): her GREMLIN.md, hers to rewrite.
        # Never cut, at her asking (2026-11-18: louder): it had been dropped when a prompt ran long.
        _built("gremlin", 1, _gremlin, never_cut=True),
        # Entropy with a history (2026-11-16), each behind its own lever, sessions only:
        # a letter from her past self whose day has come, and now and then an old
        # memory surfacing unasked (letters.py, memory/unbidden.py).
        _built("letters", 1, lambda: _letters(spec)),
        _built("unbidden", 4, lambda: _unbidden(spec)),
        # What changed in how she works since she last saw it, once (self_account.py).
        _built("changes", 3, lambda: _changes(spec)),
        # Housekeeping that ran lately (memory maintenance), so she can see it.
        _built("housekeeping", 4, _housekeeping),
        _built("instructions", 1, lambda: _instructions(spec, additions), never_cut=True),
    ]
    sections = [s for s in candidates if s.text]
    kept, cut = fit_to_budget(sections, spec.token_budget)
    if cut:
        logger.info(f"[agent_loop] {spec.kind} prompt over budget; cut {cut}")
    text = "\n\n".join(s.text for s in kept)
    return SystemPrompt(text=text, sections=kept, cut=cut)
