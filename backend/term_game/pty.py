"""A terminal game in a pseudo-terminal, its screen read by pyte (a terminal emulator)."""
from __future__ import annotations

import os
import pty as _pty
import select
import signal
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import pyte

# Variables a game reads that must not leak in from the vessel's own environment.
# An empty NETHACKOPTIONS stops NetHack 3.6.7 at an error screen (checked 2026-12-24).
SCRUB = ("NETHACKOPTIONS", "HACKDIR", "NETHACKDIR", "CRAWL_DIR", "DISPLAY")


@dataclass
class Screen:
    lines: List[str]
    cursor: Tuple[int, int]  # (x, y)

    def text(self) -> str:
        return "\n".join(self.lines)


class PtyGame:
    def __init__(self, argv: Sequence[str], *, env: Optional[Dict[str, str]] = None,
                 cwd: Optional[str] = None, cols: int = 80, rows: int = 24):
        self.cols, self.rows = cols, rows
        self._screen = pyte.Screen(cols, rows)
        self._stream = pyte.ByteStream(self._screen)
        base = {k: v for k, v in os.environ.items() if k not in SCRUB}
        base.update({"TERM": "xterm", "COLUMNS": str(cols), "LINES": str(rows)})
        base.update(env or {})
        pid, fd = _pty.fork()
        if pid == 0:  # the child: become the game
            try:
                if cwd:
                    os.chdir(cwd)
                os.execve(argv[0], list(argv), base)
            finally:
                os._exit(127)
        self.pid, self.fd = pid, fd
        self.exit_status: Optional[int] = None

    def pump(self, timeout: float = 0.5, settle: float = 0.15) -> bool:
        """Read output until it has been quiet for `settle` seconds (or `timeout` passes).
        Returns False once the game has gone away."""
        end = time.monotonic() + timeout
        quiet_since = time.monotonic()
        poller = select.poll()  # not select(): it refuses descriptors past 1024
        poller.register(self.fd, select.POLLIN | select.POLLHUP)
        while time.monotonic() < end:
            if poller.poll(50):
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    data = b""
                if not data:
                    self._reap()
                    return False
                self._stream.feed(data)
                quiet_since = time.monotonic()
            elif time.monotonic() - quiet_since >= settle:
                break
        return self.alive

    def send(self, keys: str | bytes, timeout: float = 1.0) -> Screen:
        if self.alive:
            try:
                os.write(self.fd, keys.encode("latin1") if isinstance(keys, str) else keys)
            except OSError:
                self._reap()
        self.pump(timeout)
        return self.screen()

    def screen(self) -> Screen:
        return Screen([line.rstrip() for line in self._screen.display],
                      (self._screen.cursor.x, self._screen.cursor.y))

    @property
    def alive(self) -> bool:
        if self.exit_status is not None:
            return False
        pid, status = os.waitpid(self.pid, os.WNOHANG)
        if pid:
            self.exit_status = status
            return False
        return True

    def _reap(self) -> None:
        if self.exit_status is None:
            try:
                _, self.exit_status = os.waitpid(self.pid, 0)
            except ChildProcessError:
                self.exit_status = -1

    def close(self) -> None:
        if self.alive:
            try:
                os.kill(self.pid, signal.SIGHUP)  # NetHack saves on hangup
                for _ in range(20):
                    if not self.alive:
                        break
                    time.sleep(0.1)
                if self.alive:
                    os.kill(self.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self._reap()
        try:
            os.close(self.fd)
        except OSError:
            pass
