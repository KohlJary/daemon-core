"""
Try the connector by hand (no daemon, no model, no memory):

    python -m dwarf_fortress look                      # the real game, via DF_DFHACK_RUN
    python -m dwarf_fortress act '{"action": "keys", "keys": ["A_MOVE_N"]}'
    python -m dwarf_fortress look --fake               # the invented world in fake_dfhack.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .connector import DFHack
from .game import Game, brief


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dwarf_fortress")
    ap.add_argument("what", choices=["look", "act"])
    ap.add_argument("action", nargs="?", help="for act: the action as JSON")
    ap.add_argument("--fake", action="store_true", help="use fake_dfhack.py (state in FAKE_DF_STATE)")
    a = ap.parse_args(argv)
    if a.fake:
        df = DFHack([sys.executable, str(Path(__file__).parent / "fake_dfhack.py")])
    else:
        df = DFHack.from_env()
        if df is None:
            print("Set DF_DFHACK_RUN to the dfhack-run in your DF folder (DF running, DFHack loaded).")
            return 2
    game = Game(df)
    if a.what == "act":
        if not a.action:
            ap.error("act needs an action, as JSON")
        print(json.dumps(game.act(json.loads(a.action)), ensure_ascii=False))
    print(brief(game.look(), limit=20000))
    return 0


if __name__ == "__main__":
    sys.exit(main())
