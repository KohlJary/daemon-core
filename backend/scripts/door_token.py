#!/usr/bin/env python3
"""
Print a token carrying only the door role, signed by this vessel (visitor_door.py,
Plans 579ee83a). It reaches POST /visitor/turn and GET /visitor/status and nothing
else. The door itself stays shut until the visitor_door lever is on.

The house's `./house door on` runs this inside the vessel container.

    --hours N     lifetime (default 720, at most 2160: 90 days)
"""
import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from auth import DOOR_USER_ID, ROLE_DOOR, create_access_token  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
ap.add_argument("--hours", type=float, default=720.0)
a = ap.parse_args()
if not 0 < a.hours <= 2160:
    sys.exit("--hours must be more than 0 and at most 2160")
print(create_access_token(DOOR_USER_ID, roles=[ROLE_DOOR], display_name="visitor-door",
                          expires_delta=timedelta(hours=a.hours)))
