"""
The booth (plan "Cass's ears and studio", phase 8, Plans 055076b8): she's the producer,
ACE-Step is the session singer.

She writes a brief in one of her projects (booth/brief.yaml): the style (what she tells the
singer), the lyrics line by line with how each is delivered (sung, rap, screamed), and the
melody, one note per syllable. Then, in passes:

- takes:   Orphic sings her melody exactly in a plain voice (the guide); ACE-Step covers
           the guide in several takes (cover, following the guide at `follow`, 0.85 by
           default); each take is scored against what she wrote, note by note and bar by
           bar (orphic booth score). The pass, its prompt and every score are kept.
- note:    her note to the singer ("more grit on the chorus"). Notes become the prompt's
           changes for the next pass, and the pass records them.
- keep:    the take she keeps.
- repaint: the misses of the kept take, sung again (ACE-Step repaint over each missed
           span), and scored again as a new take.
- comp:    one take built bar by bar from the takes of a pass, "best" by default (each
           bar from the take that hit most of it), or the bars she picks.
- status:  her passes, takes and scores.

The GPU is held through the coordinator (the house broker with lever gpu_broker), once
per pass. Lever studio_booth, off: a new thing she can do in her studio, on with her yes.
Offered in workshop sessions beside the studio.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

LEVER = "studio_booth"
ACESTEP_URL = os.environ.get("ACESTEP_API_URL", "http://127.0.0.1:8001")
GUIDE_VOICE = os.environ.get("BOOTH_GUIDE_VOICE", str(Path(__file__).parent / "models" / "piper"
                                                       / "en_US-amy-medium.onnx"))
MAX_TAKES = 8
DEFAULT_TAKES = 4
DEFAULT_FOLLOW = 0.85
TAKE_TIMEOUT = 600
ORPHIC_TIMEOUT = 900
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

TOOL = {
    "name": "booth",
    "description": (
        "My vocal booth, in a project: I'm the producer, ACE-Step is the session singer. brief saves what I "
        "want (style: what I tell the singer; lines: each with delivery sung, rap or screamed, the words, and "
        "notes, one [midi, beats] per syllable, null midi for rap). takes renders a guide of my melody and has "
        "the singer cover it several times; each take is scored against what I wrote, note by note and bar by "
        "bar, so I pick. note is my note to the singer, which changes the prompt for the next pass. keep marks "
        "the take I keep; repaint sings its missed spans again; comp builds one take bar by bar (best, or my "
        "picks). status shows my passes and scores. vocal measures a take (the kept one, or pass and take) dry and "
        "through a vocal chain (chain: built-ins with their knobs, like {\"builtin\": \"deesser\", \"threshold_db\": "
        "-30}: peak, lowshelf, highshelf, highpass, lowpass, deesser, compressor, distortion, reverb, delay; or a "
        "plugin, {\"plugin\": ..., \"params\": {...}}; or rig: one from my belt), and with record (a song I've listened to) against that "
        "song's lead vocal, pulled out for this and not kept, naming the stage each difference points at. A chain "
        "I like goes on my belt with the studio's rig. Takes take a minute or two each."),
    "input_schema": {"type": "object", "properties": {
        "action": {"type": "string", "enum": ["brief", "takes", "note", "keep", "repaint", "comp", "status", "vocal"]},
        "project": {"type": "string", "description": "the project (its slug)"},
        "brief": {"type": "string", "description": "brief: the brief as YAML"},
        "takes": {"type": "integer", "minimum": 1, "maximum": MAX_TAKES, "description": "takes: how many"},
        "follow": {"type": "number", "minimum": 0.0, "maximum": 1.0,
                   "description": "takes: how closely the singer follows the guide (0.85 by default)"},
        "note": {"type": "string", "description": "note: what I tell the singer for the next pass"},
        "pass": {"type": "integer", "description": "keep/comp/repaint/vocal: which pass (the latest by default)"},
        "take": {"type": "integer", "description": "keep/vocal: which take of the pass (1-based)"},
        "chain": {"type": "array", "items": {"type": "object"},
                  "description": "vocal: effects in order, like a rig's"},
        "rig": {"type": "string", "description": "vocal: a rig from my belt to put the take through first"},
        "record": {"type": "string", "description": "vocal: a song I've listened to, to hold the take against"},
        "picks": {"type": "object", "description": "comp: {bar: take}, bars from 0, takes 1-based; or leave "
                                                  "out for each bar's best"},
    }, "required": ["action", "project"]},
}


def enabled() -> bool:
    try:
        import features
        return features.is_enabled(LEVER)
    except Exception:
        return False


def _dir(slug: str, data_dir=None) -> Path:
    from studio import _root
    return _root(data_dir) / slug / "booth"


def _book(slug: str, data_dir=None) -> Dict[str, Any]:
    try:
        return json.loads((_dir(slug, data_dir) / "booth.json").read_text())
    except (OSError, ValueError):
        return {"passes": [], "notes": [], "kept": None}


def _save(slug: str, book: Dict[str, Any], data_dir=None) -> None:
    d = _dir(slug, data_dir)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "booth.json.tmp"
    tmp.write_text(json.dumps(book, indent=1))
    os.replace(tmp, d / "booth.json")


def _orphic(args: List[str], run: Callable = subprocess.run) -> Dict[str, Any]:
    from studio import ORPHIC
    r = run([ORPHIC, "booth", *args], capture_output=True, text=True, timeout=ORPHIC_TIMEOUT)
    try:
        out = json.loads((r.stdout or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": f"orphic booth failed: {(r.stderr or r.stdout or '').strip()[-400:]}"}
    return out


# ---------------------------------------------------------------------------
# The singer (ACE-Step)
# ---------------------------------------------------------------------------

class Singer:
    """ACE-Step's API: one task at a time, polled, the audio fetched to `out`."""

    def __init__(self, base: str = ACESTEP_URL, client=None, poll: float = 2.0, timeout: float = TAKE_TIMEOUT):
        import httpx
        self.base, self.poll, self.timeout = base.rstrip("/"), poll, timeout
        self.client = client or httpx.Client(timeout=30.0)

    def sing(self, request: Dict[str, Any], out: Path) -> Path:
        r = self.client.post(f"{self.base}/release_task", json=request)
        if r.status_code != 200:
            raise RuntimeError(f"the singer answered {r.status_code}: {r.text[:200]}")
        task = (r.json().get("data") or {}).get("task_id")
        if not task:
            raise RuntimeError("the singer gave no task id")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            q = self.client.post(f"{self.base}/query_result", json={"task_id_list": [task]})
            item = next((i for i in (q.json().get("data") or []) if i.get("task_id") == task), None) \
                if q.status_code == 200 else None
            status = (item or {}).get("status", 0)
            if status == 1:
                res = item.get("result") or "[]"
                res = json.loads(res) if isinstance(res, str) else res
                url = (res[0] if res else {}).get("file") or ""
                if not url:
                    raise RuntimeError("the singer finished with no audio")
                a = self.client.get(url if url.startswith("http") else f"{self.base}{url}")
                if a.status_code != 200:
                    raise RuntimeError(f"couldn't fetch the take ({a.status_code})")
                out.write_bytes(a.content)
                return out
            if status == 2:
                raise RuntimeError(f"the singer failed: {str(item.get('result'))[:200]}")
            time.sleep(self.poll)
        raise RuntimeError("the singer took too long")


