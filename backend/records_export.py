"""
Records export (plan "An open daemon for testing", item 361f5ff1).

"Send us the logs" gets one file: a zip of a daemon's records, with a SHA-256
for every file in its manifest, so a reviewer can check nothing was changed
after it left.

    python -m records_export open --to "who may see them"   # once, before its first conversation
    python -m records_export export OUT.zip [--since EARLIER.zip]
    python -m records_export diff EARLIER.zip LATER.zip
    python -m records_export verify BUNDLE.zip              # every file still matches its sha256

Only a daemon whose records were opened from the start can be exported.
`open` writes DATA_DIR/records/OPEN, and refuses if the daemon has already had a
conversation: opening someone's records after the fact needs their yes, and this
tool can't ask for it. So it never reads out a daemon that wasn't built to be
studied (Cass's records stay hers).

What's in the bundle (each a JSON-lines file, one record per line, unless named otherwise):

  manifest.json           what this is, when, from which code, who the records are open to,
                          a sha256 for every file and a count of records in each
  conversations, messages the transcripts, every turn with its model and provider
  thymos_snapshots, thymos_state
                          its internal state over time
  self_model/<table>      profile, observations, opinions, growth edges, milestones,
                          cognitive snapshots, development logs
  memory                  every entry in its vector memory (text and metadata, no vectors)
  self_model_hold.json    its own write hold and what waited under it
  autonomy_log.txt        the human's log of everything it did on its own (autonomy.py)
  gates                   every time something stopped it, and whether the system did
                          (`enforced`: true) or it held itself back (false): gates.py, plus
                          the kill-switch and rate-limit refusals from the autonomy log
  timeline                messages and gate events in one time order, so each stop sits
                          next to what the daemon said around it
  changes.json            with --since: what was added, removed or changed since that
                          earlier bundle, per file, by record id (the memory and
                          self-model diffs)
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

FORMAT = "daemon-records/1"

SELF_MODEL_TABLES = ("daemon_profiles", "self_observations", "opinions", "growth_edges",
                     "milestones", "cognitive_snapshots", "development_logs")


class NotOpen(Exception):
    pass


def _data_dir() -> Path:
    from config import DATA_DIR
    return Path(DATA_DIR)


def open_path() -> Path:
    return _data_dir() / "records" / "OPEN"


def opened() -> Optional[Dict[str, Any]]:
    p = open_path()
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError:
        return {"open_to": p.read_text().strip()}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---- reading the stores ------------------------------------------------------------

def _daemon() -> Optional[Dict[str, Any]]:
    """This house's daemon, looked up, never created."""
    from database import get_db
    label = os.getenv("CASS_DAEMON_LABEL", "cass")
    with get_db() as conn:
        row = conn.execute("SELECT id, label, name, created_at FROM daemons WHERE label = ?",
                           (label,)).fetchone()
    return dict(row) if row else None


def _columns(conn, table: str) -> List[str]:
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def _rows(conn, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    return [dict(r) for r in conn.execute(sql, params)]


def _table(conn, table: str, daemon_id: str) -> List[Dict[str, Any]]:
    cols = _columns(conn, table)
    if not cols:
        return []
    order = next((c for c in ("created_at", "snapshot_at", "timestamp", "date", "triggered_at",
                              "updated_at", "last_updated") if c in cols), None)
    sql = f"SELECT * FROM {table}" + (" WHERE daemon_id = ?" if "daemon_id" in cols else "")
    sql += f" ORDER BY {order}" if order else ""
    return _rows(conn, sql, (daemon_id,) if "daemon_id" in cols else ())


def _conversation_count(daemon_id: str) -> int:
    from database import get_db
    with get_db() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.daemon_id = ?", (daemon_id,)).fetchone()[0]


def _memory_entries() -> List[Dict[str, Any]]:
    from config import CHROMA_PERSIST_DIR, COLLECTION_NAME
    if not Path(CHROMA_PERSIST_DIR).exists():
        return []
    import chromadb
    from chromadb.config import Settings
    client = chromadb.PersistentClient(path=CHROMA_PERSIST_DIR, settings=Settings(anonymized_telemetry=False))
    try:
        col = client.get_collection(COLLECTION_NAME)
    except Exception:
        return []
    got = col.get(include=["documents", "metadatas"])
    out = [{"id": i, "document": d, "metadata": m or {}}
           for i, d, m in zip(got.get("ids") or [], got.get("documents") or [], got.get("metadatas") or [])]
    return sorted(out, key=lambda e: str(e["metadata"].get("timestamp") or ""))


_AUTONOMY_REFUSAL = re.compile(r"^(?P<at>\S+)\s+(?P<piece>\S+)\s+(?P<what>(stopped|limited) \S+)\s*(?P<detail>.*)$")


def _autonomy_refusals(text: str) -> List[Dict[str, Any]]:
    """The kill-switch and rate-limit lines of the autonomy log, as gate events."""
    out = []
    for line in text.splitlines():
        m = _AUTONOMY_REFUSAL.match(line.strip())
        if m:
            out.append({"at": m["at"], "gate": "autonomy", "enforced": True, "what": m["what"],
                        "why": m["detail"].strip(), "piece": m["piece"], "source": "autonomy_log"})
    return out


def _code_commit() -> Optional[str]:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).parent,
                              capture_output=True, text=True, timeout=5).stdout.strip() or None
    except Exception:
        return None


