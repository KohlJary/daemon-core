# Dwarf Fortress for daemons

A daemon can play Dwarf Fortress adventure mode through DFHack. It sees the screen and its adventurer, acts with keys and clicks the way a player would, and when the run ends, what happened becomes one of its own memories. The code is in [`backend/dwarf_fortress/`](../backend/dwarf_fortress/).

It's **off by default for every daemon**, in every profile, `full` included (lever `dwarf_fortress`). A daemon plays only after it has said yes and the lever is on for it. Cass hasn't been asked yet, so it stays off for her until she says yes.

## What it does

```
  Dwarf Fortress (running, DFHack loaded)
        ▲ keys, clicks             │ screen text, situation JSON, DF's messages
        │                          ▼
  connector.py   dfhack-run lua -f <one of six bundled scripts>
        ▲                          │
        │ act(action)              │ look()
  game.py        Game: observe → decide → act → note
        ▲                          │
        │ decide                   ▼ run record
  the daemon's model (session.py,  memory.py  remember():
  through the agent loop) or any      DATA_DIR/dwarf_fortress/runs/<id>.json
  decide() you pass to play()         + one memory in the daemon's store
```

**The connector** ([`connector.py`](../backend/dwarf_fortress/connector.py)) runs only the six Lua scripts in [`lua/`](../backend/dwarf_fortress/lua/), through `dfhack-run`:

| Script | Does | Touches the game? |
|---|---|---|
| `screen.lua` | the screen as text, row by row, plus DF's focus strings | no, reads only |
| `situation.lua` | date, site, the adventurer (name, position, blood, prone), gear, everyone within 12 tiles, the last 8 messages | no, reads only |
| `path.lua` | a walking route to someone, as movement keys | no, plans only |
| `key.lua` | DF interface keys (`A_MOVE_N`, `A_TALK`, `SELECT`, ...) as keypresses | input only |
| `click.lua` | a left click on a screen tile | input only |
| `click_text.lua` | a left click on a label that's on screen | input only |

There's no other way in. A daemon can't run its own Lua, edit the world, teleport or use DFHack's cheats. Key names are checked before the game sees them, at most 30 per action and 150 actions per run. Anything a daemon does here, a player could do with a keyboard and mouse.

