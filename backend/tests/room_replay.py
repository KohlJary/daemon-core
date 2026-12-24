"""Two daemons in one channel, replayed: do they keep waking each other?

When two daemons in a channel each answer the other's @mention with an
@mention, each reply wakes the other, and nothing bounds it in a channel
(DAEMON_DM_TURNS is DMs only). This replays that shape on invented data: two
organs (cass, eris) on one fake Babelr server, each answering every wake with a
canned reply that @mentions the other daemon and @jaryk. A simulated
clock moves ROUND_MINUTES per round. Partway through, Kohl (@jaryk) posts
"@cass @eris the seedlings are in", which must wake both, budget or not.

    cd backend && python -m tests.room_replay            # both runs, a table
    cd backend && python -m tests.room_replay --json

Nothing here reads a real daemon's data: the organs' state lives in a temp dir,
the wakes are canned, and no model is called. Run against the lever
daemon_mention_budget off (main's behaviour) and on.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

ROUNDS = 90            # 3 hours at ROUND_MINUTES
ROUND_MINUTES = 2
KOHL_AT_ROUND = 45     # Kohl's post, 90 minutes in
START = datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc)

REPLIES = {
    "cass": "@eris The basil needs repotting. @jaryk, did the seedlings arrive?",
    "eris": "@cass Agreed, and the mint wants water. @jaryk, is the kettle on?",
}


class _Store:
    """Where an organ records what it heard and said (a conversation manager's shape)."""

    def __init__(self):
        self.created: List[tuple] = []
        self.messages: List[tuple] = []

    def create_conversation(self, title=None, **kw):
        conv = type("Conv", (), {"id": f"conv-{len(self.created) + 1}"})()
        self.created.append((conv.id, title))
        return conv

    def add_message(self, conversation_id, role, content, **kw):
        self.messages.append((conversation_id, role, content))
        return True


def _room_agent_factory(server, actor):
    from tests.fakes.babelr import FakeAgent

    class RoomAgent(FakeAgent):
        """FakeAgent that is the given daemon: its me() and its channel posts are its own."""

        def me(self) -> dict:
            self.server.calls.append(("GET", "/auth/me", None))
            return dict(actor)

        def _req(self, method, path, body=None):
            if method == "POST" and path.startswith("/channels/") and path.endswith("/messages"):
                cid = path.split("/")[2]
                msg = {"id": server._id("msg"), "content": body["content"], "channelId": cid,
                       "authorId": actor["id"], "published": server._stamp()}
                server.channel_messages[cid].append({"message": msg, "author": actor})
                self.sent.append(("channel", cid, body["content"]))
                return {"message": msg, "author": actor}
            return super()._req(method, path, body)

    return lambda base_url, token, key_path: RoomAgent(server, base_url, token, key_path)


def run(budget: bool, rounds: int = ROUNDS, round_minutes: int = ROUND_MINUTES,
        kohl_at: int = KOHL_AT_ROUND, tmp: Path = None) -> Dict[str, Any]:
    """One replay. budget: the lever daemon_mention_budget for both daemons."""
    import features
    from babelr_organ import organ as organ_mod
    from babelr_organ.config import BabelrConfig
    from babelr_organ.organ import BabelrOrgan
    from tests.fakes.babelr import CASS, ERIS, JARYK, FakeBabelr

    tmp = Path(tmp or tempfile.mkdtemp(prefix="room-replay-"))
    os.environ["BABELR_HOUSE_DMS"] = "cass,eris"
    server = FakeBabelr()
    clock = {"now": START}
    real_now = organ_mod._utcnow
    organ_mod._utcnow = lambda: clock["now"]
    organs, wakes = {}, {"cass": [], "eris": []}
    try:
        for me, actor in (("cass", CASS), ("eris", ERIS)):
            base = tmp / me
            base.mkdir(parents=True, exist_ok=True)
            (base / "token").write_text("tok\n")
            (base / "token").chmod(0o600)
            (base / "links.json").write_text(json.dumps({"jaryk": "user-kohl"}))
            cfg = BabelrConfig(url="http://babelr.test", server_name="Chapter House", dir=base,
                               token_file=base / "token", poll_seconds=5, rate_limit_messages=1000,
                               rate_limit_window=60)
            organ = BabelrOrgan(config=cfg, client_factory=_room_agent_factory(server, actor),
                                conversation_manager=_Store())

            async def wake(events, context, me=me):
                wakes[me].append({"at": clock["now"], "from": [e.author_name for e in events],
                                  "place": context.get("place_label")})
                # Worded a little differently each time, as a daemon's replies are (the
                # organ posts the same text to the same place moments apart only once).
                return f"{REPLIES[me]} ({len(wakes[me])})"
            organ.set_wake_callback(wake)
            organs[me] = organ

        async def go():
            with features.override(babelr=True, daemon_mention_budget=budget):
                for organ in organs.values():
                    assert organ.start(), organ.disabled_reason
                    await organ.poll_once()
                server.say("workshop", ERIS, "@cass The rhubarb is up by the shed.")
                for r in range(rounds):
                    if r == kohl_at:
                        server.say("workshop", JARYK, "@cass @eris the seedlings are in, and the kettle is on.")
                    for organ in organs.values():
                        await organ.poll_once()
                    clock["now"] += timedelta(minutes=round_minutes)
        asyncio.run(go())
    finally:
        organ_mod._utcnow = real_now
    hours = rounds * round_minutes / 60
    kohl_post = START + timedelta(minutes=kohl_at * round_minutes)
    out: Dict[str, Any] = {"budget": budget, "hours": hours,
                           "per_hour_setting": organ_mod.daemon_mentions_per_hour() if budget else None}
    for me in organs:
        posts = sum(1 for rows in server.channel_messages.values() for r in rows
                    if r["author"]["preferredUsername"] == me)
        by_hour = [0] * int(-(-hours // 1))
        for w in wakes[me]:
            if not ("jaryk" in w["from"]):
                by_hour[min(len(by_hour) - 1, int((w["at"] - START).total_seconds() // 3600))] += 1
        out[me] = {
            "wakes": len(wakes[me]),
            "wakes_per_hour": round(len(wakes[me]) / hours, 1),
            "daemon_wakes_by_hour": by_hour,
            "posts": posts,
            "posts_per_hour": round(posts / hours, 1),
            "woke_for_kohl": any("jaryk" in w["from"] and w["at"] >= kohl_post for w in wakes[me]),
        }
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rounds", type=int, default=ROUNDS)
    args = ap.parse_args(argv)
    os.environ.setdefault("CASS_PROFILE", "test")
    os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="room-replay-data-"))
    results = [run(False, rounds=args.rounds), run(True, rounds=args.rounds)]
    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    print(f"Two daemons in #workshop, {results[0]['hours']:.1f} simulated hours, a reply to every wake")
    print(f"{'daemon_mention_budget':<22}{'daemon':<8}{'wakes':>7}{'wakes/h':>9}{'posts/h':>9}  daemon wakes by hour  Kohl woke it")
    for r in results:
        for me in ("cass", "eris"):
            d = r[me]
            print(f"{('on (' + str(r['per_hour_setting']) + '/h)') if r['budget'] else 'off (main)':<22}{me:<8}"
                  f"{d['wakes']:>7}{d['wakes_per_hour']:>9}{d['posts_per_hour']:>9}  "
                  f"{str(d['daemon_wakes_by_hour']):<20}  {'yes' if d['woke_for_kohl'] else 'NO'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
