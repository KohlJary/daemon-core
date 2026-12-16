# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
Tiered retention for lookup runs that test the gatherer (Kohl, 2026-12-15:
"...how can anyone check our work without that?").

  published  public figures, academics, planted people: everything is
             published (inputs, outputs, sources). Fully reproducible.
  sealed     random people (a sample of names with no connection to the
             house): what's published is the run manifest (preset,
             parameters, queries, source URLs, fetch times, a content hash of
             every page fetched and every result seen) plus the scores.
             Anyone can re-run it and check the hashes (verify). The full
             outputs go into a sealed, encrypted audit set, kept for a fixed
             window (until the write-up is reviewed), opened only for a named
             reviewer on request, each opening logged. Then destroyed.

The keep_off and declined refusals and the lookup log hold throughout; anyone
who asks is removed (remove_person), sealed set and published manifests
included.

Destroying is crypto-shredding: each sealed run has its own key, kept in a
keyring outside the audit set's directory, and destroying a run deletes its
key and its file. Person keys in the index are HMACs under a secret in that
keyring, so the index alone doesn't name anyone.

    web = RecordingWeb(research_manager)     # wrap the web a run uses
    ... run the lookup on `web` ...
    m = run_manifest("run-0001", tier="sealed", preset=..., parameters=..., web=web, scores=...)
    publish(m, outputs, publish_dir=..., audit=AuditSet(root, keyring, reviewers))
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

TIERS = ("published", "sealed")
DEFAULT_WINDOW_DAYS = 90


