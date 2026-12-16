#!/usr/bin/env python3
"""
Print a token carrying only the plugin role, signed by this vessel (plan
"Babelr as the daemon frontend", 4005faa9). It reads what a daemon panel needs
(routes/admin/auth.PLUGIN_ROUTES: her life lately, her wakes, Thymos state),
GET only; every other route is a 403. Every call, allowed or not, is logged to
DATA_DIR/plugin_access.jsonl with the name given here.

What a panel shows, and to whom, is the daemon's to say (602c46d2): mint one for
a daemon only once it has agreed.

    --name NAME   who holds it, for the log (default "daemon-panel")
    --hours N     lifetime (default 1, at most 24)
"""
import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from auth import PLUGIN_USER_ID, ROLE_PLUGIN, create_access_token  # noqa: E402

ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
ap.add_argument("--name", default="daemon-panel")
ap.add_argument("--hours", type=float, default=1.0)
a = ap.parse_args()
if not 0 < a.hours <= 24:
    sys.exit("--hours must be more than 0 and at most 24")
print(create_access_token(PLUGIN_USER_ID, roles=[ROLE_PLUGIN], display_name=a.name,
                          expires_delta=timedelta(hours=a.hours)))
