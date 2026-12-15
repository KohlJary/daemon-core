"""
A stand-in for `dfhack-run`, for tests and for trying the connector without Dwarf
Fortress. It answers the connector's six scripts from a tiny invented world kept in
a JSON file (FAKE_DF_STATE), and logs every call there too.

    python fake_dfhack.py lua -f /path/to/screen.lua            (what the connector runs)
    FAKE_DF_STATE=/tmp/df.json python -m dwarf_fortress look --fake

The world: one room, an adventurer (@) and a trader (t) who answers one greeting.
It is made up here; nothing in it comes from a DF world or save.
"""
from __future__ import annotations

import json
import os
import sys
from collections import deque
from pathlib import Path

W, H = 12, 8
WALLS = {(x, 0) for x in range(W)} | {(x, H - 1) for x in range(W)} | \
        {(0, y) for y in range(H)} | {(W - 1, y) for y in range(H)} | {(5, 3), (5, 4)}
MOVES = {"A_MOVE_N": (0, -1), "A_MOVE_S": (0, 1), "A_MOVE_E": (1, 0), "A_MOVE_W": (-1, 0),
         "A_MOVE_NE": (1, -1), "A_MOVE_NW": (-1, -1), "A_MOVE_SE": (1, 1), "A_MOVE_SW": (-1, 1)}
KNOWN_KEYS = set(MOVES) | {"A_TALK", "A_SHORT_WAIT", "LEAVESCREEN", "SELECT"}
TALK_OPTIONS = ["Greet", "Ask about the road", "Say goodbye"]
REPLIES = {"Greet": "The trader Pell Ashcombe: Well met. The road east is quiet today.",
           "Ask about the road": "The trader Pell Ashcombe: Nobody has come from the east in a week.",
           "Say goodbye": "The trader Pell Ashcombe: Safe travels."}


def fresh() -> dict:
    return {"me": [2, 2], "trader": [8, 5], "focus": "dungeonmode/Default", "tick": 0,
            "reports": ["You have arrived at the waystation."], "calls": []}


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else fresh()


def near(s) -> bool:
    (x, y), (tx, ty) = s["me"], s["trader"]
    return max(abs(x - tx), abs(y - ty)) == 1


def screen(s) -> str:
    rows = []
    for y in range(H):
        row = []
        for x in range(W):
            row.append("@" if [x, y] == s["me"] else "t" if [x, y] == s["trader"]
                       else "#" if (x, y) in WALLS else ".")
        rows.append("".join(row))
    if s["focus"] == "dungeonmode/Conversation":
        rows += ["", "Talking with Pell Ashcombe"] + [f"  {o}" for o in TALK_OPTIONS]
    rows += [""] + s["reports"][-3:]
    out = ["FOCUS " + s["focus"]]
    out += [f"{y:2d} {line}" for y, line in enumerate(rows) if line.strip()]
    return "\n".join(out)


def situation(s) -> str:
    x, y = s["me"]
    tx, ty = s["trader"]
    return json.dumps({
        "date": f"250-3-{1 + s['tick'] // 1200}", "focus": s["focus"], "site": "the waystation",
        "me": {"name": "Ruth Tallowmere", "pos": [x, y, 0], "profession": "Peddler",
               "prone": False, "blood": 4000, "blood_max": 4000},
        "inventory": ["a walking stick", "a waterskin"],
        "nearby": [{"name": "Pell Ashcombe", "race": "human", "prof": "Trader", "dx": tx - x, "dy": ty - y,
                    "hostile": False, "sentient": True}],
        "recent": s["reports"][-8:]})


def path(s, name: str) -> str:
    if name not in "Pell Ashcombe":
        return "NOTARGET"
    start = tuple(s["me"])
    prev: dict = {start: None}
    q = deque([start])
    while q:
        c = q.popleft()
        if max(abs(c[0] - s["trader"][0]), abs(c[1] - s["trader"][1])) == 1:
            keys = []
            while prev[c] is not None:
                c, k = prev[c]
                keys.append(k)
            return "\n".join(reversed(keys))
        for k, (dx, dy) in MOVES.items():
            n = (c[0] + dx, c[1] + dy)
            if n not in prev and n not in WALLS and list(n) != s["trader"]:
                prev[n] = (c, k)
                q.append(n)
    return "NOPATH"


def key(s, keys) -> str:
    for k in keys:
        if k not in KNOWN_KEYS:
            return f"UNKNOWN KEY {k}"
    for k in keys:
        s["tick"] += 10
        if k in MOVES and s["focus"] == "dungeonmode/Default":
            n = [s["me"][0] + MOVES[k][0], s["me"][1] + MOVES[k][1]]
            if tuple(n) not in WALLS and n != s["trader"]:
                s["me"] = n
        elif k == "A_TALK" and near(s):
            s["focus"] = "dungeonmode/Conversation"
            s["reports"].append("You: Greetings. My name is Ruth Tallowmere.")
        elif k == "LEAVESCREEN":
            s["focus"] = "dungeonmode/Default"
    return "OK"


def click_text(s, label: str) -> str:
    if s["focus"] == "dungeonmode/Conversation":
        for o in TALK_OPTIONS:
            if label in o:
                s["reports"].append(REPLIES[o])
                if o == "Say goodbye":
                    s["focus"] = "dungeonmode/Default"
                return f"clicked '{label}' at 4,{9 + TALK_OPTIONS.index(o)}"
    return f"NOT FOUND: {label}"


def main(argv) -> int:
    state_path = Path(os.environ.get("FAKE_DF_STATE", "/tmp/fake_df_state.json"))
    if os.environ.get("FAKE_DF_DOWN"):
        print("Could not connect to localhost:5000", file=sys.stderr)
        return 1
    if len(argv) < 3 or argv[0] != "lua" or argv[1] != "-f":
        print("fake dfhack-run: only `lua -f SCRIPT ARGS` is supported", file=sys.stderr)
        return 2
    script, args = Path(argv[2]).stem, argv[3:]
    s = load(state_path)
    s["calls"].append([script] + args)
    out = {"screen": lambda: screen(s), "situation": lambda: situation(s),
           "path": lambda: path(s, " ".join(args)), "key": lambda: key(s, args),
           "click": lambda: f"clicked {args[0]},{args[1]}",
           "click_text": lambda: click_text(s, " ".join(args))}.get(script)
    if out is None:
        print(f"fake dfhack-run: no script {script}", file=sys.stderr)
        return 3
    text = out()
    state_path.write_text(json.dumps(s))
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
