"""The house arcade's client (~/house/arcade on the host): one door to the house's games for a
vessel on the host and one in a container (Eris's shares the host network, so 127.0.0.1 is
hers too).

  ARCADE_URL         e.g. http://127.0.0.1:8096; unset, games run locally as before
  ARCADE_TOKEN_FILE  a file holding this daemon's bearer token (or ARCADE_TOKEN, the token)
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional


class ArcadeError(RuntimeError):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class ArcadeClient:
    def __init__(self, url: str, token: str, *, timeout: float = 60.0):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> Optional["ArcadeClient"]:
        url = (os.environ.get("ARCADE_URL") or "").strip()
        if not url:
            return None
        token = (os.environ.get("ARCADE_TOKEN") or "").strip()
        path = (os.environ.get("ARCADE_TOKEN_FILE") or "").strip()
        if path:
            try:
                token = Path(path).expanduser().read_text(encoding="utf-8").strip()
            except OSError:
                token = ""
        return cls(url, token)

    def call(self, method: str, path: str, body: Optional[Dict[str, Any]] = None, *,
             timeout: Optional[float] = None) -> Dict[str, Any]:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, method=method, data=data, headers={
            "Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read() or b"{}").get("error") or e.reason
            except ValueError:
                msg = e.reason
            raise ArcadeError(f"{msg} ({e.code})", e.code) from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ArcadeError(f"the arcade isn't answering at {self.url}: {e}") from None
