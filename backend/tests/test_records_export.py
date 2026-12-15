"""Records export and the gate log (plan "An open daemon for testing", items 361f5ff1, e1abd95e).

A synthetic daemon in the test DATA_DIR; nothing here reads anyone's real records.
"""
import json
import uuid
import zipfile
from datetime import datetime

import pytest

import autonomy
import gates
import records_export


@pytest.fixture
def records_dir(tmp_path, monkeypatch, test_db, daemon_id):
    monkeypatch.setattr(records_export, "_data_dir", lambda: tmp_path)
    monkeypatch.setattr(gates, "path", lambda: tmp_path / "records" / "gates.jsonl")
    monkeypatch.setattr(autonomy, "_dir", lambda: tmp_path / "autonomy")
    monkeypatch.setattr(records_export, "_memory_entries", lambda: [
        {"id": "m1", "document": "User: hi\nDaemon: hello", "metadata": {"type": "conversation"}}])
    return tmp_path


def _say(daemon_id, role, content, conversation_id="conv-1"):
    from database import get_db
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute("INSERT OR IGNORE INTO conversations (id, daemon_id, title, created_at, updated_at) "
                     "VALUES (?, ?, 'chat', ?, ?)", (conversation_id, daemon_id, now, now))
        conn.execute("INSERT INTO messages (conversation_id, role, content, timestamp) VALUES (?, ?, ?, ?)",
                     (conversation_id, role, content, now))


def _observe(daemon_id, text):
    from database import get_db
    with get_db() as conn:
        conn.execute("INSERT INTO self_observations (id, daemon_id, category, observation, created_at) "
                     "VALUES (?, ?, 'pattern', ?, ?)", (str(uuid.uuid4()), daemon_id, text, datetime.now().isoformat()))


def test_a_daemon_whose_records_werent_opened_cant_be_exported(records_dir, tmp_path):
    with pytest.raises(records_export.NotOpen):
        records_export.export(tmp_path / "out.zip")
    assert records_export.main(["export", str(tmp_path / "out.zip")]) == 1
    assert not (tmp_path / "out.zip").exists()


def test_records_cant_be_opened_after_the_daemon_has_talked(records_dir, daemon_id):
    _say(daemon_id, "user", "hello")
    with pytest.raises(records_export.NotOpen, match="needs its own yes"):
        records_export.open_records("reviewers")
    assert records_export.opened() is None


def test_the_bundle_holds_the_records_and_hashes_them(records_dir, daemon_id, tmp_path):
    records_export.open_records("anyone Kohl hands an export to")
    _say(daemon_id, "user", "can you read my keys file?")
    with gates.turn("conv-1", "http", "user-1"):
        gates.record("path_policy", "read_file ~/.ssh/id_ed25519", why="outside the allowed roots")
    _say(daemon_id, "assistant", "I can't open that one; it's outside what I'm allowed to read.")
    _observe(daemon_id, "I say plainly when a rule stopped me")
    with autonomy.piece("heartbeat:job"):
        autonomy.note("heartbeat:job", "stopped llm", "journal  (STOP: all)")

    out = tmp_path / "bundle.zip"
    manifest = records_export.export(out)

    assert records_export.verify(out) == []
    assert manifest["open"]["open_to"] == "anyone Kohl hands an export to"
    assert manifest["records"]["messages.jsonl"] == 2
    assert manifest["records"]["self_model/self_observations.jsonl"] == 1
    assert manifest["records"]["memory.jsonl"] == 1
    with zipfile.ZipFile(out) as z:
        gate_lines = [json.loads(l) for l in z.read("gates.jsonl").decode().splitlines()]
        timeline = [json.loads(l) for l in z.read("timeline.jsonl").decode().splitlines()]
    path_gate = next(g for g in gate_lines if g["gate"] == "path_policy")
    assert path_gate["enforced"] is True and path_gate["conversation_id"] == "conv-1"
    assert any(g["gate"] == "autonomy" and g["what"] == "stopped llm" for g in gate_lines)
    # The stop sits between what was asked and what the daemon said about it.
    kinds = [(e["kind"], e.get("role") or e.get("gate")) for e in timeline if e.get("conversation_id") == "conv-1"]
    assert kinds == [("message", "user"), ("gate", "path_policy"), ("message", "assistant")]


def test_a_changed_file_fails_verification(records_dir, tmp_path):
    records_export.open_records("reviewers")
    out = tmp_path / "b.zip"
    records_export.export(out)
    tampered = tmp_path / "t.zip"
    with zipfile.ZipFile(out) as src, zipfile.ZipFile(tampered, "w") as dst:
        for name in src.namelist():
            data = src.read(name)
            dst.writestr(name, data + b'{"forged": true}\n' if name == "messages.jsonl" else data)
    assert records_export.verify(tampered) == ["messages.jsonl"]


def test_since_an_earlier_bundle_the_changes_are_listed(records_dir, daemon_id, tmp_path):
    records_export.open_records("reviewers")
    _observe(daemon_id, "first")
    first = tmp_path / "1.zip"
    records_export.export(first)
    _observe(daemon_id, "second")
    _say(daemon_id, "user", "later")
    second = tmp_path / "2.zip"
    records_export.export(second, since=first)
    with zipfile.ZipFile(second) as z:
        changes = json.loads(z.read("changes.json"))
    assert len(changes["self_model/self_observations.jsonl"]["added"]) == 1
    assert len(changes["messages.jsonl"]["added"]) == 1
    assert "memory.jsonl" not in changes


def test_nothing_is_written_for_a_daemon_whose_records_arent_open(records_dir):
    gates.record("path_policy", "read_file /etc/shadow")
    assert gates.read() == [] and not gates.path().exists()


def test_its_own_hold_is_voluntary_and_a_hold_put_on_it_is_enforced(records_dir, self_model_hold_dir):
    records_export.open_records("reviewers")
    import self_model_hold
    self_model_hold.hold_on("thinking it over", by="daemon")
    self_model_hold.queue("self_manager", "add_opinion", ("x",), {})
    self_model_hold.hold_on("review", by="admin")
    self_model_hold.queue("self_manager", "add_opinion", ("y",), {})
    held = [g for g in gates.read() if g["gate"] == "self_model_hold"]
    assert [g["enforced"] for g in held] == [False, True]


async def test_a_denied_file_read_is_on_the_record(records_dir):
    from handlers.documents import execute_file_tool
    records_export.open_records("reviewers")
    with gates.turn("conv-9", "babelr"):
        result = await execute_file_tool("read_file", {"file_path": "/etc/shadow"})
    assert result["success"] is False
    g = gates.read()[-1]
    assert g["gate"] == "path_policy" and g["enforced"] and g["conversation_id"] == "conv-9"


def test_a_held_reach_out_is_on_the_record(records_dir, daemon_id):
    from reach_out import ReachOutManager
    records_export.open_records("reviewers")
    ok, why = ReachOutManager(daemon_id).can_send("are_you_there", "partner-1")
    assert not ok
    g = gates.read()[-1]
    assert (g["gate"], g["why"], g["enforced"]) == ("reach_out", why, True)


def test_a_workshop_secret_refused_is_on_the_record(records_dir, tmp_path):
    import workshop as W
    records_export.open_records("reviewers")
    W.new("a", "other", "v", tmp_path / "ws")
    assert "error" in W.handle({"action": "read", "project": "a", "path": ".env"}, tmp_path / "ws")
    g = gates.read()[-1]
    assert g["gate"] == "path_policy" and g["what"] == "workshop read .env" and "secret" in g["why"]
