"""
Daemon Management

Functions for managing daemon records in the database.
"""

import uuid
from datetime import datetime

from .connection import get_db


def get_or_create_daemon(label: str = "cass", kernel_version: str = "temple-codex-1.0", name: str = "Cass") -> str:
    """
    Get existing daemon by label or create if doesn't exist.
    Returns the daemon ID.

    Args:
        label: Display label for the daemon (e.g., "cass", "test-daemon")
        kernel_version: The cognitive kernel version
        name: Entity name used in prompts (e.g., "Cass", "Aria")
    """
    with get_db() as conn:
        cursor = conn.execute(
            "SELECT id FROM daemons WHERE label = ?",
            (label,)
        )
        row = cursor.fetchone()

        if row:
            return row['id']

        # Create new daemon
        daemon_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO daemons (id, label, name, created_at, kernel_version, status)
               VALUES (?, ?, ?, ?, ?, 'active')""",
            (daemon_id, label, name, datetime.now().isoformat(), kernel_version)
        )
        print(f"Created daemon '{label}' (entity: {name}) with ID {daemon_id}")
        return daemon_id


def get_daemon_id() -> str:
    """This house's daemon: Cass in Kohl's house, or the one `house up` named (CASS_DAEMON_LABEL).
    Inside daemon_context.use(...), the daemon named there instead."""
    import os
    import daemon_context
    ref = daemon_context.current()
    if ref is not None:
        return get_or_create_daemon(ref.label, name=ref.name)
    return get_or_create_daemon(os.getenv("CASS_DAEMON_LABEL", "cass"),
                                name=os.getenv("CASS_DAEMON_NAME", "Cass"))


def default_daemon_id():
    """The daemon id a manager built without one falls back to.

    Inside daemon_context.use() for a daemon other than the process's own (Plans
    da6eb8e8), that daemon's id: the old fallback, the first row of `daemons`, would
    hand a second daemon the process daemon's id. Otherwise the first row, as every
    manager has always read it, so nothing changes for the process daemon. (In a house
    whose first row isn't the house's label, that first row and get_daemon_id() can
    differ; that's left as it was.) None when there are no daemons.
    """
    import daemon_context
    if daemon_context.other_label() is not None:
        return get_daemon_id()
    with get_db() as conn:
        row = conn.execute("SELECT id FROM daemons LIMIT 1").fetchone()
    return row[0] if row else None


def get_daemon_info(daemon_id: str) -> dict:
    """Get daemon info by ID."""
    with get_db() as conn:
        cursor = conn.execute(
            "SELECT id, label, name, created_at, kernel_version, status FROM daemons WHERE id = ?",
            (daemon_id,)
        )
        row = cursor.fetchone()
        if row:
            return {
                "id": row[0],
                "label": row[1],
                "name": row[2],  # Entity name for prompts
                "created_at": row[3],
                "kernel_version": row[4],
                "status": row[5],
            }
        return None


def get_daemon_entity_name(daemon_id: str) -> str:
    """Get the entity name for a daemon (used in system prompts)."""
    info = get_daemon_info(daemon_id)
    return info["name"] if info else "Cass"
