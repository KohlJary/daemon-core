"""
Her lesson session (art_study/lessons.py; plan "Apelles: hands in GIMP, and the reveal",
item d514bb1d): today's lesson in front of her, painted by hand or skipped, her choice.
Started by the lesson timer as a wake, or by her (start_session lesson) on a day she wants it.
"""
from __future__ import annotations

from typing import Optional

TEMPLATE_ID = "lesson"


async def run_lesson_turn(runner, *, duration_minutes: int = 30, max_turns: int = 12,
                          focus: Optional[str] = None, why: Optional[str] = None, **turn_kwargs):
    from agent_loop.session import run_session_turn
    from art_study import lessons
    lesson = lessons.today_lesson()

    async def tool(a):
        return await lessons.handle(dict(a or {}))
    return await run_session_turn(
        runner, session_type=TEMPLATE_ID, additions=lessons.instructions(lesson),
        local_tools={"lesson": (lessons.TOOL, tool)},
        duration_minutes=duration_minutes, focus=focus or lesson, max_turns=max_turns,
        why=why or "it's time for my lesson",
        initial_message="Today's lesson.", **turn_kwargs)
