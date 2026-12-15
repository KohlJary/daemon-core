"""
Install the free Classic build of Dwarf Fortress with DFHack, for daemons to play.

    python -m dwarf_fortress install          # newest working pair, into DF_HOME
    python -m dwarf_fortress launch --headless

Dwarf Fortress Classic is free from Bay 12 Games (bay12games.com/dwarves). It's
downloaded from there onto the machine that plays it; it's never committed or
redistributed from here. DFHack comes from its GitHub releases.

The pair is checked, not assumed: DFHack recognizes a DF build by the md5 of the
`dwarfort` binary, listed per build in hack/symbols.xml. The install only counts
when the downloaded binary's md5 is in a "linux64 CLASSIC" table of the DFHack
that's installed with it. If the newest DF has no DFHack release yet, the next
older DF version is tried.

Layout under DF_HOME (default ~/.local/share/daemon-core/dwarf-fortress):
    game/           DF and DFHack, unpacked together; game/dfhack-run is the connector's way in
    userdata/       XDG_DATA_HOME for the game: its prefs and saves, apart from any other DF
    downloads/      the two archives as downloaded
    manifest.json   versions, URLs, sha256 of each archive, and the md5 match

System dependencies (not bundled by DF Classic): SDL2 and SDL2_image
(Arch: sdl2 sdl2_image; Debian/Ubuntu: libsdl2-2.0-0 libsdl2-image-2.0-0).
Xvfb for running it with no screen.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ENV_HOME = "DF_HOME"
DEFAULT_HOME = Path.home() / ".local" / "share" / "daemon-core" / "dwarf-fortress"

BAY12 = "https://www.bay12games.com/dwarves/"
BAY12_OLDER = BAY12 + "older_versions.html"
DFHACK_RELEASES = "https://api.github.com/repos/DFHack/dfhack/releases?per_page=100"
UA = "daemon-core-df-installer"

# DFHack's port for this install, written to game/dfhack-config/remote-server.json, which
# both the game and dfhack-run read. Not DFHack's default 5000, so the connector never
# reaches some other DF on the machine (a Steam copy, a lab) by accident. DFHACK_PORT at
# install time picks another.
DEFAULT_PORT = 5050

DF_TARBALL = re.compile(r"df_(\d+)_(\d+)_linux\.tar\.bz2")


def df_home() -> Path:
    return Path(os.environ.get(ENV_HOME, "").strip() or DEFAULT_HOME).expanduser()


def installed_dfhack_run(home: Optional[Path] = None) -> Optional[Path]:
    p = (home or df_home()) / "game" / "dfhack-run"
    return p if p.exists() else None


# -- finding a pair -------------------------------------------------------------

def _get(url: str, timeout: float = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def df_versions(pages: Optional[List[str]] = None) -> List[Tuple[int, int]]:
    """Classic Linux builds on Bay 12's pages, newest first, as (major, minor): 53.17 is (53, 17)."""
    if pages is None:
        pages = [_get(BAY12).decode("utf-8", "replace"), _get(BAY12_OLDER).decode("utf-8", "replace")]
    found = {(int(a), int(b)) for page in pages for a, b in DF_TARBALL.findall(page)}
    return sorted(found, reverse=True)


def df_url(version: Tuple[int, int]) -> str:
    return f"{BAY12}df_{version[0]}_{version[1]:02d}_linux.tar.bz2"


