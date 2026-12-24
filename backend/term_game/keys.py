"""Keys a daemon may press in a terminal game: one printable character, or a name. The same
table as the house arcade's (~/house/arcade/arcade.py NAMED_KEYS), so a key means the same
locally and through the arcade."""
from __future__ import annotations

from typing import Any, Dict, List

MAX_KEYS = 30
NAMED: Dict[str, bytes] = {
    "Enter": b"\r", "Esc": b"\x1b", "Tab": b"\t", "Backspace": b"\x7f", "Space": b" ",
    "Up": b"\x1b[A", "Down": b"\x1b[B", "Right": b"\x1b[C", "Left": b"\x1b[D",
    **{f"C-{c}": bytes([ord(c) - 96]) for c in "abcdefghijklmnopqrstuvwxyz"},
}
NAMES = ", ".join(n for n in NAMED if not n.startswith("C-")) + ", C-a..C-z"


def check(keys: Any) -> List[str]:
    """The keys as a list, or ValueError. A string is its characters."""
    if isinstance(keys, str):
        keys = list(keys)
    if not isinstance(keys, list) or not keys:
        raise ValueError("keys: a string of characters, or a list of keys")
    if len(keys) > MAX_KEYS:
        raise ValueError(f"at most {MAX_KEYS} keys at a time")
    out = []
    for k in keys:
        k = str(k)
        if not (k in NAMED or (len(k) == 1 and 32 <= ord(k) < 127)):
            raise ValueError(f"not a key: {k!r} (one printable character, or one of {NAMES})")
        out.append(k)
    return out


def encode(key: str) -> bytes:
    return NAMED.get(key) or key.encode()