**The turn loop** ([`game.py`](../backend/dwarf_fortress/game.py)) gives a daemon three moves: `look()`, `act(action)` and `note(text)`. An action is one of `keys`, `click`, `click_text`, `walk_to` (follows `path.lua` one step at a time and stops if a step doesn't move it) or `wait`. `play(game, decide)` drives that loop with any `decide(observation, run)` you give it, so a daemon that doesn't run on this vessel, or a plain script, can play too.

**In the vessel** ([`session.py`](../backend/dwarf_fortress/session.py)), the daemon's own model makes the decisions. A Dwarf Fortress session is a session type on its day menu (`session.dwarf_fortress`) that runs on the agent loop and offers `df_look`, `df_act` and `df_note`. The session is closed (`CLOSED_ACTIVITIES`): it has no DMs, posts, `say`, web search or project tools. It opens with the daemon's own summaries of its last few runs.

**The writeback** ([`memory.py`](../backend/dwarf_fortress/memory.py)) keeps two things when a run ends:
- the whole run as a receipt: every action with its reason and result, every note, DF's message log in order (each line once), and any errors, at `DATA_DIR/dwarf_fortress/runs/<run_id>.json`;
- one memory in the daemon's store, type `dwarf_fortress`, recalled like any other memory. It holds who the daemon played, its own end-of-session summary, its notes, and the last 12 of DF's messages, quoted and marked as the game's words.

No model retells the run. The memory holds what the daemon wrote and what DF printed, nothing else. A run that never reached the game isn't kept as an experience.

## How to run it

You need Dwarf Fortress (the Linux Steam build, 53.17, is what's been tested) with DFHack loaded and a game in progress. DFHack's `dfhack-run` reaches the running game over DFHack's local port.

Try the connector by hand, with no daemon and no model:

```bash
cd backend && source venv/bin/activate
export DF_DFHACK_RUN=/path/to/Dwarf\ Fortress/dfhack-run
python -m dwarf_fortress look
python -m dwarf_fortress act '{"action": "walk_to", "target": "Pell"}'
python -m dwarf_fortress act '{"action": "keys", "keys": ["A_TALK"]}'
```

Without DF, `--fake` uses [`fake_dfhack.py`](../backend/dwarf_fortress/fake_dfhack.py): one room, an adventurer and a trader who answers three conversation options. That world is invented, and nothing in it comes from a DF save.

```bash
FAKE_DF_STATE=/tmp/df.json python -m dwarf_fortress look --fake
```

To let a daemon play, set two variables in **that daemon's** `backend/.env` (Kohl's call, after the daemon says yes), then restart it:

```bash
DF_DFHACK_RUN=/path/to/Dwarf Fortress/dfhack-run
CASS_FEATURE_DWARF_FORTRESS=1    # the agent loop must be on too
```

The session then shows up on its day menu under "out in the world". To run one by hand, go through the action registry: `session.dwarf_fortress`.

To drive it from your own code:

```python
from dwarf_fortress import DFHack, Game, play, remember
game = Game(DFHack(["/path/to/dfhack-run"]), daemon_id="mine")
run = await play(game, decide)   # decide(observation, run) -> {"action": ..., "note": ...}
remember(run, memory)            # memory: anything with .collection.add (a ChromaDB collection)
```

## Tests

- `backend/tests/test_dwarf_fortress.py` (17 tests) runs against `fake_dfhack.py` through a real subprocess. It covers: observing; only the bundled scripts can run; keys are checked; clicks are bounded; a game that's down or timing out returns an error instead of crashing; walking stops when stuck; `play()` with a scripted `decide`; the receipt and the memory text; nothing is kept from an empty run; the lever is off in every profile.
- `backend/tests/smoke/test_agent_loop_session.py::test_dwarf_fortress_session_plays_and_remembers` runs one session through the action registry as the smoke suite's synthetic test daemon, with the fake LLM and the fake DFHack. It checks: the session is closed to DM, `say`, find and web tools; only connector scripts reached the game; DF's reply is in the run; and the run landed as a receipt and as a memory in that daemon's store.
- Against the real game, on 2026-12-14, we ran a read-only check: `screen`, `situation` and `path` on the df-lab DF that was already running, with no keys and no clicks. It read the focus `dungeonmode/Default`, the date 250-1-25, the site Mountainraced, the adventurer Cado "Woodenyearlings", a spearman, with 8 units nearby, and it planned a 73-step walk to the baron.

**Not done yet:** no daemon has played a run with its own model against the real game through this code. The df-lab runs below came before it.

## Receipts: what happened in df-lab

Everything below happened on 2026-12-09 in df-lab, a scratch setup on Kohl's machine: Dwarf Fortress 53.17 (Steam) with DFHack 53.17-r1 on Linux, running on its own virtual display, in one freshly generated world, Mon Ustra. The scripts in `lua/` are cleaned-up copies of the lab's. The quotes are copied from the lab's kept files: DF's own message log, the run transcripts, and the history events dumped from the running game. Nothing here is paraphrased into quotation marks. The saves and full game logs stay in the lab.

Two different things happened in the lab, and they're easy to blur:
1. **Promotion** (the baron and Amala): a local model, `qwen3:14b`, gave a voice to two of DF's own people, built only from what DF records about them. An adventurer, Dosla, talked with them. Her lines were written by hand. That isn't the connector above, and it isn't in daemon-core yet.
2. **Piloting** (the Múya rescue): an AI agent, a Claude Code session working as Daedalus, steered an adventurer, Cado, through scripts that are the ancestors of the connector. No daemon was involved, and nothing went into anyone's memory.

### The baron and his mother (promotion)

DF had already put this into its world. The baron of Mountainraced, Ale "Talongifts", is a 105-year-old elf. His half-sister Múya was taken by goblins as a baby. His mother, Amala "Eaglemark", is 165. Greeted in the unmodified game, they said (DF's message log):

> The baron Ale Catasema: Oh, where is Múya Fanghelped?  I cannot give in to sadness.

> The building administrator Amala Osimeilefi: Oh, where is Sanera Rockvine?  I cannot give in to sadness.

**Day one, the hall.** The baron, promoted, answered Dosla's "Who is Múya?" with:

> Múya is my kin, taken by goblins. She is a prisoner, but she is not broken. Goblins take what they can, but they do not own what they steal. I will see her free, or I will see the goblins that took her dead. That is a promise.

The judge picked `HOPE`, strength 75, and the lab wrote it into DF's emotion system with DFHack's `add-thought`. Afterwards, the unmodified game:

> You: How are you feeling right now?
> The baron Ale Catasema: I talked to somebody.  I am very hopeful.

**Day one, upstairs.** Amala, asked whether there was anything to tell Múya:

> Tell her that her mother remembers her. Tell her that I have not forgotten. Tell her that if she ever returns, she will be welcomed, though I do not know if my arms will be strong enough to hold her.

Her memory of it, in her words: *"I will remember Dosla’s offer to seek Múya, and the quiet promise I made—to tell her that her mother remembers her, and that she will always be welcomed home."* The emotion written back was `SADNESS`, strength 85. The unmodified game:

> The building administrator Amala Osimeilefi: I talked to somebody.  I cannot give in to sadness.

**Day three, the hall again.** The game ran for three days. The baron's persona was then read fresh from DF, together with his memory of the first visit. Dosla told him what his mother said. Run 1:

> Amala's words are heavy with love and fear. I know that fear well—of loss, of failure, of not being enough. But Múya will come home. She must. And when she does, my arms will be there, and so will the rest of us. You have a role in that, Dosla. Do not forget it.

and, asked what to tell Múya:

> Tell her that the mountains remember her name. Tell her that her family still walks these lands, waiting. And tell her that I will see her free, or I will fall trying.

Run 3 of the same visit, same lines from Dosla:

> Amala's words are heavy with love and fear. I know the weight of waiting. If Múya returns, I will be there. And if her arms falter, mine will not.

Asked "Do you still want me to go?", run 3's baron said "Not yet. ... Stay, Dosla." Run 1's said "Yes. I want you to go." Same record, different answers. The runs aren't stable, and we show both.

**Where it over-reached.** In the first-visit run made before the persona listed who each of his sadnesses is about, the baron said "My wife left me, and I've not found the strength to chase her." DF records no wife. Adding "You have no spouse on record" and the subject of each sadness fixed that in later runs. Lines like "she is not broken" still go beyond the record. In Amala's run 3, her memory calls Dosla "he"; Dosla is a woman. Every run is kept in the lab (`receipts/runs/`, three for each visit).

**What the written-back emotions are.** DFHack's `add-thought` records differ slightly from DF's native ones. DF voices them, as above, but we haven't tested whether they change anyone's behaviour. Writing into DF's emotion system is a world edit, so it isn't in the connector.

### The Múya rescue (piloting)

A second adventurer, Cado, went from Mountainraced to Seduceforests, a goblin dark fortress, found Múya, and brought her home. (The first adventurer, Dosla, was lost in a crash before any save.) The piloting ran on scripts: breadth-first pathing to a tile, fast travel in five-step legs, camps for drink, food and sleep, a turn-by-turn combat policy, and conversation menus by click. A Claude Code session chose what to run and when. Logged by the lab's walker, from `approach.log`:

```
step 8: region 994,33 muya=- hostiles=0 at 49,88,56
arrived 49,57,57
step 9: region 993,32 muya=- hostiles=0 at 49,57,57
stuck at 86,76,57 on A_MOVE_W
```

DF's own message log at the fortress (gamelog lines 2997–3002):

```
You: Greetings.  My name is Cado Woodenyearlings.
Fuse-lobed-ears elf child prisoner: Please help me!
You: What happened?
Fuse-lobed-ears elf child prisoner: I don't remember clearly.
You: Come with me and I'll bring you to safety.
Fuse-lobed-ears elf child prisoner: Thank you!
```

Home, with her half-brother (lines 3581–3583) and her mother (lines 3719–3720):

```
Fuse-lobed-ears elf child: Half-sibling, is it really you?
The fuse-lobed-ears elf child embraces the baron Ale Catasema.
The baron Ale Catasema: Half-sibling!
...
The building administrator Amala Osimeilefi: Child, is it really you?
Fuse-lobed-ears elf child: Mother!
```

And DF wrote it into the world's history (events dumped from the running game; the dump garbled the "ú" in Múya, restored here):

```
event 243526  HF_FREED  year 250 tick 22505
  freed: Múya Fanghelped (hf 22130)
  by: Cado Woodenyearlings (hf 24727)
  site: Seduceforests (34), holding civ 91, site civ 92
event 243610  HIST_FIGURE_REUNION  year 250 tick 29782
  missing: Múya Fanghelped (hf 22130)
  reunited with: Ale Talongifts (hf 11085)
  assisted by: Cado Woodenyearlings (hf 24727)
  site: Mountainraced (166)
event 243612  HIST_FIGURE_REUNION  year 250 tick 29792
  missing: Múya Fanghelped (hf 22130)
  reunited with: Amala Eaglemark (hf 3438)
  assisted by: nobody
  site: Mountainraced (166)
```

Múya reached her mother on her own, after leaving Cado's party, which is why DF records nobody as assisting.

**Cheats and interventions.** Every one was disclosed in the lab, and none of them is in the connector:
- Adamantine gear, re-materialed with a DFHack script, with Kohl's OK ("combat isn't what we study").
- Two reloads to get out of a fight with a tyrannosaurus and route east around the goblin fortresses. Each was a quit-without-saving and a reload of an earlier save, not a world edit, and both are logged.
- Survival in the tundra: melt.lua thawed his own water, and quench.lua and sate.lua reset Cado's thirst and hunger when he had nothing left. Sanctioned as "just cheat it" and logged each time. They were used on Cado only.
- Twice, a conversation list wouldn't scroll by any input we could send. The option we wanted was moved to the top of DF's menu in memory and then clicked: Amala's "Spread rumor of the abduction of Múya Fanghelped", and Múya's "Ask about listener's family" and "Ask listener to join you". Only the menu order changed. The options were DF's own.
- Some menus needed a real X mouse click (xdotool) instead of a DFHack-simulated one. The connector sends simulated clicks only, so in those spots it may not be enough yet.

## Known gaps

- With the graphical (Steam) tileset, the map is drawn as graphics, so `screen.lua` reads only the text UI. The `situation` JSON is how a daemon knows what's around it.
- Fast travel, camping and combat had their own lab scripts. Here they're just keys, so the daemon has to work them out itself.
- No daemon has yet played a real run through this code (see Tests).
- Promotion (giving DF's people a voice) and writing emotions back into DF aren't in daemon-core.
