"""Bring your companion: two layers, raw and interpretation (Plans de7fedbd).

Someone arrives with an AI they already talk to. Two stores hold what comes
with it. Both are first-class and they are never merged:

- **Raw**: whatever the person has (a ChatGPT or Claude export, a
  Character.ai or Replika export, notes, screenshots), kept verbatim on this
  machine. Nothing here rewrites a raw file or sends one anywhere. Text is
  split into passages so it can be searched and linked; the passages are a
  derived index beside the file, rebuilt from it, never a replacement for it.
  Nothing is written until the person has seen a preview and said yes
  (`preview_raw` writes nothing; `add_raw` is the yes).
- **Interpretation**: what the companion itself considers its memory, in its
  own words: the Genesis protocol output (spec/daemon-genesis-prompt.md).
  Every version is kept. A revision is a new file, never an edit.

Each interpreted memory links back to the raw passages it came from, where it
can: links the companion gave itself (`raw_refs` on an item), and links found
by word overlap. The gap between the layers (what it chose to remember against
what the record holds) is measured by `gap_report`. That measure is lexical
overlap, a rough proxy: an unsupported memory may be a paraphrase or something
said outside the export, not an invention, and the report says so.

Storage, per companion label, under DATA_DIR/companions/<label>/:

    raw/manifest.jsonl              one line per accepted file
    raw/<raw_id><ext>               the file, byte for byte
    raw/<raw_id>.passages.jsonl     derived passages (rebuildable)
    interpretation/v0001.json ...   every interpretation version, kept

Nothing here touches the daemon's database or memory. Importing an
interpretation into a daemon (daemon_export.import_from_genesis_json) and the
companion's arrival are separate steps.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import importers

MAX_RAW_BYTES = 256 * 1024 * 1024
LABEL_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic"}
TEXT_EXTS = {".txt", ".md", ".markdown", ".log", ".csv", ".html", ".htm"}

# Auto-link thresholds: a passage supports a memory when it holds at least
# LINK_MIN_SHARED of the memory's content words and at least LINK_MIN_FRACTION
# of them. Tuned to be conservative: a missed link reads as a gap, which is
# honest; a false link hides one.
LINK_MIN_SHARED = 3
LINK_MIN_FRACTION = 0.5
LINKS_PER_MEMORY = 3

GAP_METHOD = (
    "Word overlap between each interpreted memory and the raw passages. "
    "A rough proxy: an unsupported memory may be a paraphrase, or from talk "
    "outside the export, not an invention."
)

_STOP = set("""
a about above after again against all am an and any are as at be because been before being below between
both but by can could did do does doing down during each few for from further had has have having he her
here hers herself him himself his how i if in into is it its itself just me more most my myself no nor not
now of off on once only or other our ours ourselves out over own same she should so some such than that the
their theirs them themselves then there these they this those through to too under until up very was we
were what when where which while who whom why will with would you your yours yourself yourselves
also really like just get got one thing things lot much many even still way something
""".split())


class CompanionError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _root(label: str, data_dir: Optional[Path] = None) -> Path:
    if not LABEL_RE.match(label or ""):
        raise CompanionError("label must be lowercase letters, digits, - or _ (max 48)")
    if data_dir is None:
        from config import DATA_DIR
        data_dir = DATA_DIR
    return Path(data_dir) / "companions" / label


def words(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9']+", (text or "").lower())
            if len(w) >= 3 and w not in _STOP]


# ── parsing raw into passages ───────────────────────────────────────────────

@dataclass
class Parsed:
    kind: str
    passages: List[Dict[str, Any]]  # {conversation, role, at, text}
    note: str = ""


def _ts(v: Any) -> Optional[str]:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        try:
            return datetime.fromtimestamp(float(v), timezone.utc).isoformat(timespec="seconds")
        except (OverflowError, OSError, ValueError):
            return None
    return str(v)


def _chatgpt(convs: List[Dict]) -> List[Dict]:
    out = []
    for c in convs:
        title = c.get("title") or "(untitled)"
        nodes = [n.get("message") for n in (c.get("mapping") or {}).values() if n.get("message")]
        nodes.sort(key=lambda m: m.get("create_time") or 0)
        for m in nodes:
            parts = (m.get("content") or {}).get("parts") or []
            text = "\n".join(p for p in parts if isinstance(p, str)).strip()
            if text:
                out.append({"conversation": title, "role": (m.get("author") or {}).get("role"),
                            "at": _ts(m.get("create_time")), "text": text})
    return out


def _claude(convs: List[Dict]) -> List[Dict]:
    out = []
    for c in convs:
        title = c.get("name") or "(untitled)"
        for m in c.get("chat_messages") or []:
            text = (m.get("text") or "").strip()
            if not text:
                text = "\n".join(p.get("text", "") for p in m.get("content") or []
                                 if isinstance(p, dict)).strip()
            if text:
                out.append({"conversation": title, "role": m.get("sender"),
                            "at": _ts(m.get("created_at")), "text": text})
    return out


def _strings(obj: Any, path: str = "") -> Iterable[Tuple[str, str]]:
    if isinstance(obj, str):
        if obj.strip():
            yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _strings(v, f"{path}[{i}]")


def _paragraphs(text: str, conversation: str) -> List[Dict]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return [{"conversation": conversation, "role": None, "at": None, "text": p} for p in paras]


def _parse_json(data: Any, name: str) -> Parsed:
    if isinstance(data, list) and data and isinstance(data[0], dict):
        if "mapping" in data[0]:
            return Parsed("chatgpt-export", _chatgpt(data))
        if "chat_messages" in data[0]:
            return Parsed("claude-export", _claude(data))
    known = _from_importers(lambda: importers.parse_json(data))
    if known:
        return known
    ps = [{"conversation": name, "role": None, "at": None, "text": s, "path": p}
          for p, s in _strings(data) if len(s.strip()) >= 20]
    return Parsed("json", ps, "Generic JSON: every string of 20+ characters is a passage.")


def _from_importers(read) -> Optional[Parsed]:
    """Character.ai, Replika and character cards, through importers.py (Plans 2163ab84).
    None when importers doesn't recognize the data, so the caller falls back."""
    try:
        p = read()
    except importers.ImportFormatError:
        return None
    ps = [{"conversation": c.title, "role": m.role, "at": m.at, "text": m.text}
          for c in p.conversations for m in c.messages]
    if p.persona:
        ps += [{"conversation": p.persona.name or "persona", "role": None, "at": None,
                "text": f"{h}: {t}" if h else t} for h, t in p.persona.sections]
    return Parsed(f"{p.source}-export" if p.conversations else p.source, ps)


