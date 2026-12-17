#!/usr/bin/env python3
"""Write the demo daemon's snapshot (demo_daemon.py, Plans eaff0505): Wren's made-up
Daybook and turn traces, for Babelr's Daybook to show anyone. Reads nothing live.

    python scripts/demo_snapshot.py --out ~/.config/house-panel/wren-demo.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="where to write the snapshot (JSON)")
    args = ap.parse_args()
    import demo_daemon
    snap = demo_daemon.build()
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(snap, indent=1))
    os.replace(tmp, out)
    print(f"{snap['label']}: {len(snap['daybook']['entries'])} entries, {len(snap['traces'])} traces, "
          f"{len(snap['daybook']['threads'])} threads -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
