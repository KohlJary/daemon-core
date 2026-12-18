"""
Smoke: one cycle of the books job (lever `books`) against the fake LLM: a day's
session log becomes the daemon's daily book in its data folder. The job isn't
registered, and writes nothing, with the lever off.
"""
import asyncio
import json
from datetime import datetime, timedelta


def test_books_job_runs_one_cycle(fake_llm, levers, tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    import daemon_context
    monkeypatch.setattr(daemon_context, "data_dir", lambda: tmp_path)
    y = (datetime.now() - timedelta(days=1)).date()
    d = tmp_path / "session_logs" / "reflection" / y.isoformat()
    d.mkdir(parents=True)
    (d / "1_s1.json").write_text(json.dumps({"session_id": "s1", "session_type": "reflection",
                                             "summary": "Sat with the week's questions."}))
    fake_llm.queue_text("I sat with the week's questions.")

    import books
    from scheduler.handlers import books_handler
    with levers(books=False):
        assert asyncio.run(books_handler()).data == {"skipped": "lever books is off"}
    with levers(books=True):
        result = asyncio.run(books_handler())
    assert result.success, result.message
    assert "I sat with the week's questions." in books.daily_path(y, tmp_path).read_text()


def test_books_job_registers_only_with_its_lever(levers):
    from scheduler.system_tasks import register_system_tasks

    class S:
        def __init__(self):
            self.names = []

        def register_system_task(self, t):
            self.names.append(t.name)

    for on in (False, True):
        s = S()
        with levers(books=on):
            register_system_tasks(s, {}, enabled=True)
        assert ("books" in s.names) is on
