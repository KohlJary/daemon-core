"""python -m dark_house [--date YYYY-MM-DD] [--write]

Prints the dark-house report for a day (default: yesterday) as JSON. Reads only,
unless --write, which also saves it where the nightly job would."""
import argparse
import json
import sys
from datetime import date, timedelta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dark_house", description=__doc__.splitlines()[2])
    ap.add_argument("--date", help="the local day to report (YYYY-MM-DD); default yesterday")
    ap.add_argument("--write", action="store_true", help="also write it to DARK_HOUSE_DIR")
    args = ap.parse_args(argv)
    day = date.fromisoformat(args.date) if args.date else date.today() - timedelta(days=1)
    from dark_house import report
    if args.write:
        print(report.write(day), file=sys.stderr)
    print(json.dumps(report.build(day), indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
