"""No frontend talks to a hardcoded tunnel host.

12-24 (outside audit, Wren): mobile onboarding opened its WebSocket to a quick-tunnel
hostname from 2025-12 that nobody in the house controls, with the person's access token in
the query string. Quick-tunnel names are random and expire, so the next holder of the name
receives the token. Frontends take their host from config (EXPO_PUBLIC_RELAY_URL, VITE_*).
"""
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FRONTENDS = ("admin-frontend", "mobile-frontend", "operator-frontend", "tui-frontend",
             "godot-frontend", "smart-speaker", "cass-relay")
TUNNEL = re.compile(r"[a-z0-9-]+\.(?:trycloudflare\.com|ngrok(?:-free)?\.(?:io|app|dev)|loca\.lt|"
                    r"serveo\.net|localtunnel\.me|localhost\.run)", re.I)
SOURCE = (".ts", ".tsx", ".js", ".jsx", ".json", ".py", ".gd", ".html", ".env.example", ".cfg", ".toml")


def _tracked():
    out = subprocess.run(["git", "ls-files", *FRONTENDS], cwd=REPO, capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip("not a git checkout")
    return [REPO / p for p in out.stdout.splitlines() if p.endswith(SOURCE) and "node_modules" not in p]


@pytest.mark.unit
def test_no_frontend_names_a_tunnel_host():
    hits = []
    for path in _tracked():
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            m = TUNNEL.search(line)
            if m:
                hits.append(f"{path.relative_to(REPO)}:{n}: {m.group(0)}")
    assert not hits, "hardcoded tunnel hosts (take the host from config):\n" + "\n".join(hits)


@pytest.mark.unit
def test_the_pattern_catches_the_one_that_was_there():
    assert TUNNEL.search("const WS_BASE_URL = 'wss://serial-around-described-cut.trycloudflare.com/ws';")
