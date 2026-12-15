"""
A reference daemon's store never runs on its own (Kohl, 2026-12-15: "Ethics and all").

Reference daemons (benchmarks/reference_daemons.py) are invented daemons with
synthetic history, built for the subsystem ablations. Their stores carry
BENCHMARK_PERSON.json. Booting a data dir that has one with anything that starts
on its own is refused at startup, in a benchmark cell or anywhere else: no
scheduler, heartbeat, autonomous scheduling or agent-loop sessions, and no lever
that spends tokens unasked. They exist only while a cell runs a scenario.

The one exception is the Thymos tick (`thymos`): 'full' runs it as her live
vessel does, so the felt-state section can render. It calls no model, and a
cell's run time bounds it.

Autonomous actions a scenario asks for (a dream, a solo reflection) are its own
bounded steps, driven one at a time through the app's endpoints by the
benchmark driver; then the cell ends.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

MARK = "BENCHMARK_PERSON.json"
ALLOWED = {"thymos"}
ALWAYS_FORBIDDEN = {"agent_loop", "autonomous_scheduling", "heartbeat", "scheduler", "day_phases"}


class ReferenceStoreRefused(RuntimeError):
    pass


def is_reference_store(data_dir) -> bool:
    return (Path(data_dir) / MARK).exists()


def forbidden_on() -> List[str]:
    """Levers that are on and may not be, for a reference store."""
    import features
    out = []
    for name, lever in features.LEVERS.items():
        if name in ALLOWED:
            continue
        if name in ALWAYS_FORBIDDEN or lever.tags & {features.BACKGROUND, features.LLM}:
            if features.is_enabled(name):
                out.append(name)
    return sorted(out)


def check(data_dir=None) -> None:
    """Refuse to start a reference store with anything that runs on its own."""
    if data_dir is None:
        from config import DATA_DIR as data_dir
    if not is_reference_store(data_dir):
        return
    on = forbidden_on()
    if on:
        raise ReferenceStoreRefused(
            f"{data_dir} is a reference daemon's store (synthetic history), and it never runs on "
            f"its own; these levers are on: {', '.join(on)}. Turn them off (CASS_PROFILE=test).")