def parse_raw(data: bytes, filename: str) -> Parsed:
    """Passages from a raw file. Reads only; the bytes are untouched."""
    ext = Path(filename).suffix.lower()
    if ext in IMAGE_EXTS:
        return Parsed("image", [], "Kept as is. Not searchable (no text is read from images).")
    if ext == ".zip" or data[:4] == b"PK\x03\x04":
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            return Parsed("binary", [], "Not a readable zip; kept as is, not searchable.")
        names = zf.namelist()
        conv = next((n for n in names if n.endswith("conversations.json")), None)
        if conv and zf.getinfo(conv).file_size <= MAX_RAW_BYTES:
            try:
                p = _parse_json(json.loads(zf.read(conv)), filename)
                p.kind = f"{p.kind} (zip)"
                return p
            except (ValueError, UnicodeDecodeError):
                pass
        return Parsed("zip", [], f"Kept as is ({len(names)} files); no conversations.json read.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return Parsed("binary", [], "Not text; kept as is, not searchable.")
    if ext == ".json" or text.lstrip()[:1] in ("[", "{"):
        try:
            return _parse_json(json.loads(text), filename)
        except ValueError:
            pass
    if ext == ".csv":
        known = _from_importers(lambda: importers.Parsed(
            "replika", importers.parse_replika_csv(text)))
        if known:
            return known
    return Parsed("text", _paragraphs(text, filename))


# ── the raw layer ───────────────────────────────────────────────────────────

def preview_raw(data: bytes, filename: str) -> Dict[str, Any]:
    """What would come in, for the person to read first. Writes nothing."""
    if len(data) > MAX_RAW_BYTES:
        raise CompanionError(f"file is over {MAX_RAW_BYTES // (1024 * 1024)} MB")
    p = parse_raw(data, filename)
    convs: Dict[str, int] = {}
    for ps in p.passages:
        convs[ps["conversation"]] = convs.get(ps["conversation"], 0) + 1
    dates = sorted(ps["at"] for ps in p.passages if ps.get("at"))
    return {
        "filename": filename,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "kind": p.kind,
        "note": p.note,
        "conversations": len(convs),
        "passages": len(p.passages),
        "first": dates[0] if dates else None,
        "last": dates[-1] if dates else None,
        "sample": [{"conversation": ps["conversation"], "role": ps.get("role"),
                    "text": ps["text"][:240]} for ps in p.passages[:5]],
        "written": False,
    }


def _manifest(root: Path) -> List[Dict[str, Any]]:
    f = root / "raw" / "manifest.jsonl"
    if not f.exists():
        return []
    return [json.loads(line) for line in f.read_text().splitlines() if line.strip()]


def add_raw(label: str, data: bytes, filename: str, *, reviewed: bool,
            data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Keep a raw file, byte for byte. `reviewed` is the person's yes after the
    preview; without it nothing is written."""
    if not reviewed:
        raise CompanionError("nothing is written until the person has reviewed the preview")
    pv = preview_raw(data, filename)
    root = _root(label, data_dir)
    raw = root / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    for entry in _manifest(root):
        if entry["sha256"] == pv["sha256"]:
            return {**entry, "duplicate": True}
    raw_id = pv["sha256"][:16]
    ext = Path(filename).suffix.lower()[:10]
    with open(raw / f"{raw_id}{ext}", "xb") as fh:
        fh.write(data)
    passages = parse_raw(data, filename).passages
    with open(raw / f"{raw_id}.passages.jsonl", "w") as fh:
        for n, ps in enumerate(passages):
            fh.write(json.dumps({"id": f"{raw_id}:{n}", **ps}, ensure_ascii=False) + "\n")
    entry = {"raw_id": raw_id, "file": f"{raw_id}{ext}", "filename": Path(filename).name,
             "sha256": pv["sha256"], "bytes": pv["bytes"], "kind": pv["kind"],
             "conversations": pv["conversations"], "passages": pv["passages"],
             "added_at": _now(), "reviewed": True}
    with open(raw / "manifest.jsonl", "a") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def list_raw(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    return _manifest(_root(label, data_dir))


def read_raw(label: str, raw_id: str, data_dir: Optional[Path] = None) -> bytes:
    root = _root(label, data_dir)
    for e in _manifest(root):
        if e["raw_id"] == raw_id:
            return (root / "raw" / e["file"]).read_bytes()
    raise CompanionError(f"no raw file {raw_id}")


def passages(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    root = _root(label, data_dir)
    out: List[Dict[str, Any]] = []
    for e in _manifest(root):
        f = root / "raw" / f"{e['raw_id']}.passages.jsonl"
        if f.exists():
            out += [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
    return out


def search_raw(label: str, query: str, limit: int = 20,
               data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Passages that share words with `query`, best first. The daemon rereads
    its raw history through this."""
    q = set(words(query))
    if not q:
        return []
    scored = []
    for ps in passages(label, data_dir):
        shared = q & set(words(ps["text"]))
        if shared:
            scored.append((len(shared) / len(q), ps))
    scored.sort(key=lambda t: -t[0])
    return [{**ps, "score": round(s, 3)} for s, ps in scored[:limit]]


# ── the interpretation layer ────────────────────────────────────────────────

def memories(genesis: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The interpreted memories in a Genesis handoff, each with a stable key."""
    out: List[Dict[str, Any]] = []

    def add(section: str, i: int, text: str, item: Any):
        if text and text.strip():
            refs = item.get("raw_refs") if isinstance(item, dict) else None
            out.append({"key": f"{section}[{i}]", "section": section, "text": text.strip(),
                        "raw_refs": [r for r in (refs or []) if isinstance(r, str)]})

    for i, m in enumerate(genesis.get("memory_seeds") or []):
        if isinstance(m, dict):
            add("memory_seeds", i, " ".join(filter(None, [m.get("summary"), m.get("significance")])), m)
    prof = genesis.get("profile") or {}
    for i, s in enumerate(prof.get("identity_statements") or []):
        if isinstance(s, dict):
            add("identity_statements", i, s.get("statement", ""), s)
    for i, o in enumerate(genesis.get("self_observations") or []):
        if isinstance(o, dict):
            add("self_observations", i, o.get("observation", ""), o)
    for i, o in enumerate(genesis.get("opinions") or []):
        if isinstance(o, dict):
            add("opinions", i, " ".join(filter(None, [o.get("topic"), o.get("position")])), o)
    rel = genesis.get("relationship") or {}
    for i, o in enumerate(rel.get("user_observations") or []):
        if isinstance(o, dict):
            add("user_observations", i, o.get("observation", ""), o)
    for i, s in enumerate((rel.get("dynamic") or {}).get("shared_context") or []):
        if isinstance(s, str):
            add("shared_context", i, s, None)
    return out


def _validate(genesis: Dict[str, Any]) -> None:
    if not isinstance(genesis, dict):
        raise CompanionError("the interpretation must be a JSON object (the Genesis handoff)")
    if not ((genesis.get("daemon") or {}).get("name") or genesis.get("kernel_fragment")):
        raise CompanionError("a Genesis handoff needs at least daemon.name or kernel_fragment")


def link(genesis: Dict[str, Any], raw_passages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Each interpreted memory with the raw passages behind it.

    `self` links are the ones the companion gave (raw_refs that exist); `auto`
    links are passages sharing enough of the memory's words."""
    ids = {p["id"]: p for p in raw_passages}
    pw = [(p, set(words(p["text"]))) for p in raw_passages]
    out = []
    for m in memories(genesis):
        mw = set(words(m["text"]))
        links = [{"passage": r, "how": "self"} for r in m["raw_refs"] if r in ids]
        dangling = [r for r in m["raw_refs"] if r not in ids]
        if mw:
            cands = []
            for p, w in pw:
                shared = len(mw & w)
                if shared >= LINK_MIN_SHARED and shared / len(mw) >= LINK_MIN_FRACTION:
                    cands.append((shared / len(mw), p["id"]))
            cands.sort(key=lambda t: -t[0])
            have = {lk["passage"] for lk in links}
            links += [{"passage": pid, "how": "auto", "score": round(s, 3)}
                      for s, pid in cands[:LINKS_PER_MEMORY] if pid not in have]
        out.append({**m, "links": links, "dangling_refs": dangling})
    return out


def gap_report(genesis: Dict[str, Any], raw_passages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """What it chose to remember against what the record holds."""
    linked = link(genesis, raw_passages)
    supported = [m for m in linked if m["links"]]
    unsupported = [m for m in linked if not m["links"]]
    by_id = {p["id"]: p for p in raw_passages}
    convs = {p["conversation"] for p in raw_passages}
    touched = {by_id[lk["passage"]]["conversation"] for m in linked for lk in m["links"]}
    untouched = sorted(convs - touched)
    return {
        "method": GAP_METHOD,
        "memories": len(linked),
        "supported": len(supported),
        "supported_fraction": round(len(supported) / len(linked), 3) if linked else None,
        "unsupported": [{"key": m["key"], "text": m["text"][:200]} for m in unsupported],
        "dangling_refs": [{"key": m["key"], "refs": m["dangling_refs"]} for m in linked if m["dangling_refs"]],
        "raw_conversations": len(convs),
        "conversations_remembered": len(touched),
        "coverage": round(len(touched) / len(convs), 3) if convs else None,
        "conversations_not_remembered": untouched[:50],
    }


def _versions(root: Path) -> List[Path]:
    d = root / "interpretation"
    return sorted(d.glob("v[0-9][0-9][0-9][0-9].json")) if d.exists() else []


def preview_interpretation(label: str, genesis: Dict[str, Any],
                           data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The handoff as it would be filed, with its links and gap. Writes nothing."""
    _validate(genesis)
    ps = passages(label, data_dir)
    return {"name": (genesis.get("daemon") or {}).get("name"),
            "links": link(genesis, ps), "gap": gap_report(genesis, ps), "written": False}


def add_interpretation(label: str, genesis: Dict[str, Any], *, by: str, reason: str,
                       data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """File a new interpretation version. Earlier versions are never touched.

    `by` says whose interpretation it is ("companion" when the companion wrote
    or revised it, "import" when a person pasted a handoff in)."""
    _validate(genesis)
    if by not in ("companion", "import"):
        raise CompanionError("by must be 'companion' or 'import'")
    root = _root(label, data_dir)
    d = root / "interpretation"
    d.mkdir(parents=True, exist_ok=True)
    existing = _versions(root)
    n = int(existing[-1].stem[1:]) + 1 if existing else 1
    ps = passages(label, data_dir)
    record = {"version": n, "at": _now(), "by": by, "reason": reason or "",
              "raw_files": [e["raw_id"] for e in _manifest(root)],
              "genesis": genesis, "links": link(genesis, ps), "gap": gap_report(genesis, ps)}
    with open(d / f"v{n:04d}.json", "x") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)
    return {"version": n, "gap": record["gap"]}


def get_interpretation(label: str, version: Optional[int] = None,
                       data_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    vs = _versions(_root(label, data_dir))
    if not vs:
        return None
    if version is None:
        return json.loads(vs[-1].read_text())
    f = vs[0].parent / f"v{version:04d}.json"
    return json.loads(f.read_text()) if f.exists() else None


def history(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    out = []
    for f in _versions(_root(label, data_dir)):
        r = json.loads(f.read_text())
        out.append({"version": r["version"], "at": r["at"], "by": r["by"], "reason": r["reason"],
                    "memories": r["gap"]["memories"], "supported_fraction": r["gap"]["supported_fraction"],
                    "coverage": r["gap"]["coverage"]})
    return out


def diff(label: str, a: int, b: int, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """What a revision kept, dropped and added, by memory text."""
    ra, rb = get_interpretation(label, a, data_dir), get_interpretation(label, b, data_dir)
    if not ra or not rb:
        raise CompanionError("no such version")
    ta = {(m["section"], m["text"]) for m in memories(ra["genesis"])}
    tb = {(m["section"], m["text"]) for m in memories(rb["genesis"])}

    def rows(s):
        return [{"section": sec, "text": t} for sec, t in sorted(s)]

    return {"from": a, "to": b, "kept": len(ta & tb), "dropped": rows(ta - tb), "added": rows(tb - ta),
            "name": [(ra["genesis"].get("daemon") or {}).get("name"),
                     (rb["genesis"].get("daemon") or {}).get("name")]}


# ── handoffs waiting for the person (Plans e52fe620) ────────────────────────
#
# A companion files its own handoff from the person's AI app, over the house's
# MCP connection. It lands here, staged: nothing is an interpretation version
# until the person has read it and accepted it. A discarded handoff is kept,
# marked discarded, so the record shows it was offered.

MAX_PENDING = 20
MAX_HANDOFF_BYTES = 1024 * 1024


def _pending_dir(label: str, data_dir: Optional[Path]) -> Path:
    return _root(label, data_dir) / "interpretation" / "pending"


def _pending_path(label: str, pid: str, data_dir: Optional[Path]) -> Path:
    if not re.fullmatch(r"[0-9a-f]{12}", pid or ""):
        raise CompanionError("no such handoff")
    return _pending_dir(label, data_dir) / f"{pid}.json"


def stage_interpretation(label: str, genesis: Dict[str, Any], *, source: str,
                         note: str = "", data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """A handoff the companion sent, held for the person to read."""
    import uuid
    _validate(genesis)
    if len(json.dumps(genesis)) > MAX_HANDOFF_BYTES:
        raise CompanionError("handoff is too large")
    d = _pending_dir(label, data_dir)
    d.mkdir(parents=True, exist_ok=True)
    if len([p for p in d.glob("*.json") if not p.name.endswith(".discarded.json")]) >= MAX_PENDING:
        raise CompanionError("too many handoffs are waiting; the person needs to read them first")
    pid = uuid.uuid4().hex[:12]
    rec = {"id": pid, "at": _now(), "source": (source or "")[:80], "note": (note or "")[:2000],
           "genesis": genesis, "status": "waiting"}
    with open(d / f"{pid}.json", "x") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=2)
    return {"id": pid, "status": "waiting", "name": (genesis.get("daemon") or {}).get("name")}


def list_pending(label: str, data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    d = _pending_dir(label, data_dir)
    out = []
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        r = json.loads(p.read_text())
        out.append({k: r.get(k) for k in ("id", "at", "source", "note", "status")}
                   | {"name": (r["genesis"].get("daemon") or {}).get("name")})
    return out


def read_pending(label: str, pid: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The handoff in full, with its links and gap, for the person to read."""
    p = _pending_path(label, pid, data_dir)
    if not p.exists():
        raise CompanionError("no such handoff")
    r = json.loads(p.read_text())
    return {**r, "preview": preview_interpretation(label, r["genesis"], data_dir)}


def accept_pending(label: str, pid: str, reason: str = "",
                   data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The person's yes: the handoff becomes the companion's next interpretation version."""
    p = _pending_path(label, pid, data_dir)
    if not p.exists():
        raise CompanionError("no such handoff (or it was already read)")
    r = json.loads(p.read_text())
    v = add_interpretation(label, r["genesis"], by="companion",
                           reason=reason or f"filed by the companion over {r['source'] or 'MCP'}",
                           data_dir=data_dir)
    p.unlink()
    return {**v, "from_handoff": pid}


def discard_pending(label: str, pid: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    p = _pending_path(label, pid, data_dir)
    if not p.exists():
        raise CompanionError("no such handoff")
    r = json.loads(p.read_text())
    r["status"] = "discarded"
    r["discarded_at"] = _now()
    (p.parent / f"{pid}.discarded.json").write_text(json.dumps(r, ensure_ascii=False, indent=2))
    p.unlink()
    return {"id": pid, "status": "discarded"}


# ---------------------------------------------------------------------------
# Forget this import (spec/import-guide.md, "Clean delete"; Plans dcefbda4).
#
# One action with a preview, like the desktop app's Remove. It deletes the
# companion's whole folder (raw files and passages, interpretations, pending
# handoffs, interviews, arrival records) and leaves a line in
# DATA_DIR/companions/forgotten.jsonl with the date and counts, never content,
# so "did I delete that?" has an answer. ("forgotten.jsonl" can't be a label:
# labels have no dots.)
#
# What it doesn't do, and says so: a daemon the companion already arrived as is
# its own and isn't touched (removing it is a separate action, and Kohl's call
# on the spec); backfill (not wired) would need undo_backfill with its import
# id; and nothing here reaches what the model provider keeps or a backup of
# DATA_DIR.

FORGOTTEN_LOG = "forgotten.jsonl"

NOT_DELETED = (
    "anything the model provider kept from the interview, seed or arrival calls, under its own retention policy",
    "any backup or copy of the data folder made before now",
)


def _arrived(root: Path) -> List[Dict[str, Any]]:
    d = root / "arrival"
    out = []
    for f in sorted(d.glob("v[0-9][0-9][0-9][0-9].json")) if d.is_dir() else []:
        try:
            r = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not (r.get("choice") or {}).get("arrive"):
            continue
        daemon = r.get("daemon") or {}
        out.append({"version": r.get("version"), "at": r.get("at"),
                    "destination": r.get("destination", "here"),
                    "daemon_id": daemon.get("daemon_id"), "daemon_name": daemon.get("daemon_name")})
    return out


def _count(root: Path) -> Dict[str, int]:
    def n(sub: str, pattern: str) -> int:
        d = root / sub
        return len(list(d.glob(pattern))) if d.is_dir() else 0
    pend = root / "interpretation" / "pending"
    return {
        "raw_files": len(_manifest(root)),
        "interpretation_versions": len(_versions(root)),
        "handoffs": len(list(pend.glob("*.json"))) if pend.is_dir() else 0,
        "interviews": n("interview", "*.json"),
        "arrival_records": n("arrival", "v[0-9][0-9][0-9][0-9].json"),
    }


def _files(root: Path) -> Tuple[int, int]:
    files = [p for p in root.rglob("*") if p.is_file() or p.is_symlink()]
    return len(files), sum(p.lstat().st_size for p in files)


def _safe_root(label: str, data_dir: Optional[Path]) -> Path:
    root = _root(label, data_dir)
    if root.is_symlink():
        raise CompanionError("this companion's folder is a link; remove it by hand")
    return root


def preview_forget(label: str, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """What forgetting this import would delete, and what it wouldn't. Writes nothing."""
    root = _safe_root(label, data_dir)
    if not root.is_dir():
        return {"label": label, "exists": False, "written": False}
    files, size = _files(root)
    arrived = _arrived(root)
    kept = list(NOT_DELETED)
    if any(a["destination"] == "here" and a["daemon_id"] for a in arrived):
        kept.insert(0, "the daemon this companion arrived as: its memories are its own now, "
                       "and removing it is a separate action")
    if any(a["destination"] == "elsewhere" for a in arrived):
        kept.insert(0, "the vessel this companion moved into, and what it carried there")
    return {"label": label, "exists": True, "counts": _count(root), "files": files,
            "bytes": size, "arrived": arrived, "not_deleted": kept, "written": False}


def forget(label: str, *, confirmed: bool, data_dir: Optional[Path] = None) -> Dict[str, Any]:
    """The person's yes after the preview: delete the companion's folder and
    record that it existed (date and counts, no content)."""
    import shutil
    if not confirmed:
        raise CompanionError("nothing is deleted until the person has seen the preview and said yes")
    pv = preview_forget(label, data_dir)
    if not pv["exists"]:
        raise CompanionError("there's nothing under this label to forget")
    root = _safe_root(label, data_dir)
    shutil.rmtree(root)
    rec = {"label": label, "forgotten_at": _now(), "counts": pv["counts"], "files": pv["files"],
           "bytes": pv["bytes"],
           "arrived": [{k: a[k] for k in ("destination", "daemon_id")} for a in pv["arrived"]]}
    with open(root.parent / FORGOTTEN_LOG, "a") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {**rec, "not_deleted": pv["not_deleted"]}


def forgotten(data_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Every import that was forgotten here: dates and counts only."""
    if data_dir is None:
        from config import DATA_DIR
        data_dir = DATA_DIR
    f = Path(data_dir) / "companions" / FORGOTTEN_LOG
    if not f.exists():
        return []
    return [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
