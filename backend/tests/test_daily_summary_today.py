"""The dashboard's today card (outside audit, 2026-12-24): journals were the lifetime total and
commits were GitHub's 7-day star change. Journals are now today's; commits and goals are absent."""
import asyncio
from datetime import date, timedelta
from pathlib import Path

import pytest


@pytest.mark.unit
def test_memory_source_counts_journals_written_today(test_db):
    from database import get_db
    from sources.memory_source import MemoryQueryableSource as MemorySource
    with get_db() as conn:
        did = conn.execute("SELECT id FROM daemons LIMIT 1").fetchone()["id"]
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        for i, (day, created) in enumerate([(yesterday, f"{today}T03:00:00"), (yesterday, f"{yesterday}T03:00:00"),
                                            (yesterday, f"{yesterday}T02:00:00")]):
            conn.execute("INSERT INTO journals (id, daemon_id, date, content, created_at) VALUES (?,?,?,?,?)",
                         (f"j{i}", did, day, "words", created))
    value = asyncio.run(MemorySource(did)._query_all()).value
    assert value["total_journals"] == 3 and value["journals_today"] == 1


@pytest.mark.unit
def test_daily_summary_has_no_stand_in_numbers():
    # Read the source: importing graphql_schema needs strawberry, which the
    # fast CI job leaves out. The assertions are the same.
    src = Path(__file__).resolve().parents[1].joinpath("graphql_schema.py").read_text()
    i = src.index("async def daily_summary")
    body = src[i:src.index("def actions", i)]
    assert "stars_7d" not in body and "total_journals" not in body
