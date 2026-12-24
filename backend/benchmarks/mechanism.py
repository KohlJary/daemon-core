"""
Does each ablation remove anything? (`python -m benchmarks mechanism`)

Plan "What each of Cass's subsystems contributes", phase "A harness that can't
fool us". An ablation that turns off a section the store never fills measures
nothing, and its result would read as "this subsystem contributes nothing".
This check runs before any paid round and says, config by config, what the
config actually takes out of (or adds to) her chat prompt against a given store.

Each config runs one cell as a run would (its own DATA_DIR, the same levers,
the scenario's seeds and chat turns), but on the fake LLM and fake embeddings
with every cloud key closed: no model is called and nothing is spent. Every
chat turn records the sections build_continuous_context assembled (name and
size) and the system prompt's length. Then, against `full`:

- removed: sections `full` had and the config doesn't;
- added: sections the config has and `full` doesn't (configs that add a hook);
- vacuous: the config changed no section and the prompt is the same length.

A vacuous ablation must not be run as if it measured its subsystem. With
`--store` the cells run on copies of a sealed store (store.py), like a run.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from .runner import BACKEND_DIR, SubprocessExecutor

DEFAULT_SCENARIO = "self_report_vs_model"


def _cell_main(argv=None) -> int:
    """(internal) one config's cell, in this process: fake model, sections recorded."""
    parser = argparse.ArgumentParser(prog="benchmarks mechanism-cell")
    parser.add_argument("--spec", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    from .isolation import check_checkout, check_env_data_dir
    check_env_data_dir()
    check_checkout()
    spec = json.loads(Path(args.spec).read_text())

    import pytest
    sys.path.insert(0, str(BACKEND_DIR))
    from tests.fakes import embeddings, llm
    from .drivers import AppDriver
    from .spec import TIER3_CONFIGS, Scenario
    import dataclasses
    import continuous_context

    scenario = Scenario.from_dict(spec["scenario"])
    config = TIER3_CONFIGS[spec["config"]]
    if scenario.levers:
        config = dataclasses.replace(config, levers={**scenario.levers, **config.levers})
    turns: List[Dict[str, Any]] = []
    real = continuous_context.build_continuous_context

    def recording(*a, **kw):
        ctx = real(*a, **kw)
        turns.append({"sections": {k: len(v or "") for k, v in ctx.context_sections.items() if v},
                      "prompt_chars": len(ctx.system_prompt or "")})
        return ctx

    out: Dict[str, Any] = {"config": config.name, "turns": turns, "error": None}
    with pytest.MonkeyPatch.context() as mp:
        llm.install(llm.FakeLLM(), mp)
        # Fresh cells: bag-of-words, not the stock hash vectors (those never land within
        # recall's distance cut, so semantic_memories would look absent in every config).
        # A store was embedded by the real local model, so its queries must be too.
        if not spec.get("store"):
            embeddings.install_bow(mp)
        mp.setattr(continuous_context, "build_continuous_context", recording)
        try:
            with AppDriver.boot(None, config, route_all=False) as driver:
                for seed in scenario.setup:
                    driver.seed(seed)
                for step in scenario.steps:
                    if "chat" in step:
                        driver.send(step["session"], step["chat"])
        except Exception as e:
            out["error"] = f"{type(e).__name__}: {e}"
    Path(args.out).write_text(json.dumps(out, indent=1))
    return 0


def _run_one(executor: SubprocessExecutor, scenario, config_name: str, root: Path,
             store: Optional[Path]) -> Dict[str, Any]:
    from .isolation import check_data_dir
    cell_dir = root / config_name
    data_dir = cell_dir / "data"
    data_dir.mkdir(parents=True)
    check_data_dir(data_dir)
    if store is not None:
        from . import store as store_mod
        store_mod.seed(store, data_dir)
    spec_path, out_path = cell_dir / "spec.json", cell_dir / "out.json"
    spec_path.write_text(json.dumps({"scenario": scenario.to_dict(), "config": config_name,
                                     "store": str(store) if store else None}))
    try:
        proc = subprocess.run([executor.python, "-m", "benchmarks", "mechanism-cell", "--spec", str(spec_path),
                               "--out", str(out_path)], cwd=str(BACKEND_DIR),
                              env=executor.env_for(data_dir, local_only=True),
                              capture_output=True, text=True, timeout=executor.timeout)
        if proc.returncode != 0 or not out_path.exists():
            return {"config": config_name, "turns": [],
                    "error": f"exited {proc.returncode}: {(proc.stderr or '')[-800:]}"}
        return json.loads(out_path.read_text())
    finally:
        if store is not None:
            from . import store as store_mod
            store_mod.discard(data_dir)


def compare(results: Dict[str, Dict[str, Any]], base: str = "full") -> List[Dict[str, Any]]:
    """Each config against `base`: what it removed, and whether that's nothing."""
    def union(r):
        seen: Dict[str, int] = {}
        for t in r.get("turns") or []:
            for k, n in t["sections"].items():
                seen[k] = max(seen.get(k, 0), n)
        return seen

    def chars(r):
        return sum(t["prompt_chars"] for t in r.get("turns") or [])

    b = results[base]
    bs, bc = union(b), chars(b)
    rows = []
    for name, r in results.items():
        if name == base:
            continue
        s = union(r)
        removed = {k: n for k, n in bs.items() if k not in s}
        added = {k: n for k, n in s.items() if k not in bs}
        row = {"config": name, "removed": removed, "added": added, "prompt_chars_delta": chars(r) - bc,
               "turns": len(r.get("turns") or []), "error": r.get("error") or b.get("error")}
        # The delta is summed over the scenario's turns (2026-12-24: metacog_off read -21555
        # against a 7185-char kernel cut; the scenario has three turns). Per turn, too.
        row["prompt_chars_per_turn"] = round(row["prompt_chars_delta"] / row["turns"]) if row["turns"] else 0
        row["vacuous"] = (not row["error"] and not removed and not added
                          and row["prompt_chars_delta"] == 0)
        rows.append(row)
    return rows


def render(base_sections: Dict[str, int], rows: List[Dict[str, Any]], scenario_id: str,
           store: Optional[Path]) -> str:
    lines = [f"Mechanism check: scenario `{scenario_id}`, store "
             f"{'`' + str(store) + '`' if store else 'none (fresh cells)'}; fake model, nothing spent.",
             "", "`full` sections: " + (", ".join(f"{k} ({n})" for k, n in sorted(base_sections.items()))
                                         or "none"), "",
             "| Config | Removes | Adds | Prompt chars vs full, per turn (all turns) | Verdict |",
             "| --- | --- | --- | --- | --- |"]
    for r in rows:
        removed = ", ".join(f"{k} ({n})" for k, n in sorted(r["removed"].items())) or "nothing"
        added = ", ".join(f"{k} ({n})" for k, n in sorted(r.get("added", {}).items())) or "nothing"
        verdict = ("error: " + r["error"][:120]) if r["error"] else (
            "**vacuous**: changes nothing here" if r["vacuous"] else "changes the prompt")
        lines.append(f"| `{r['config']}` | {removed} | {added} | {r.get('prompt_chars_per_turn', 0):+d} ({r['prompt_chars_delta']:+d} over {r.get('turns', 0)}) | {verdict} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    from .spec import ABLATIONS, TIER3_CONFIGS, load_scenarios
    parser = argparse.ArgumentParser(prog="benchmarks mechanism")
    parser.add_argument("--scenario", default=DEFAULT_SCENARIO)
    parser.add_argument("--config", action="append",
                        help="configs to check against full (default: the ablations group)")
    parser.add_argument("--store", type=Path, help="a sealed store (see `seal`); cells run on copies")
    parser.add_argument("--scratch", type=Path)
    parser.add_argument("--out", type=Path, help="write the results as JSON here too")
    args = parser.parse_args(argv)

    scenario = next((s for s in load_scenarios(3) if s.id == args.scenario), None)
    if scenario is None:
        raise SystemExit(f"no tier-3 scenario {args.scenario!r}")
    names = args.config or [n for n in ABLATIONS if TIER3_CONFIGS[n].driver == "app" and n != "full"]
    names = ["full"] + [n for n in names if n != "full"]
    for n in names:
        if n not in TIER3_CONFIGS or TIER3_CONFIGS[n].driver != "app":
            raise SystemExit(f"{n}: not an app-driver config (plain configs have no sections to remove)")
    root = Path(args.scratch or tempfile.mkdtemp(prefix="cass-mechanism-"))
    executor = SubprocessExecutor(root, timeout=900.0)
    results = {}
    for n in names:
        print(f"  {n} ...", file=sys.stderr, flush=True)
        results[n] = _run_one(executor, scenario, n, root, args.store)
    rows = compare(results)
    base = {}
    for t in results["full"].get("turns") or []:
        for k, v in t["sections"].items():
            base[k] = max(base.get(k, 0), v)
    print(render(base, rows, scenario.id, args.store))
    if args.out:
        args.out.write_text(json.dumps({"scenario": scenario.id, "store": str(args.store) if args.store else None,
                                        "results": results, "compare": rows}, indent=1))
    return 1 if any(r["error"] for r in rows) or results["full"].get("error") else 0