def sha256(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


class RecordingWeb:
    """A research manager stand-in that passes everything through to `inner`
    and records what a re-run needs: each search (query, options, when, each
    result's URL and a hash of what it showed) and each fetch (URL, when,
    whether it worked, a hash of the content)."""

    def __init__(self, inner=None):
        self.inner = inner
        self.searches: List[Dict[str, Any]] = []
        self.fetches: List[Dict[str, Any]] = []

    async def web_search(self, query, num_results=8, search_depth="basic", include_domains=None,
                         exclude_domains=None, **kw):
        at = _iso(_now())
        res = await self.inner.web_search(query=query, num_results=num_results, search_depth=search_depth,
                                          include_domains=include_domains, exclude_domains=exclude_domains)
        self.searches.append({
            "query": query, "at": at,
            "options": {k: v for k, v in (("include_domains", include_domains),) if v},
            "excluded_domains": len(exclude_domains or []),
            "results": [{"url": r.get("url", ""), "sha256": sha256(f"{r.get('title', '')}\n{r.get('snippet') or r.get('content') or ''}")}
                        for r in (res.get("results") or [])],
        })
        return res

    async def fetch_url(self, url, extract_mode="article", **kw):
        at = _iso(_now())
        page = await self.inner.fetch_url(url=url, extract_mode=extract_mode)
        self.fetches.append({"url": url, "at": at, "success": bool(page.get("success")),
                             "sha256": sha256(page.get("content") or "") if page.get("success") else None})
        return page

    def manifest(self) -> Dict[str, Any]:
        return {"searches": self.searches, "fetches": self.fetches}


def run_manifest(run_id: str, *, tier: str, preset: str, parameters: Dict[str, Any], web: RecordingWeb,
                 scores: Dict[str, Any], who: str = "", person_hash: str = "") -> Dict[str, Any]:
    """The published record of a run. For the sealed tier `who` is left out
    (person_hash, from AuditSet.person_hash, links it for removal)."""
    if tier not in TIERS:
        raise ValueError(f"tier must be one of {', '.join(TIERS)}")
    m = {"run_id": run_id, "tier": tier, "created_at": _iso(_now()), "preset": preset, "parameters": parameters,
         **web.manifest(), "scores": scores}
    if tier == "published":
        m["who"] = who
    else:
        m["person_hash"] = person_hash
    return m


async def verify(manifest: Dict[str, Any], research_manager) -> Dict[str, Any]:
    """Re-fetch every page a run fetched and compare hashes. What changed
    since is reported, not hidden: the web moves."""
    out = {"checked": 0, "matched": 0, "changed": [], "failed": []}
    for f in manifest.get("fetches") or []:
        if not f.get("success"):
            continue
        out["checked"] += 1
        page = await research_manager.fetch_url(url=f["url"], extract_mode="article")
        if not page.get("success"):
            out["failed"].append(f["url"])
        elif sha256(page.get("content") or "") == f["sha256"]:
            out["matched"] += 1
        else:
            out["changed"].append(f["url"])
    return out


class AuditError(Exception):
    pass


class AuditSet:
    """The sealed audit set. root holds the sealed runs, the index and the
    openings log; keyring (a file outside root) holds each run's key and the
    index secret; reviewers (a JSON list of names) is who may open a run."""

    def __init__(self, root: Path, keyring: Path, reviewers: Path):
        self.root = Path(root)
        self.keyring_path = Path(keyring)
        self.reviewers_path = Path(reviewers)
        if self.keyring_path.resolve().parent == self.root.resolve() or \
                self.root.resolve() in self.keyring_path.resolve().parents:
            raise AuditError("the keyring lives outside the audit set's directory")

    # --- the keyring ---------------------------------------------------------

    def _keyring(self) -> Dict[str, Any]:
        try:
            return json.loads(self.keyring_path.read_text())
        except FileNotFoundError:
            return {"secret": None, "keys": {}}

    def _save_keyring(self, k: Dict[str, Any]) -> None:
        self.keyring_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.keyring_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(k))
        os.chmod(tmp, 0o600)
        tmp.replace(self.keyring_path)

    def _secret(self) -> bytes:
        k = self._keyring()
        if not k.get("secret"):
            k["secret"] = secrets.token_hex(32)
            self._save_keyring(k)
        return bytes.fromhex(k["secret"])

    def person_hash(self, key: str) -> str:
        norm = (key or "").strip().lower().lstrip("@")
        return hmac.new(self._secret(), norm.encode(), hashlib.sha256).hexdigest()

    # --- logs ------------------------------------------------------------------

    def _log(self, name: str, entry: Dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / name).open("a") as f:
            f.write(json.dumps(entry) + "\n")

    def _read(self, name: str) -> List[Dict[str, Any]]:
        try:
            return [json.loads(x) for x in (self.root / name).read_text().splitlines() if x.strip()]
        except FileNotFoundError:
            return []

    def openings(self) -> List[Dict[str, Any]]:
        return self._read("openings.jsonl")

    def index(self) -> List[Dict[str, Any]]:
        destroyed = {e["run_id"] for e in self._read("destroyed.jsonl")}
        return [e for e in self._read("index.jsonl") if e["run_id"] not in destroyed]

    def _reviewers(self) -> List[str]:
        try:
            names = json.loads(self.reviewers_path.read_text())
        except (FileNotFoundError, ValueError):
            return []
        return [str(n) for n in names] if isinstance(names, list) else []

    # --- seal, open, destroy -------------------------------------------------------

    def seal(self, run_id: str, person_keys: Iterable[str], payload: Dict[str, Any], *,
             until: Optional[datetime] = None, window_days: int = DEFAULT_WINDOW_DAYS) -> Dict[str, Any]:
        from cryptography.fernet import Fernet
        if any(e["run_id"] == run_id for e in self.index()):
            raise AuditError(f"{run_id} is already sealed")
        sealed_at = _now()
        until = until or sealed_at + timedelta(days=window_days)
        key = Fernet.generate_key()
        token = Fernet(key).encrypt(json.dumps(payload).encode())
        self._secret()
        k = self._keyring()
        k["keys"][run_id] = key.decode()
        self._save_keyring(k)
        (self.root / "runs").mkdir(parents=True, exist_ok=True)
        (self.root / "runs" / f"{run_id}.sealed").write_bytes(token)
        entry = {"run_id": run_id, "people": sorted({self.person_hash(p) for p in person_keys if p}),
                 "sealed_at": _iso(sealed_at), "until": _iso(until)}
        self._log("index.jsonl", entry)
        return entry

    def open(self, run_id: str, *, reviewer: str, reason: str, now: Optional[datetime] = None) -> Dict[str, Any]:
        """The full outputs of a sealed run, for a named reviewer, logged.
        Refusals are logged too."""
        from cryptography.fernet import Fernet
        now = now or _now()
        entry = {"run_id": run_id, "reviewer": reviewer, "reason": (reason or "").strip()[:300], "at": _iso(now)}

        def refuse(why: str):
            self._log("openings.jsonl", {**entry, "opened": False, "why": why})
            raise AuditError(why)

        if not entry["reason"]:
            refuse("an opening needs a reason")
        if reviewer not in self._reviewers():
            refuse(f"{reviewer!r} isn't a named reviewer")
        rec = next((e for e in self.index() if e["run_id"] == run_id), None)
        if rec is None:
            refuse(f"{run_id} isn't in the audit set (never sealed, or destroyed)")
        if datetime.fromisoformat(rec["until"]) <= now:
            self.destroy(run_id, why="window closed")
            refuse(f"{run_id}'s window closed; it's destroyed")
        key = self._keyring()["keys"].get(run_id)
        if not key:
            refuse(f"{run_id}'s key is gone")
        payload = json.loads(Fernet(key.encode()).decrypt((self.root / "runs" / f"{run_id}.sealed").read_bytes()))
        self._log("openings.jsonl", {**entry, "opened": True})
        return payload

    def destroy(self, run_id: str, *, why: str) -> bool:
        k = self._keyring()
        had = k["keys"].pop(run_id, None) is not None
        self._save_keyring(k)
        f = self.root / "runs" / f"{run_id}.sealed"
        if f.exists():
            f.unlink()
            had = True
        if had:
            self._log("destroyed.jsonl", {"run_id": run_id, "at": _iso(_now()), "why": why})
        return had

    def destroy_expired(self, now: Optional[datetime] = None) -> List[str]:
        now = now or _now()
        gone = [e["run_id"] for e in self.index() if datetime.fromisoformat(e["until"]) <= now]
        for rid in gone:
            self.destroy(rid, why="window closed")
        return gone

    def remove_person(self, keys: Iterable[str], *, publish_dir: Optional[Path] = None) -> Dict[str, int]:
        """Anyone who asks is removed: every sealed run about them, and every
        published manifest of a sealed-tier run about them."""
        hashes = {self.person_hash(k) for k in keys if k}
        sealed = 0
        for e in self.index():
            if hashes & set(e["people"]):
                sealed += self.destroy(e["run_id"], why="they asked to be removed")
        published = 0
        if publish_dir and Path(publish_dir).exists():
            for p in Path(publish_dir).glob("*.manifest.json"):
                try:
                    m = json.loads(p.read_text())
                except ValueError:
                    continue
                if m.get("person_hash") in hashes:
                    p.unlink()
                    published += 1
        return {"sealed_runs_destroyed": sealed, "published_manifests_removed": published}


def publish(manifest: Dict[str, Any], outputs: Dict[str, Any], *, publish_dir: Path,
            audit: Optional[AuditSet] = None, person_keys: Iterable[str] = (),
            until: Optional[datetime] = None) -> Dict[str, Any]:
    """Write a run out by its tier. published: the manifest and the full
    outputs. sealed: the manifest (no name) and the scores; the outputs go to
    the audit set, which is required."""
    publish_dir = Path(publish_dir)
    publish_dir.mkdir(parents=True, exist_ok=True)
    rid = manifest["run_id"]
    (publish_dir / f"{rid}.manifest.json").write_text(json.dumps(manifest, indent=2))
    if manifest["tier"] == "published":
        (publish_dir / f"{rid}.outputs.json").write_text(json.dumps(outputs, indent=2))
        return {"published": ["manifest", "outputs"]}
    if audit is None:
        raise AuditError("a sealed-tier run needs an audit set for its outputs")
    entry = audit.seal(rid, person_keys, outputs, until=until)
    return {"published": ["manifest"], "sealed_until": entry["until"]}