def dfhack_release(version: Tuple[int, int], releases: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The newest full (not pre-) DFHack release for this DF version, with its Linux asset."""
    prefix = f"{version[0]}.{version[1]:02d}-r"
    best = None
    for rel in releases:
        if rel.get("draft") or rel.get("prerelease") or not str(rel.get("tag_name", "")).startswith(prefix):
            continue
        asset = next((a for a in rel.get("assets", []) if a.get("name", "").endswith("Linux-64bit.tar.bz2")), None)
        if asset is None:
            continue
        if best is None or rel.get("published_at", "") > best[0].get("published_at", ""):
            best = (rel, asset)
    if best is None:
        return None
    rel, asset = best
    return {"tag": rel["tag_name"], "url": asset["browser_download_url"], "name": asset["name"]}


def classic_md5s(symbols_xml: str) -> Dict[str, str]:
    """md5 -> table name, for every linux64 CLASSIC table in DFHack's symbols.xml."""
    out = {}
    for m in re.finditer(r"<symbol-table name='([^']*linux64 CLASSIC[^']*)'[^>]*>\s*<md5-hash value='([0-9a-f]{32})'",
                         symbols_xml):
        out[m.group(2)] = m.group(1)
    return out


# -- installing -------------------------------------------------------------------

def _file_hash(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        tmp.rename(dest)
    return dest


def _extract(archive: Path, into: Path) -> None:
    with tarfile.open(archive, "r:bz2") as t:
        t.extractall(into, filter="data")


def install(home: Optional[Path] = None, *, log=print, fetch_releases=None) -> Dict[str, Any]:
    """Download and unpack the newest DF Classic + DFHack pair that DFHack supports. Returns the manifest."""
    home = home or df_home()
    releases = fetch_releases() if fetch_releases else json.loads(_get(DFHACK_RELEASES))
    tried = []
    for version in df_versions()[:6]:
        rel = dfhack_release(version, releases)
        if rel is None:
            tried.append(f"{version[0]}.{version[1]:02d}: no DFHack release")
            continue
        manifest = _install_pair(home, version, rel, log)
        if manifest.get("verified"):
            return manifest
        tried.append(f"{version[0]}.{version[1]:02d} + {rel['tag']}: binary md5 not in DFHack's CLASSIC tables")
    raise RuntimeError("no DF Classic + DFHack pair found: " + "; ".join(tried))


def _install_pair(home: Path, version: Tuple[int, int], rel: Dict[str, Any], log) -> Dict[str, Any]:
    v = f"{version[0]}.{version[1]:02d}"
    downloads = home / "downloads"
    log(f"DF Classic {v}: {df_url(version)}")
    df_tar = _download(df_url(version), downloads / Path(df_url(version)).name)
    log(f"DFHack {rel['tag']}: {rel['url']}")
    hack_tar = _download(rel["url"], downloads / rel["name"])

    staging = home / "game.new"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    _extract(df_tar, staging)
    _extract(hack_tar, staging)

    md5 = _file_hash(staging / "dwarfort", "md5")
    table = classic_md5s((staging / "hack" / "symbols.xml").read_text(errors="replace")).get(md5)
    manifest = {
        "df_version": v, "df_build": "classic", "df_url": df_url(version), "df_sha256": _file_hash(df_tar, "sha256"),
        "dfhack_version": rel["tag"], "dfhack_url": rel["url"], "dfhack_sha256": _file_hash(hack_tar, "sha256"),
        "dwarfort_md5": md5, "dfhack_symbol_table": table, "verified": table is not None,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    if table is None:
        shutil.rmtree(staging)
        return manifest
    game = home / "game"
    if game.exists():
        shutil.rmtree(game)
    staging.rename(game)
    (home / "userdata").mkdir(exist_ok=True)
    manifest["dfhack_port"] = write_port(game)
    (home / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    log(f"installed in {game} (DFHack knows this binary as '{table}')")
    return manifest


def write_port(game: Path, port: Optional[int] = None) -> int:
    port = int(port or os.environ.get("DFHACK_PORT") or DEFAULT_PORT)
    cfg = game / "dfhack-config"
    cfg.mkdir(exist_ok=True)
    (cfg / "remote-server.json").write_text(json.dumps({"allow_remote": False, "port": port}, indent=1) + "\n")
    return port


# -- running it --------------------------------------------------------------------

def game_env(home: Optional[Path] = None, display: Optional[str] = None) -> Dict[str, str]:
    """The environment DF runs in: its own XDG_DATA_HOME, so its prefs and saves stay in DF_HOME."""
    home = home or df_home()
    env = dict(os.environ)
    env["XDG_DATA_HOME"] = str(home / "userdata")
    if display:
        env["DISPLAY"] = display
    return env


def launch(home: Optional[Path] = None, *, headless: bool = False, display: str = ":78",
           log_path: Optional[Path] = None) -> Dict[str, int]:
    """Start DF with DFHack (and an Xvfb display when headless). Returns the pids.
    DFHack listens on the install's port (manifest dfhack_port); dfhack-run reads the same file."""
    home = home or df_home()
    game = home / "game"
    if not (game / "dfhack").exists():
        raise RuntimeError(f"no DF install in {game}; run: python -m dwarf_fortress install")
    pids = {}
    if headless:
        xvfb = shutil.which("Xvfb")
        if not xvfb:
            raise RuntimeError("headless needs Xvfb")
        x = subprocess.Popen([xvfb, display, "-screen", "0", "1280x960x24", "-nolisten", "tcp"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        pids["xvfb"] = x.pid
        time.sleep(1)
    out = open(log_path or home / "launch.log", "ab")
    p = subprocess.Popen(["./dfhack"], cwd=game, env=game_env(home, display if headless else None),
                         stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
    pids["dwarf_fortress"] = p.pid
    return pids
