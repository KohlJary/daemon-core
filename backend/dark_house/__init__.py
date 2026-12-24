"""The dark-house daily report (report.py): what in a daemon's house is dark or stuck.
No model calls. CLI: python -m dark_house [--date YYYY-MM-DD] [--write]."""
from .report import build, nightly, report_dir, report_path, write  # noqa: F401
