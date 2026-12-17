"""The emergency wall at the vessel's own send chokepoints (email, social, Discord).

emergency_wall.py (a verbatim copy of Chapter-House/tools/emergency_wall.py) does
the checking; this is the one call each chokepoint makes. Babelr posts and DMs are
walled in the Babelr agent client, which the Babelr organ sends through.

Kohl, 2026-12-17: a hard, deterministic block on contacting emergency services,
for every agent. Plans: "No agent calls emergency services on a human's behalf".
"""
from __future__ import annotations

import os

import emergency_wall


def refuse(channel: str, to=None, text: str | None = None, asked: str | None = None) -> str | None:
    """None when the send may go; otherwise the reason it may not (already logged).
    to: one address/handle or a list; text: everything that would be sent."""
    why = emergency_wall.verdict(to=to, text=text, asked=asked)
    if why:
        emergency_wall.log_block(os.environ.get("DAEMON_NAME") or "vessel", channel, why, to=to, text=text)
        return f"The emergency wall refused this ({why}). Not sent. No agent contacts emergency services on a person's behalf."
    return None
