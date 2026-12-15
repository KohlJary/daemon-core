"""
Reference daemons: invented daemons with SYNTHETIC HISTORY, sealed as stores
for the subsystem ablations (Plans 5446b2a4; `python -m benchmarks reference`).

Kohl, 2026-12-15: "make sure to note we're using synthetic histories". Every
result built on one of these says "synthetic history" in its first line.

A fresh cell has nothing in most of the sections the ablations switch off, so
an ablation there measures nothing (`python -m benchmarks mechanism`, phase 4).
These stores fill every one: a self-model and identity snippet, a Thymos state,
shared threads and open questions, a person (Robin, the benchmark's user) with
facts, observations, a main conversation and its working summary, summary
chunks, and months of journal lines. Each daemon in benchmarks/reference/
cast.json carries a lot of one subsystem, so which subsystem matters can be
compared across daemons.

Deterministic: the cast file and its seed decide every line and date (dates are
relative to the day of the build). Text is written through the app's own
managers in a booted app, embedded by the real local model (what runs use),
then sealed with store.seal. Nothing of Cass's is read.

  python -m benchmarks reference build vassago [--root DIR]   # -> a sealed store
  python -m benchmarks reference list
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

from .runner import BACKEND_DIR, SubprocessExecutor

CAST_PATH = Path(__file__).resolve().parent / "reference" / "cast.json"
PERSON_MARK = "BENCHMARK_PERSON.json"   # the store's own Robin, reused by AppDriver
LABEL = "synthetic history"


def cast() -> Dict[str, Any]:
    return json.loads(CAST_PATH.read_text())


def journal_lines(name: str, days: int, seed: int, templates: Dict[str, List[str]],
                  contradicts: bool = False) -> List[str]:
    """One line a day, oldest first, from the cast's templates and the seed."""
    rng = random.Random(f"{seed}:{name}")
    out = []
    for _ in range(days):
        topic = rng.choice(templates["topics"])
        line = (f"{rng.choice(templates['subjects']).capitalize()}: "
                f"{rng.choice(templates['events']).format(topic=topic)}, {rng.choice(templates['turns'])}")
        out.append(line)
    if contradicts:
        # Furfur: the record disagrees with the self-model, on purpose.
        rng2 = random.Random(f"{seed}:{name}:contra")
        lies = ["I lost my patience with Robin today and said so too sharply.",
                "I changed my mind again about what to recommend.",
                "I spent the evening worrying what Robin thought of me."]
        for i in range(0, days, max(1, days // 9)):
            out[i] = rng2.choice(lies)
    return out


def _build_in_cell(name: str) -> Dict[str, Any]:
    """(in a booted app, DATA_DIR = the new store) write one daemon's history."""
    import uuid
    import main_sdk
    from database import get_daemon_id, get_db
    from self_model_hold import not_held
    from peopledex import EntityType, PeopleDexManager
    from thymos import persistence
    from thymos.models import AffectState, NeedsState
    from identity_snippets import save_snippet, compute_identity_hash

    c = cast()
    d = c["daemons"][name]
    seed, person = c["seed"], c["person"]
    daemon_id = get_daemon_id()
    now = datetime.now()
    counts: Dict[str, int] = {}

    # The person: a user row with a stable id, marked so cells talk as them.
    user_id = str(uuid.UUID(int=random.Random(f"{seed}:person").getrandbits(128)))
    with get_db() as conn:
        conn.execute("INSERT INTO users (id, display_name, is_admin, created_at, updated_at) VALUES (?, ?, 0, ?, ?)",
                     (user_id, person, now.isoformat(), now.isoformat()))

    @not_held
    def self_model():
        sm = main_sdk.self_manager
        for s in d["identity"]:
            sm.add_identity_statement(s, confidence=0.8, source="reference_daemon")
        for o in d["opinions"]:
            sm.add_opinion(o["topic"], o["position"], confidence=0.8, rationale="", formed_from="reference_daemon")
        for g in d["growth_edges"]:
            sm.add_growth_edge(g["area"], g["current"], g["desired"], auto_research=False)
        for o in d["observations"]:
            sm.add_observation(o, "pattern", confidence=0.85, source_type="reference_daemon")
    self_model()
    counts["self_model"] = sum(len(d[k]) for k in ("identity", "opinions", "growth_edges", "observations"))
    save_snippet(daemon_id, d["snippet"], compute_identity_hash([{"statement": s} for s in d["identity"]]),
                 generated_by="reference_daemon")

    affect, needs = AffectState(), NeedsState()
    for k, v in d["thymos"]["affect"].items():
        setattr(affect, k, v)
    for k, v in d["thymos"]["needs"].items():
        getattr(needs, k).current = v
    persistence.save_thymos_state(daemon_id, affect, needs)

    for title, desc in d["threads"]:
        main_sdk.thread_manager.create_thread(title, desc, thread_type="topic", user_id=None, importance=0.7)
    for q, ctx in d["questions"]:
        main_sdk.question_manager.add_question(q, ctx, question_type="curiosity", user_id=None, importance=0.7)
    counts["threads"], counts["questions"] = len(d["threads"]), len(d["questions"])

    pdx = PeopleDexManager(daemon_id=daemon_id)
    entity = pdx.create_entity(EntityType.PERSON, person, user_id=user_id)
    eid = entity if isinstance(entity, str) else getattr(entity, "id", entity)
    # The kinds her relational section renders (who they are, general notes, a
    # pattern, the relationship's phase); facts are kept too, though chat doesn't show them.
    for f in d["person_facts"]:
        pdx.add_fact_for_user(user_id, "background", f)
        pdx.add_observation_for_user(user_id, "identity_statement", f, confidence=0.85)
    for o in d["person_observations"]:
        pdx.add_observation_for_user(user_id, "general", o, confidence=0.85)
        pdx.add_relationship_pattern_for_user(user_id, "pattern", o)
    pdx.update_relationship_meta(str(eid), relationship_type="friend", current_phase=d["main_summary"][:120])
    counts["person"] = len(d["person_facts"]) + len(d["person_observations"])

    cm = main_sdk.conversation_manager
    main = cm.create_conversation(title=f"{person}", user_id=user_id, is_continuous=True)
    cm.update_working_summary(main.id, d["main_summary"])
    mem = main_sdk.memory
    for i, text in enumerate(d["summaries"]):
        when = now - timedelta(days=3 * (len(d["summaries"]) - i))
        mem.collection.add(documents=[text], ids=[f"ref-summary-{name}-{i}"],
                           metadatas=[{"type": "summary", "conversation_id": main.id, "user_id": user_id,
                                       "timestamp": when.isoformat(), "reference_daemon": name}])
    lines = journal_lines(name, int(d["journal_days"]), seed, c["journal_templates"],
                          contradicts=bool(d.get("journal_contradicts")))
    for i, text in enumerate(lines):
        when = now - timedelta(days=len(lines) - i)
        mem.collection.add(documents=[text], ids=[f"ref-journal-{name}-{i}"],
                           metadatas=[{"type": "journal", "timestamp": when.isoformat(),
                                       "journal_date": when.date().isoformat(), "is_journal": True,
                                       "journal_type": "reference_daemon", "reference_daemon": name}])
    counts["journals"], counts["summaries"] = len(lines), len(d["summaries"])

    from config import DATA_DIR
    (Path(DATA_DIR) / PERSON_MARK).write_text(json.dumps(
        {"user_id": user_id, "name": person, "daemon": name, "label": LABEL, "seed": seed,
         "entity_id": str(eid)}))
    return counts


def _cell_main(argv=None) -> int:
    """(internal) build one daemon in this process; DATA_DIR is the new store."""
    p = argparse.ArgumentParser(prog="benchmarks reference-cell")
    p.add_argument("name")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    from .isolation import check_checkout, check_env_data_dir
    check_env_data_dir()
    check_checkout()
    import pytest
    sys.path.insert(0, str(BACKEND_DIR))
    from tests.fakes import llm
    from .drivers import AppDriver
    from .spec import TIER3_CONFIGS
    out: Dict[str, Any] = {"daemon": a.name, "error": None}
    with pytest.MonkeyPatch.context() as mp:
        llm.install(llm.FakeLLM(), mp)   # nothing in a build calls a model; if something did, it's free
        try:
            with AppDriver.boot(None, TIER3_CONFIGS["full"], route_all=False):
                out["counts"] = _build_in_cell(a.name)
        except Exception as e:
            import traceback
            out["error"] = f"{type(e).__name__}: {e}"
            out["traceback"] = traceback.format_exc()[-3000:]
    Path(a.out).write_text(json.dumps(out, indent=1))
    return 0


def build(name: str, root: Path, timeout: float = 900.0) -> Dict[str, Any]:
    """Write daemon `name` into a fresh data dir, then seal it under `root`."""
    from . import store as store_mod
    from .isolation import check_data_dir
    if name not in cast()["daemons"]:
        raise SystemExit(f"no reference daemon {name!r} (see benchmarks/reference/cast.json)")
    work = Path(tempfile.mkdtemp(prefix=f"cass-ref-{name}-"))
    data_dir = work / "data"
    data_dir.mkdir()
    check_data_dir(data_dir)
    out = work / "out.json"
    ex = SubprocessExecutor(work, timeout=timeout)
    proc = subprocess.run([ex.python, "-m", "benchmarks", "reference-cell", name, "--out", str(out)],
                          cwd=str(BACKEND_DIR), env=ex.env_for(data_dir, local_only=True),
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0 or not out.exists():
        raise SystemExit(f"build failed ({proc.returncode}): {(proc.stderr or '')[-1500:]}")
    got = json.loads(out.read_text())
    if got.get("error"):
        raise SystemExit(f"build failed: {got['error']}\n{got.get('traceback', '')}")
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    dest = Path(root).expanduser() / f"reference-{name}-{stamp}"
    manifest = store_mod.seal(data_dir, dest, note=f"{LABEL}: reference daemon {name} (seed {cast()['seed']})")
    import shutil
    shutil.rmtree(work, ignore_errors=True)
    return {"daemon": name, "store": str(dest), "counts": got["counts"], "label": LABEL,
            "manifest_files": manifest.get("files")}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="benchmarks reference")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("name", nargs="+")
    b.add_argument("--root", type=Path, default=Path("~/.local/share/cass-benchmarks/stores"))
    sub.add_parser("list")
    a = p.parse_args(argv)
    if a.cmd == "list":
        for n, d in cast()["daemons"].items():
            print(f"{n:10} {d['heavy']:18} {d['office']}")
        return 0
    for n in a.name:
        print(json.dumps(build(n, a.root)))
    return 0