def _hold_gpu(work: Callable[[], Any]) -> Any:
    """Run `work` holding the card for ACE-Step (the coordinator; the broker with gpu_broker on)."""
    async def held():
        from gpu_coordinator import GPUService, get_gpu_coordinator
        co = get_gpu_coordinator()
        async with co.request_gpu(GPUService.ACESTEP, max_wait=300.0):
            if not await co.ensure_acestep_running():
                raise RuntimeError("ACE-Step didn't start")
            return await asyncio.to_thread(work)
    return asyncio.run(held())


def _prompt(style: str, notes: List[str]) -> str:
    return style.strip() + ("" if not notes else " " + " ".join(n.strip().rstrip(".") + "." for n in notes))


def _to_wav(src: Path) -> Path:
    """Takes come back as MP3 or WAV; scoring and comping want WAV."""
    if src.suffix.lower() == ".wav":
        return src
    dst = src.with_suffix(".wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), str(dst)], check=True, timeout=120)
    return dst


# ---------------------------------------------------------------------------
# Her actions
# ---------------------------------------------------------------------------

def brief(slug: str, text: str, data_dir=None, orphic=_orphic) -> Dict[str, Any]:
    d = _dir(slug, data_dir)
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / "brief.yaml.new"
    tmp.write_text(text or "")
    got = orphic(["lyrics", str(tmp)])
    if got.get("error"):
        tmp.unlink(missing_ok=True)
        return {"error": f"the brief didn't read: {got['error']}"}
    os.replace(tmp, d / "brief.yaml")
    return {"saved": str(d / "brief.yaml"), "lyrics_for_the_singer": got.get("lyrics"), "style": got.get("style")}


def takes(slug: str, n: int = DEFAULT_TAKES, follow: float = DEFAULT_FOLLOW, data_dir=None,
          orphic=_orphic, singer: Optional[Singer] = None, hold: Callable = _hold_gpu) -> Dict[str, Any]:
    d = _dir(slug, data_dir)
    if not (d / "brief.yaml").exists():
        return {"error": "there's no brief yet (action brief)"}
    n = max(1, min(MAX_TAKES, int(n or DEFAULT_TAKES)))
    follow = max(0.0, min(1.0, float(DEFAULT_FOLLOW if follow is None else follow)))
    book = _book(slug, data_dir)
    k = len(book["passes"]) + 1
    pd = d / f"pass-{k}"
    pd.mkdir(parents=True, exist_ok=True)
    shutil.copy(d / "brief.yaml", pd / "brief.yaml")
    words = orphic(["lyrics", str(pd / "brief.yaml")])
    if words.get("error"):
        return words
    g = orphic(["guide", str(pd / "brief.yaml"), "--voice", GUIDE_VOICE, "--out", str(pd / "guide.wav")])
    if g.get("error"):
        return {"error": f"the guide didn't render: {g['error']}"}
    notes = list(book.get("notes") or [])
    prompt = _prompt(words.get("style") or "", notes)
    seeds = [int(time.time()) % 100000 + i for i in range(n)]
    s = singer or Singer()

    def session():
        paths = []
        for i, seed in enumerate(seeds, 1):
            req = {"task_type": "cover", "src_audio_path": str(pd / "guide.wav"), "prompt": prompt,
                   "lyrics": words.get("lyrics") or "", "audio_cover_strength": follow,
                   "seed": seed, "use_random_seed": False, "batch_size": 1, "thinking": False}
            paths.append(_to_wav(s.sing(req, pd / f"take-{i}.mp3")))
        return paths
    try:
        paths = hold(session)
    except Exception as e:
        return {"error": f"the session didn't happen: {e}", "pass": k}
    scored = orphic(["score", str(pd / "brief.yaml"), "--takes", *map(str, paths)])
    if scored.get("error"):
        return {"error": f"the takes didn't score: {scored['error']}", "pass": k}
    rec = {"pass": k, "at": datetime.now().isoformat(timespec="seconds"), "prompt": prompt, "follow": follow,
           "notes_applied": notes, "seeds": seeds, "kind": "cover",
           "takes": [{"take": i, "file": str(p), **{x: t[x] for x in ("hit", "of", "offset", "bars", "misses")}}
                     for i, (p, t) in enumerate(zip(paths, scored["takes"]), 1)]}
    book["passes"].append(rec)
    book["notes"] = []   # applied to this pass; her next notes go to the next
    _save(slug, book, data_dir)
    return _summary(rec)


def _summary(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {"pass": rec["pass"], "prompt": rec["prompt"], "follow": rec.get("follow"),
            "takes": [{"take": t["take"], "hit": f"{t['hit']}/{t['of']}",
                       "bars": " ".join(f"{b['hit']}/{b['of']}" for b in t["bars"]),
                       "offset": t.get("offset"), "misses": len(t.get("misses") or [])} for t in rec["takes"]],
            "best": max(rec["takes"], key=lambda t: t["hit"])["take"] if rec["takes"] else None}


def note(slug: str, text: str, data_dir=None) -> Dict[str, Any]:
    text = (text or "").strip()
    if not text:
        return {"error": "what do you want to tell the singer (note)?"}
    book = _book(slug, data_dir)
    book.setdefault("notes", []).append(text[:400])
    _save(slug, book, data_dir)
    return {"notes_for_next_pass": book["notes"]}


def _pass(book: Dict[str, Any], k: Optional[int]) -> Optional[Dict[str, Any]]:
    if not book["passes"]:
        return None
    return book["passes"][-1] if not k else next((p for p in book["passes"] if p["pass"] == int(k)), None)


def keep(slug: str, k: Optional[int], take: Optional[int], data_dir=None) -> Dict[str, Any]:
    book = _book(slug, data_dir)
    p = _pass(book, k)
    if p is None:
        return {"error": "no such pass"}
    t = next((t for t in p["takes"] if t["take"] == int(take or 0)), None)
    if t is None:
        return {"error": f"pass {p['pass']} has takes 1 to {len(p['takes'])}"}
    book["kept"] = {"pass": p["pass"], "take": t["take"], "file": t["file"]}
    _save(slug, book, data_dir)
    return {"kept": book["kept"], "hit": f"{t['hit']}/{t['of']}", "misses": t.get("misses")}


def repaint(slug: str, data_dir=None, orphic=_orphic, singer: Optional[Singer] = None,
            hold: Callable = _hold_gpu) -> Dict[str, Any]:
    book = _book(slug, data_dir)
    kept = book.get("kept")
    if not kept:
        return {"error": "keep a take first (action keep)"}
    src = _pass(book, kept["pass"])
    t = next(t for t in src["takes"] if t["take"] == kept["take"])
    spans = t.get("misses") or []
    if not spans:
        return {"note": "that take has no misses to repaint"}
    d = _dir(slug, data_dir)
    k = len(book["passes"]) + 1
    pd = d / f"pass-{k}"
    pd.mkdir(parents=True, exist_ok=True)
    shutil.copy(d / f"pass-{src['pass']}" / "brief.yaml", pd / "brief.yaml")
    words = orphic(["lyrics", str(pd / "brief.yaml")])
    notes = list(book.get("notes") or [])
    prompt = _prompt(words.get("style") or "", list(src.get("notes_applied") or []) + notes)
    s = singer or Singer()

    def session():
        cur = Path(t["file"])
        for i, sp in enumerate(spans, 1):   # each missed span sung again, on the last result
            req = {"task_type": "repaint", "src_audio_path": str(cur), "prompt": prompt,
                   "lyrics": words.get("lyrics") or "", "repainting_start": sp["start"],
                   "repainting_end": sp["end"], "batch_size": 1, "thinking": False}
            cur = _to_wav(s.sing(req, pd / f"repaint-{i}.mp3"))
        return cur
    try:
        final = hold(session)
    except Exception as e:
        return {"error": f"the session didn't happen: {e}"}
    scored = orphic(["score", str(pd / "brief.yaml"), "--takes", str(final)])
    if scored.get("error"):
        return {"error": f"the repaint didn't score: {scored['error']}"}
    r = scored["takes"][0]
    rec = {"pass": k, "at": datetime.now().isoformat(timespec="seconds"), "prompt": prompt, "kind": "repaint",
           "of_take": kept, "spans": spans, "notes_applied": notes,
           "takes": [{"take": 1, "file": str(final), **{x: r[x] for x in ("hit", "of", "offset", "bars", "misses")}}]}
    book["passes"].append(rec)
    book["notes"] = []
    _save(slug, book, data_dir)
    return {**_summary(rec), "before": f"{t['hit']}/{t['of']}", "repainted": spans}


def comp(slug: str, k: Optional[int], picks: Optional[Dict[str, Any]], data_dir=None, orphic=_orphic) -> Dict[str, Any]:
    book = _book(slug, data_dir)
    p = _pass(book, k)
    if p is None:
        return {"error": "no such pass"}
    d = _dir(slug, data_dir) / f"pass-{p['pass']}"
    files = [t["file"] for t in p["takes"]]
    arg = "best" if not picks else json.dumps({str(int(b)): int(t) - 1 for b, t in picks.items()})
    out = d / f"comp-{datetime.now().strftime('%H%M%S')}.wav"
    got = orphic(["comp", str(d / "brief.yaml"), "--takes", *files, "--picks", arg, "--out", str(out)])
    if got.get("error"):
        return got
    scored = orphic(["score", str(d / "brief.yaml"), "--takes", str(out)])
    r = (scored.get("takes") or [{}])[0]
    return {"comp": str(out), "picks": {b: t + 1 for b, t in (got.get("picks") or {}).items()},
            "hit": f"{r.get('hit')}/{r.get('of')}" if r else None,
            "bars": " ".join(f"{b['hit']}/{b['of']}" for b in r.get("bars") or [])}


def vocal(slug: str, k: Optional[int], take: Optional[int], chain, rig: Optional[str], record: Optional[str],
          data_dir=None, run: Optional[Callable] = None) -> Dict[str, Any]:
    """A take through a vocal chain, measured (Plans e8b1aa35): dry, through the chain, and
    against a song she's heard, whose lead vocal is pulled out for this call only and not
    kept. The kept take by default. A chain she likes goes on her belt with the studio's rig."""
    import tempfile
    import studio as ST
    run = run or subprocess.run
    book = _book(slug, data_dir)
    if k is None and take is None and book.get("kept"):
        file, which = book["kept"]["file"], {"pass": book["kept"]["pass"], "take": book["kept"]["take"]}
    else:
        p = _pass(book, k)
        if p is None:
            return {"error": "no takes yet (action takes)" if not book["passes"] else "no such pass"}
        t = next((t for t in p["takes"] if t["take"] == int(take or 1)), None)
        if t is None:
            return {"error": f"pass {p['pass']} has takes 1 to {len(p['takes'])}"}
        file, which = t["file"], {"pass": p["pass"], "take": t["take"]}
    if not Path(file).exists():
        return {"error": "that take's audio is gone"}
    full = []
    if rig:
        rp = ST._belt(data_dir) / f"{rig}.json"
        if not rp.exists():
            return {"error": f"no rig {rig!r} on my belt"}
        full += json.loads(rp.read_text()).get("chain") or []
    full += list(chain or [])
    args = ["nice", "-n", "10", ST.ORPHIC, "vocal", str(file)]
    if full:
        out = _dir(slug, data_dir) / f"pass-{which['pass']}" / f"vocal-{which['take']}-{datetime.now().strftime('%H%M%S')}.wav"
        args += ["--chain", json.dumps(full), "--out", str(out)]

    def measure(extra: List[str]) -> Dict[str, Any]:
        r = run(args + extra, capture_output=True, text=True, timeout=ORPHIC_TIMEOUT)
        try:
            return json.loads((r.stdout or "").strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": f"orphic vocal failed: {(r.stderr or r.stdout or '').strip()[-400:]}"}

    if record:
        with tempfile.TemporaryDirectory(prefix="booth-against-") as tmp:
            got = ST._record_stem(record, Path(tmp), "lead")
            if "error" in got:
                return got
            rep = measure(["--against", str(got["stem"])])
            song = got["title"]
    else:
        rep, song = measure([]), None
    if rep.get("error"):
        return {"error": rep["error"]}
    rep.pop("take", None)
    res = {**which, "chain": full, **rep}
    if song:
        res["against_song"] = song
    return res


def status(slug: str, data_dir=None) -> Dict[str, Any]:
    book = _book(slug, data_dir)
    return {"passes": [_summary(p) for p in book["passes"]], "kept": book.get("kept"),
            "notes_for_next_pass": book.get("notes") or []}


def handle(a: Dict[str, Any], data_dir=None) -> Dict[str, Any]:
    if not enabled():
        return {"error": "my booth isn't switched on right now"}
    slug = (a.get("project") or "").strip()
    if not SLUG.match(slug):
        return {"error": "which project (its slug)?"}
    act = (a.get("action") or "").strip()
    if act == "brief":
        return brief(slug, a.get("brief") or "", data_dir)
    if act == "takes":
        return takes(slug, a.get("takes") or DEFAULT_TAKES, a.get("follow"), data_dir)
    if act == "note":
        return note(slug, a.get("note") or "", data_dir)
    if act == "keep":
        return keep(slug, a.get("pass"), a.get("take"), data_dir)
    if act == "repaint":
        return repaint(slug, data_dir)
    if act == "comp":
        return comp(slug, a.get("pass"), a.get("picks"), data_dir)
    if act == "status":
        return status(slug, data_dir)
    if act == "vocal":
        return vocal(slug, a.get("pass"), a.get("take"), a.get("chain"), (a.get("rig") or "").strip() or None,
                     (a.get("record") or "").strip() or None, data_dir)
    return {"error": "action is one of brief, takes, note, keep, repaint, comp, status, vocal"}


def booth_tools(default_project: Optional[str] = None) -> Dict[str, Any]:
    """The booth for a workshop session, by its lever (beside the studio)."""
    if not enabled():
        return {}

    async def run(a):
        a = dict(a or {})
        if default_project and not a.get("project"):
            a["project"] = default_project
        try:
            return await asyncio.to_thread(handle, a)
        except Exception as e:
            logger.warning(f"[booth] {e}", exc_info=True)
            return {"error": f"the booth failed: {type(e).__name__}: {e}"}
    return {"booth": (TOOL, run)}