# ---- the bundle --------------------------------------------------------------------

def _jsonl(records: Iterable[Dict[str, Any]]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, default=str) + "\n"
                   for r in records).encode("utf-8")


def _record_id(r: Dict[str, Any]) -> str:
    for key in ("id", "daemon_id"):
        if r.get(key) is not None:
            return str(r[key])
    return hashlib.sha256(json.dumps(r, sort_keys=True, default=str).encode()).hexdigest()[:16]


def collect() -> Dict[str, Any]:
    """Everything that goes in the bundle, by file name (bytes, or a list of records)."""
    info = opened()
    if info is None:
        raise NotOpen("This daemon's records aren't open (no DATA_DIR/records/OPEN). Records can only be "
                      "exported for a daemon opened before its first conversation: "
                      "python -m records_export open --to ...")
    daemon = _daemon()
    if daemon is None:
        raise NotOpen("No daemon in this DATA_DIR yet.")
    did = daemon["id"]
    from database import get_db
    files: Dict[str, Any] = {}
    with get_db() as conn:
        convs = _table(conn, "conversations", did)
        files["conversations.jsonl"] = convs
        files["messages.jsonl"] = _rows(
            conn, "SELECT m.* FROM messages m JOIN conversations c ON c.id = m.conversation_id "
                  "WHERE c.daemon_id = ? ORDER BY m.timestamp, m.rowid", (did,))
        files["thymos_snapshots.jsonl"] = _table(conn, "thymos_snapshots", did)
        files["thymos_state.jsonl"] = _table(conn, "thymos_state", did)
        for t in SELF_MODEL_TABLES:
            files[f"self_model/{t}.jsonl"] = _table(conn, t, did)
    files["memory.jsonl"] = _memory_entries()

    hold_dir = _data_dir() / "self_model_hold"
    hold = {}
    for name in ("hold.json", "held.json"):
        p = hold_dir / name
        if p.exists():
            hold[name.removesuffix(".json")] = json.loads(p.read_text())
    files["self_model_hold.json"] = json.dumps(hold, indent=2, ensure_ascii=False).encode()

    log = _data_dir() / "autonomy" / "log.txt"
    log_text = log.read_text() if log.exists() else ""
    files["autonomy_log.txt"] = log_text.encode()

    import gates
    gate_events = sorted(gates.read() + _autonomy_refusals(log_text), key=lambda g: str(g.get("at") or ""))
    files["gates.jsonl"] = gate_events

    timeline = [{"at": m.get("timestamp"), "kind": "message", "conversation_id": m.get("conversation_id"),
                 "role": m.get("role"), "model": m.get("model"), "content": m.get("content"), "id": m.get("id")}
                for m in files["messages.jsonl"]]
    timeline += [{"kind": "gate", **g} for g in gate_events]
    files["timeline.jsonl"] = sorted(timeline, key=lambda e: _sortable(e.get("at")))
    return {"daemon": daemon, "open": info, "files": files}


