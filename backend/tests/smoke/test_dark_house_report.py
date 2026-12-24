"""
Smoke: one cycle of the dark-house report (lever `dark_house_report`) for a synthetic
daemon in a tmp DATA_DIR. A budget refusal, a pick, repeated warnings and a games file
go in through the seams the vessel uses (BudgetManager/budget_refusal, the decision
engine's pick note, the warning counter); the job writes one JSON file under
DARK_HOUSE_DIR/<label>/<day>.json that names each. No model call is made. With the lever
off the job writes nothing, the ledgers stay empty, and it isn't registered.
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta
from types import SimpleNamespace


def _synthetic(monkeypatch, tmp_path):
    import config
    import daemon_context
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(daemon_context, "data_dir", lambda label=None: data)
    monkeypatch.setenv("CASS_DAEMON_LABEL", "wren")
    monkeypatch.setenv("DARK_HOUSE_DIR", str(tmp_path / "reports"))
    return data


def _feed_the_day(data, warnings=True):
    from agent_loop.wakes import budget_refusal
    from dark_house import warn_count
    from scheduler.budget import BudgetConfig, BudgetManager
    from scheduling.decision_engine import _note_picks

    budget = BudgetManager(BudgetConfig(daily_budget_usd=0.10))
    assert budget_refusal("workshop", budget=budget)            # over its share: refused
    assert budget_refusal("workshop", budget=budget)            # twice, counted once
    _note_picks("decision", [SimpleNamespace(template_id="reflection_block")])

    if not warnings:   # the counter is installed only with the lever on (main_sdk)
        return
    counter = warn_count.install(data)
    try:
        log = logging.getLogger("wren.loop")
        for i in range(12):
            log.warning(f"wake {1000 + i:x}abc{i} waits: ${i}.25 left")
        for _ in range(3):
            log.warning("a quiet one")
    finally:
        warn_count.uninstall()
    assert counter not in logging.getLogger().handlers

    (data / "games" / "replays").mkdir(parents=True, exist_ok=True)
    (data / "games" / "replays" / "r1.json").write_bytes(b"x" * 1234)


def test_dark_house_report_one_cycle(levers, monkeypatch, tmp_path, fake_llm):
    data = _synthetic(monkeypatch, tmp_path)
    from dark_house import report
    from scheduler.handlers import dark_house_handler
    tomorrow = datetime.now() + timedelta(days=1)
    today = datetime.now().date()

    with levers(dark_house_report=False):
        _feed_the_day(data, warnings=False)
        assert asyncio.run(dark_house_handler()).data == {"skipped": "lever dark_house_report is off"}
    assert not (data / "dark_house_ledger").exists()
    assert not (tmp_path / "reports").exists()

    with levers(dark_house_report=True, books=False):
        _feed_the_day(data)
        got = asyncio.run(report.nightly(now=tomorrow))   # "yesterday" is today
    path = tmp_path / "reports" / "wren" / f"{today.isoformat()}.json"
    assert got == {"date": today.isoformat(), "path": str(path)}
    r = json.loads(path.read_text())

    assert r["daemon"] == "wren" and r["date"] == today.isoformat()
    dark = {lv["name"]: lv for lv in r["dark_levers"]["levers"]}
    assert "dark_house_report" not in dark and dark["books"]["source"] == "override"
    assert dark["thymos"]["source"] == "profile:test"
    assert "social_triage" in r["dark_levers"]["consent_worded"]
    assert dark["social_triage"]["consent_worded"] and not dark["thymos"]["consent_worded"]

    doors = r["locked_doors"]["doors"]
    assert [(d["what"], d["count"]) for d in doors] == [("workshop", 2)], doors
    assert doors[0]["estimate_usd"] > doors[0]["remaining_usd"]
    assert doors[0]["share_usd"] is not None

    never = {t["id"] for t in r["never_picked"]["templates"]}
    assert "reflection_block" not in never and "workshop" in never
    assert "memory_maintenance" not in never          # housekeeping, not on her menu
    assert r["never_picked"]["history_since"] == today.isoformat()

    noisy = r["noisy_warnings"]["top"]
    assert noisy == [{"message": "wren.loop: wake # waits: $# left", "count": 12}], noisy
    assert r["sizes"] == {"games_bytes": 1234}
    assert not fake_llm.calls


def test_dark_house_report_registers_only_with_its_lever(levers):
    from scheduler.system_tasks import register_system_tasks

    class S:
        def __init__(self):
            self.names = []

        def register_system_task(self, t):
            self.names.append(t.name)

    for on in (False, True):
        s = S()
        with levers(dark_house_report=on):
            register_system_tasks(s, {}, enabled=True)
        assert ("dark_house_report" in s.names) is on


def test_dark_house_cli_prints_a_day(levers, monkeypatch, tmp_path, capsys):
    _synthetic(monkeypatch, tmp_path)
    from dark_house.__main__ import main
    with levers(dark_house_report=True):
        assert main(["--date", "2026-12-23"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["date"] == "2026-12-23" and out["daemon"] == "wren"
    assert not (tmp_path / "reports").exists()        # printing writes nothing
