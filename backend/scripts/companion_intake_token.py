#!/usr/bin/env python3
"""
Print a token carrying only the companion-intake role, signed by this vessel
(Plans e52fe620). It reaches one route, POST
/admin/companions/<label>/interpretation/pending: a companion's own handoff,
staged for the person to read. It can't read anything, file anything, or
reach any other route.

For the house's MCP server, as a token command run per call:

    BABELR_MCP_VESSEL_TOKEN_COMMAND="cd <vessel>/backend && venv/bin/python scripts/companion_intake_token.py"

    --hours N   lifetime (default 1, at most 24)
"""
import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from auth import INTAKE_USER_ID, ROLE_COMPANION_INTAKE, create_access_token  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
ap.add_argument("--hours", type=float, default=1.0)
a = ap.parse_args()
if not 0 < a.hours <= 24:
    sys.exit("--hours must be more than 0 and at most 24")
print(create_access_token(INTAKE_USER_ID, roles=[ROLE_COMPANION_INTAKE], display_name="Companion intake",
                          expires_delta=timedelta(hours=a.hours)))