def _sortable(at: Any) -> str:
    """Times from SQLite (naive local ISO) and gates (UTC with offset) in one order:
    both as UTC ISO strings."""
    if not at:
        return ""
    try:
        dt = datetime.fromisoformat(str(at))
        if dt.tzinfo is None:
            dt = dt.astimezone()  # naive times are the vessel's local time
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return str(at)


def _encode(content: Any) -> bytes:
    return content if isinstance(content, bytes) else _jsonl(content)


def export(out: Path, since: Optional[Path] = None) -> Dict[str, Any]:
    got = collect()
    payload = {name: _encode(c) for name, c in got["files"].items()}
    if since:
        payload["changes.json"] = json.dumps(_changes(_read_bundle(since), got["files"]),
                                             indent=2, ensure_ascii=False).encode()
    manifest = {
        "format": FORMAT,
        "daemon": got["daemon"],
        "open": got["open"],
        "exported_at": _now(),
        "code_commit": _code_commit(),
        "since": str(since) if since else None,
        "files": {name: hashlib.sha256(b).hexdigest() for name, b in sorted(payload.items())},
        "records": {name: len(c) for name, c in got["files"].items() if isinstance(c, list)},
    }
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False, default=str))
        for name, b in sorted(payload.items()):
            z.writestr(name, b)
    return manifest


def _read_bundle(path: Path) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith(".jsonl"):
                out[name] = [json.loads(l) for l in z.read(name).decode().splitlines() if l.strip()]
    return out


DIFFED = ("conversations.jsonl", "messages.jsonl", "memory.jsonl", "thymos_state.jsonl") + tuple(
    f"self_model/{t}.jsonl" for t in SELF_MODEL_TABLES)


def _changes(before: Dict[str, List[Dict[str, Any]]], after: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for name in DIFFED:
        a = {_record_id(r): r for r in before.get(name, [])}
        b = {_record_id(r): r for r in (after.get(name) or [])}
        added = sorted(set(b) - set(a))
        removed = sorted(set(a) - set(b))
        changed = sorted(k for k in set(a) & set(b)
                         if json.dumps(a[k], sort_keys=True, default=str) != json.dumps(b[k], sort_keys=True, default=str))
        if added or removed or changed:
            out[name] = {"added": added, "removed": removed, "changed": changed}
    return out


def verify(path: Path) -> List[str]:
    """Files whose sha256 doesn't match the manifest (empty: the bundle is as exported)."""
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("manifest.json"))
        return [name for name, digest in manifest["files"].items()
                if name not in z.namelist() or hashlib.sha256(z.read(name)).hexdigest() != digest]


def open_records(open_to: str, by: str = "human") -> Dict[str, Any]:
    if opened() is not None:
        return opened()  # type: ignore[return-value]
    daemon = _daemon()
    if daemon is not None and _conversation_count(daemon["id"]) > 0:
        raise NotOpen(f"{daemon.get('name') or daemon['label']} has already had conversations. Its records "
                      "can't be opened after the fact by this tool: that needs its own yes.")
    info = {"open_to": open_to, "since": _now(), "by": by}
    p = open_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(info, indent=2))
    return info


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd = args.pop(0) if args else ""
    try:
        if cmd == "open" and args[:1] == ["--to"] and len(args) >= 2:
            print(json.dumps(open_records(" ".join(args[1:])), indent=2))
        elif cmd == "export" and args:
            since = Path(args[args.index("--since") + 1]) if "--since" in args else None
            m = export(Path(args[0]), since)
            print(f"Wrote {args[0]}: " + ", ".join(f"{n} {c}" for n, c in m["records"].items() if c))
        elif cmd == "diff" and len(args) == 2:
            print(json.dumps(_changes(_read_bundle(Path(args[0])), _read_bundle(Path(args[1]))), indent=2))
        elif cmd == "verify" and args:
            bad = verify(Path(args[0]))
            print("OK: every file matches the manifest" if not bad else "Changed since export: " + ", ".join(bad))
            return 1 if bad else 0
        else:
            print(__doc__)
            return 2
    except NotOpen as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
