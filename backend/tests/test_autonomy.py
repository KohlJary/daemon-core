"""The human's hand on autonomous work: STOP without a restart, a rate limit, a plain-text log,
and nothing a turn someone started ever runs into (autonomy.py; plan "A stranger can run a
daemon", phase 2)."""
import asyncio

import pytest

import autonomy


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(autonomy, "_dir", lambda: tmp_path / "autonomy")
    monkeypatch.delenv("AUTONOMY_CALLS_PER_HOUR", raising=False)
    autonomy._calls.clear()
    autonomy._stop_cache.update(mtime=None, path=None, names=frozenset())
    yield tmp_path / "autonomy"
    autonomy._calls.clear()


def log_lines(home):
    p = home / "log.txt"
    return p.read_text().splitlines() if p.exists() else []


def test_a_turn_someone_started_is_never_refused_or_logged(home):
    autonomy.main(["stop"])
    assert autonomy.current() is None
    assert autonomy.refuse("journal") is None
    assert log_lines(home) == []


def test_stop_takes_effect_and_go_resumes_without_a_restart(home):
    with autonomy.piece("heartbeat:job_daily_journal"):
        assert autonomy.refuse("journal") is None
        autonomy.main(["stop", "heartbeat"])
        why = autonomy.refuse("journal")
        assert why and "stopped" in why and "'heartbeat'" in why
        autonomy.main(["go", "heartbeat"])
        assert autonomy.refuse("journal") is None
    assert not (home / "STOP").exists()


def test_stopping_one_piece_leaves_the_others(home):
    autonomy.main(["stop", "session:research"])
    with autonomy.piece("session:research"):
        assert autonomy.refuse("x")
    with autonomy.piece("session:reflection"):
        assert autonomy.refuse("x") is None
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x") is None


def test_an_outer_piece_stopped_stops_what_runs_inside_it(home):
    autonomy.main(["stop", "heartbeat"])
    with autonomy.piece("heartbeat:job_x"), autonomy.piece("session:wonderland"):
        assert autonomy.refuse("x")


def test_all_stops_everything_and_go_with_no_name_clears_it(home):
    autonomy.main(["stop", "session:a"])
    autonomy.main(["stop"])
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x")
    autonomy.main(["go"])
    with autonomy.piece("thymos"):
        assert autonomy.refuse("x") is None


def test_the_rate_limit_comes_from_the_environment_only(home, monkeypatch):
    monkeypatch.setenv("AUTONOMY_CALLS_PER_HOUR", "2")
    with autonomy.piece("heartbeat:a"):
        assert autonomy.refuse("x") is None
    with autonomy.piece("heartbeat:b"):          # one count for every heartbeat job
        assert autonomy.refuse("x") is None
        why = autonomy.refuse("x")
        assert why and "2 calls this hour" in why
    with autonomy.piece("thymos"):               # another piece, its own count
        assert autonomy.refuse("x") is None
    assert not any(n for n in dir(autonomy) if n.startswith("set_"))


def test_full_has_no_limit_of_its_own_and_fresh_has_sixty(home, monkeypatch):
    monkeypatch.setenv("CASS_PROFILE", "full")
    assert autonomy.calls_per_hour() == 0
    monkeypatch.delenv("CASS_PROFILE")
    assert autonomy.calls_per_hour() == 60


def test_the_log_is_plain_text_with_who_what_and_refusals(home, monkeypatch):
    monkeypatch.setenv("AUTONOMY_CALLS_PER_HOUR", "1")
    with autonomy.piece("spell:social_care"):
        autonomy.refuse("reach_out.social")
        autonomy.refuse("reach_out.social")
    autonomy.main(["stop"])
    with autonomy.piece("thymos"):
        autonomy.refuse("thymos.x")
    lines = log_lines(home)
    assert "spell:social_care  llm  reach_out.social" in lines[0]
    assert "limited llm" in lines[1]
    assert "thymos  stopped llm" in lines[2]


def test_llm_caller_refuses_inside_a_stopped_piece_and_runs_outside(home, fake_llm):
    import llm_caller
    autonomy.main(["stop"])
    with autonomy.piece("heartbeat:job_daily_journal"):
        resp = asyncio.run(llm_caller.call_llm("memory.journal_entry", user_prompt="x"))
        assert resp.error and "stopped" in resp.error
        with pytest.raises(RuntimeError, match="stopped"):
            asyncio.run(llm_caller.create_message("memory.journal_entry", max_tokens=10,
                                                  messages=[{"role": "user", "content": "x"}]))
    assert fake_llm.calls == []
    fake_llm.queue_text("hi")
    resp = asyncio.run(llm_caller.call_llm("memory.journal_entry", user_prompt="x"))
    assert resp.error is None and len(fake_llm.calls) == 1


def test_the_piece_follows_into_tasks_it_starts(home):
    autonomy.main(["stop", "session"])

    async def inner():
        return autonomy.refuse("x")

    async def outer():
        with autonomy.piece("session:wonderland"):
            return await asyncio.create_task(inner())

    assert asyncio.run(outer())


def test_her_workspace_tools_cant_reach_the_stop_file_or_the_log(tmp_path):
    """No self-widening: the files that hold her limits sit beside her workspace, not in it."""
    from agent_loop.workspace import Workspace
    ws = Workspace(root=tmp_path / "workspace")
    (tmp_path / "workspace").mkdir()
    for rel in ("../autonomy/STOP", "../autonomy/log.txt", str(tmp_path / "autonomy" / "STOP")):
        assert ws.resolve(rel) is None, rel


def test_the_stop_file_and_log_are_never_inside_her_workspace():
    from agent_loop.workspace import default_root
    assert not autonomy.stop_path().resolve().is_relative_to(default_root().resolve())
    assert not autonomy.log_path().resolve().is_relative_to(default_root().resolve())


def test_the_file_routes_and_read_tools_cant_reach_them_either():
    """path_policy (the /files routes, read_file, list_directory) allows DATA_DIR, but not the
    human's autonomy directory inside it."""
    from path_policy import PathNotAllowed, check_path
    from config import DATA_DIR
    from pathlib import Path
    for rel in ("autonomy", "autonomy/STOP", "autonomy/log.txt"):
        with pytest.raises(PathNotAllowed):
            check_path(str(Path(DATA_DIR) / rel))


def test_a_task_started_as_a_piece_keeps_its_name(home):
    autonomy.main(["stop", "conversation_observation"])

    async def loop():
        await asyncio.sleep(0)
        return autonomy.current(), autonomy.refuse("x")

    async def boot():
        return await autonomy.start("conversation_observation", loop())

    name, why = asyncio.run(boot())
    assert name == "conversation_observation" and why
    assert autonomy.current() is None


def test_status_reads_stop_limit_and_log(home):
    assert autonomy.status() == {"stopped": [], "all_stopped": False,
                                 "calls_per_hour": autonomy.DEFAULT_CALLS_PER_HOUR, "log": []}
    autonomy.main(["stop", "journal"])
    for i in range(5):
        autonomy.note("journal", f"line {i}")
    s = autonomy.status(3)
    assert s["stopped"] == ["journal"] and s["all_stopped"] is False
    assert len(s["log"]) == 3 and s["log"][-1].endswith("line 4")
    autonomy.main(["stop"])
    assert autonomy.status(0)["all_stopped"] is True
    assert autonomy.status(0)["log"] == []
    assert (home / "STOP").read_text().split() == ["all", "journal"]  # status wrote nothing
