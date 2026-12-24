"""Fast tests for the dark-house ledgers and warning counter (dark_house/)."""
import json
import logging
from datetime import date, datetime, timedelta

import pytest


@pytest.fixture
def data(monkeypatch, tmp_path):
    import daemon_context
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: tmp_path)
    return tmp_path


def test_heartbeat_gate_refusal_is_recorded_under_the_work(levers, data):
    from dark_house import ledger
    from heartbeat.gate import BudgetGate
    from heartbeat.registry import Every, Work
    from scheduler.budget import BudgetConfig, BudgetManager, TaskCategory
    gate = BudgetGate(BudgetManager(BudgetConfig(daily_budget_usd=0.10)))
    work = Work(name="agent_loop.wake.workshop", run=lambda: None, trigger=Every(60),
                budget_class=TaskCategory.CURIOSITY, estimated_cost_usd=0.50)
    with levers(dark_house_report=True):
        assert not gate.check(work).allowed
    rows = ledger.refusals(date.today().isoformat(), data)
    assert [(r["what"], r["category"], r["count"]) for r in rows] == [
        ("agent_loop.wake.workshop", "curiosity", 1)]


def test_synkratos_blocked_task_is_named_and_counted(levers, data):
    import asyncio
    from dark_house import ledger
    from scheduler.budget import BudgetConfig, BudgetManager, TaskCategory
    from scheduler.core import Synkratos, TaskPriority, create_task

    async def handler():
        return None
    s = Synkratos(budget_manager=BudgetManager(BudgetConfig(daily_budget_usd=0.10)))
    task = create_task(name="pricey", category=TaskCategory.RESEARCH, priority=TaskPriority.LOW,
                       handler=handler, interval_seconds=60, estimated_cost_usd=5.0)
    s.register_system_task(task)
    from datetime import timezone
    now = datetime.now(timezone.utc)
    task.next_run = now - timedelta(seconds=1)
    with levers(dark_house_report=True):
        for _ in range(3):
            asyncio.run(s._check_system_tasks(now))
    rows = ledger.refusals(date.today().isoformat(), data)
    assert [(r["what"], r["count"]) for r in rows] == [("pricey", 3)]


def test_warning_counter_keeps_the_day_across_a_restart(tmp_path):
    from dark_house import warn_count
    try:
        warn_count.install(tmp_path)
        for i in range(6):
            logging.getLogger("x").warning(f"id {i}")
        warn_count.uninstall()               # a restart
        warn_count.install(tmp_path)
        for i in range(6):
            logging.getLogger("x").warning(f"id {i + 10}")
        logging.getLogger("x").info("not a warning")
    finally:
        warn_count.uninstall()
    assert warn_count.top(date.today().isoformat(), tmp_path) == [("x: id #", 12)]


def test_normalize_strips_ids_and_numbers_but_keeps_words():
    from dark_house.warn_count import normalize
    a = normalize("m", "wake 3f9a2c1b for 550e8400-e29b-41d4-a716-446655440000 took 12.5s")
    b = normalize("m", "wake 77d01e2a for 123e4567-e89b-12d3-a456-426614174000 took 3s")
    assert a == b == "m: wake # for # took #s"
    assert normalize("m", "deadbeef cafe facade") == "m: deadbeef cafe facade"


def test_prune_drops_files_past_the_window(data):
    from dark_house import ledger
    d = ledger.ledger_dir(data)
    d.mkdir()
    old = (date.today() - timedelta(days=ledger.KEEP_DAYS + 1)).isoformat()
    for name in (f"picks-{old}.jsonl", f"refusals-{old}.json", f"picks-{date.today()}.jsonl"):
        (d / name).write_text("")
    assert ledger.prune(data_dir=data) == 2
    assert [p.name for p in d.iterdir()] == [f"picks-{date.today()}.jsonl"]


def test_consent_worded_levers_are_found():
    from dark_house.report import consent_worded
    import features
    found = {n for n, lv in features.LEVERS.items() if consent_worded(n, lv.description)}
    assert {"social_triage", "five_drives", "books", "dream_integration",
            "unbidden_memory", "agent_loop_chat"} <= found
    assert not found & {"thymos", "scheduler", "dark_house_report", "person_lookup_presets"}


def test_report_write_lands_under_the_label(levers, data, monkeypatch, tmp_path):
    monkeypatch.setenv("CASS_DAEMON_LABEL", "wren")
    monkeypatch.setenv("DARK_HOUSE_DIR", str(tmp_path / "out"))
    from dark_house import report
    with levers(dark_house_report=True):
        p = report.write(date(2026, 12, 23), data)
    assert p == tmp_path / "out" / "wren" / "2026-12-23.json"
    assert json.loads(p.read_text())["schema"] == report.SCHEMA
