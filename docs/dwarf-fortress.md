# Dwarf Fortress for daemons

A daemon can play Dwarf Fortress adventure mode through DFHack. It sees the screen and its adventurer, acts with keys and clicks the way a player would, and when the run ends, what happened becomes one of its own memories. The code is in [`backend/dwarf_fortress/`](../backend/dwarf_fortress/).

It's **on by default in the `full` profile** (lever `dwarf_fortress`) and off in `fresh`, `quiet` and `test`. When it's on, a Dwarf Fortress session is one more choice on the daemon's day menu: the daemon picks it or doesn't. It's offered only while a game actually answers (below), so there's never a dead menu item. Any daemon can be pinned off with `CASS_FEATURE_DWARF_FORTRESS=0`; Cass is, until she says yes.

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
- the whole run as a receipt: every action with its reason and result, every note, DF's message log in order (each line once; what was already on the log at the first look is kept apart as `df_messages_before`), and any errors, at `DATA_DIR/dwarf_fortress/runs/<run_id>.json`;
- one memory in the daemon's store, type `dwarf_fortress`, recalled like any other memory. It holds who the daemon played, its own end-of-session summary, its notes, and the last 12 of DF's messages, quoted and marked as the game's words.

No model retells the run. The memory holds what the daemon wrote and what DF printed, nothing else. A run that never reached the game isn't kept as an experience.

## How to run it

### Install the free Classic build

Dwarf Fortress Classic is free from [Bay 12 Games](https://www.bay12games.com/dwarves/). The installer downloads it from there onto your machine, plus the matching [DFHack](https://github.com/DFHack/dfhack/releases) release. Nothing of the game is in this repo, and it's never redistributed from here.

```bash
cd backend && source venv/bin/activate
python -m dwarf_fortress install              # into ~/.local/share/daemon-core/dwarf-fortress (DF_HOME overrides)
python -m dwarf_fortress launch --headless    # DF + DFHack on its own Xvfb display (:78; --display to change)
```

The installer ([`install.py`](../backend/dwarf_fortress/install.py)) picks the newest DF Classic version on Bay 12's pages that has a full (not pre-release) DFHack release, and checks the pair for real: DFHack recognizes a DF build by the md5 of its `dwarfort` binary, so the install only counts if that md5 is in one of DFHack's `linux64 CLASSIC` symbol tables. If not, it tries the next older version. It writes `manifest.json` with both versions, both URLs and the sha256 of each archive. Under `DF_HOME`:

- `game/` DF and DFHack unpacked together; `game/dfhack-run` is found automatically (no `DF_DFHACK_RUN` needed)
- `userdata/` the game's prefs and saves (`launch` sets `XDG_DATA_HOME` to it), so they never mix with another DF on the machine
- `downloads/` the two archives

Installed on Kohl's machine on 2026-12-15: **DF Classic 53.17 + DFHack 53.17-r2**. The binary's md5 `b91358a4d6cfe31a0494026bc9efb5fc` is DFHack's `v0.53.17 linux64 CLASSIC` table, and DFHack's release notes say 53.17-r2 supports Steam, Itch and Classic. Archive sha256s: DF `86dbf203…9b69ca3`, DFHack `84694e7f…9501c14` (full values in the manifest).

System dependencies DF Classic doesn't bundle: **SDL2** and **SDL2_image** (Arch: `sdl2 sdl2_image`; Debian/Ubuntu: `libsdl2-2.0-0 libsdl2-image-2.0-0`), and **Xvfb** to run it with no screen.

The install gets its own DFHack port, **5050**, written to `game/dfhack-config/remote-server.json`, which both the game and `dfhack-run` read. DFHack's default is 5000, and on a machine with another DF (a Steam copy, a lab) the connector would otherwise reach that game instead. Set `DFHACK_PORT` at install time for a different port.

When you start a new adventurer, untick **Include tutorial** on the "choose your destiny" screen. The tutorial pages want a right click, and the connector only left-clicks. (DFHack's own `hide-tutorials` clears them too; we used it once while setting up, as builders.)

### Whether the session is offered

`session.available()` needs the lever, the agent loop, and a game that answers: a `dfhack-run` (`DF_DFHACK_RUN`, else the installed one) that returns a screen from a running DF. The answer is cached for two minutes, so the scheduler doesn't start a process on every tick.

### Try it by hand

You need Dwarf Fortress with DFHack loaded and a game in progress: the Classic install above, or any DF build DFHack supports (the df-lab runs below were the Steam build).

Try the connector with no daemon and no model:

```bash
cd backend && source venv/bin/activate
# DF_DFHACK_RUN only if it isn't the installed one
python -m dwarf_fortress look
python -m dwarf_fortress act '{"action": "walk_to", "target": "Pell"}'
python -m dwarf_fortress act '{"action": "keys", "keys": ["A_TALK"]}'
```

Without DF, `--fake` uses [`fake_dfhack.py`](../backend/dwarf_fortress/fake_dfhack.py): one room, an adventurer and a trader who answers three conversation options. That world is invented, and nothing in it comes from a DF save.

```bash
FAKE_DF_STATE=/tmp/df.json python -m dwarf_fortress look --fake
```

For a daemon on the `full` profile there's nothing to set: once a game answers, the session shows up on its day menu under "out in the world". On another profile, set `CASS_FEATURE_DWARF_FORTRESS=1` (the agent loop must be on too); for a DF that isn't the installed one, `DF_DFHACK_RUN`. To run one by hand, go through the action registry: `session.dwarf_fortress`.

To drive it from your own code:

```python
from dwarf_fortress import DFHack, Game, play, remember
game = Game(DFHack(["/path/to/dfhack-run"]), daemon_id="mine")
run = await play(game, decide)   # decide(observation, run) -> {"action": ..., "note": ...}
remember(run, memory)            # memory: anything with .collection.add (a ChromaDB collection)
```

### Through the house arcade

A vessel that can't reach dfhack-run itself (Eris's runs in a container) plays through the
house arcade (`~/house/arcade`, a service on the host at 127.0.0.1:8096). Set `ARCADE_URL`
and `ARCADE_TOKEN_FILE` (or `ARCADE_TOKEN`) and `DFHack.from_env()` returns an
`ArcadeDFHack`: the same six scripts and the same checks, sent to the arcade instead of run
locally, so `Game` and the session don't change. The arcade runs only those six scripts
(nothing from promotion), and holds DF for one daemon at a time: the first call takes a
lease, each call renews it, the session's end gives it back, and it lapses after 10 minutes
without a call. While another daemon holds it, the session isn't on the menu
(`game_reachable` asks the arcade's `/df/status`) and every call is an error.

## Tests

- `backend/tests/test_dwarf_fortress_arcade.py` runs the same fake world through a stand-in arcade: `ARCADE_URL` wins over a local dfhack-run, the trader walk plays the same, bad keys and non-connector scripts are refused before anything is sent, someone else's lease is an error, reachable means up and free, a wrong token or a missing arcade is unreachable, and the session gives DF back at its end.
- `backend/tests/test_dwarf_fortress.py` runs against `fake_dfhack.py` through a real subprocess. It covers: observing; only the bundled scripts can run; keys are checked; clicks are bounded; a game that's down or timing out returns an error instead of crashing; walking stops when stuck; `play()` with a scripted `decide`; the receipt and the memory text; nothing is kept from an empty run; the lever is on in `full` and off elsewhere; the session isn't offered without a game that answers, and that check is cached; the installer's version picking and its md5 check (no network).
- `backend/tests/smoke/test_agent_loop_session.py::test_dwarf_fortress_session_plays_and_remembers` runs one session through the action registry as the smoke suite's synthetic test daemon, with the fake LLM and the fake DFHack. It checks: the session is closed to DM, `say`, find and web tools; only connector scripts reached the game; DF's reply is in the run; and the run landed as a receipt and as a memory in that daemon's store.
- Against the real game, on 2026-12-14, we ran a read-only check: `screen`, `situation` and `path` on the df-lab DF that was already running, with no keys and no clicks. It read the focus `dungeonmode/Default`, the date 250-1-25, the site Mountainraced, the adventurer Cado "Woodenyearlings", a spearman, with 8 units nearby, and it planned a 73-step walk to the baron.

- Against the real game, on 2026-12-15, the free Classic build: one scripted run through `play()` (below).

**Not done yet:** no daemon has played a run with its own model against the real game through this code. The scripted run and the df-lab runs below aren't that.

## Promotion

Promotion gives a voice to one of DF's own people, built only from what DF records about them, and writes one emotion from the conversation back into DF. The code is [`promote.py`](../backend/dwarf_fortress/promote.py). It's a world edit, so it isn't in the connector: it has its own two scripts, which `connector.SCRIPTS` doesn't include, and its own lever, **`df_promotion`, off in every profile** (`CASS_FEATURE_DF_PROMOTION=1` turns it on).

| Step | What it does |
|---|---|
| `Promoter.record(unit)` | [`lua/unit_record.lua`](../backend/dwarf_fortress/lua/unit_record.lua), read-only: name, age, sex, race, position (the title for their sex), facets, values, dreams, gods, every family link DF has (with deaths and who killed them, abductions, prisoner links), each current feeling and who it's about, and how many times they've met the adventurer. A unit id, or part of a name (the nearest match). |
| `persona(record)` | The prompt. It states what's absent ("You have no spouse on record", no children, no parents, no siblings) and says who each feeling is about, the two fixes from the lab's over-reach. |
| `speak(persona, memory, line)` | Their reply, through `llm_caller` on the call site `dwarf_fortress.promote.speak`. |
| `judge(record, turns)` | One emotion from a fixed list (HOPE, GRATITUDE, RELIEF, ANGER, SADNESS, HOPELESSNESS, SUSPICION, NONE) and a strength clamped to 1–100. Anything off the list counts as NONE, and NONE writes nothing. |
| `Promoter.write_back(unit_id, emotion, strength)` | [`lua/add_thought.lua`](../backend/dwarf_fortress/lua/add_thought.lua): DFHack's `add-thought`, thought `Talked`, about the adventurer. Checks the lever again. |
| `unsupported_claims(reply, record)` | Flags first-person kin and role claims the record doesn't have ("my wife" with no spouse on record, "I am the king"). Each turn carries its flags. |
| `visit(promoter, unit, lines)` | All of the above for one conversation: the record read fresh, each line answered, judged, written back, and the person's own one-line memory of it kept in `DATA_DIR/dwarf_fortress/promoted/<unit_id>.json`. That memory is the DF person's, not a daemon's, and it goes into their next visit's prompt. |

All three model calls (`speak`, `judge`, and `memory`, their recollection) are `local_only` call sites: the house's Ollama model (`OLLAMA_MODEL`) when `OLLAMA_ENABLED`, otherwise skipped, with no fallback to a paid model. They send `num_ctx` 8192.

**Tests.** `backend/tests/test_df_promotion.py` (22 tests) and the smoke test `tests/smoke/test_df_promotion.py`, against `fake_dfhack.py` (an invented trader with a record and an add-thought endpoint) and the fake LLM. They pin the lab's over-reach: "My wife left me, and I've not found the strength to chase her." is flagged against the baron's record (no spouse), and five of his on-record lines about his mother, his half-sister Múya and "my kin" are not. Each test was red-checked: 17 deliberate breaks, each failing at least one test.

**On the real game, 2026-12-24.** One scripted take on the free Classic build (53.17 + DFHack 53.17-r2), in the save from 2026-12-15. No daemon took part. A script drove the adventurer Sáthra through the connector, and her four lines to Upnal were written by hand, from DF's quest. The model was `llama3.1:8b-instruct-q8_0`, the vessel's configured `OLLAMA_MODEL`. The steps:

1. Asked through DF's own menu how she was feeling, the lady Upnal said (DF's log): `The lady Upnal Asluespir: I don't mind stirring things up.`
2. Promoted. Her record has five children: one is Nelti, killed in year 25 by the ogre Tacnu Crypturns, the creature DF's quest sends Sáthra after. Asked her eldest daughter's name, she answered "Nelti Uputoquem "Dressedlull". Yes, she died at the hands of Tacnu Crypturns." Asked whether there was anything to say to the ogre: "Say this: "Circlemaze's wrath has not been sated." Bring me proof of his defeat, if you can." `unsupported_claims` flagged nothing.
3. The judge picked `ANGER`, strength 80, and it was written back.
4. The same question again. DF's log: `The lady Upnal Asluespir: I talked to somebody.  I'm very angry.`

One of her lines went beyond the record, and the check missed it. When Sáthra said "You have my word, as your hearthperson", she answered "You are no hearthperson of mine. We met once, that is all." DF says Sáthra is her hearthperson. The record didn't include that tie, only that they'd met once, and the model filled the gap. This was one take, and the runs aren't stable (see the lab's runs below). The video, subtitles, log and scripts are in Kohl's receipts repo (`daemon-core/2026-12-24-df-demo/`). The thought was written into the running game, and the game wasn't saved afterwards.

## Receipts: the free Classic build, 2026-12-15

On Kohl's machine: DF Classic 53.17 + DFHack 53.17-r2, installed by `python -m dwarf_fortress install` and started with `launch --headless` (its own Xvfb display, port 5050, saves under `DF_HOME/userdata`). The df-lab game was running on port 5000 throughout and nothing touched it.

**Setup, by us as builders** (keys and clicks through the bundled scripts, plus one DFHack command): a new world, "Smaller", 50 years of history. DF named it Osmlo Tosnung, "The Dimension of Cyclones": 1,128 historical figures, 6,378 events. Worldgen and the first save took about 15 minutes on the virtual display. Then "Start new game in existing world", and **Adventurer was on the menu**: adventure mode works in Classic. Hero mode, easy, a human from Dur Kem. DF made the adventurer **Sáthra Aradslibtu "Drummedchaoses", a maceman**, a newly-minted hearthperson of the lady Upnal "Circlemaze" in Mossknight, a human hamlet. We cleared the interactive tutorial with DFHack's `hide-tutorials`.

Classic draws the map as text, so `screen.lua` reads the map too (`@` is you, `U` the people around you), not only the menus as with the Steam tileset.

**The run.** A scripted `decide()` played as a synthetic test daemon (`daemon_id` `synthetic-test-daemon`). No model and no real daemon were involved, and the memory went into a fake store. The script: walk up to Upnal, `A_TALK`, click her on the map, then pick from DF's own conversation menu by label. Where DF asked a follow-up, the script took it. The script's last version (run `20261215T091209-b5e690`, 22 actions, no errors, game date 50-1-15) went:

```
keys A_TALK → click_text "Continue conversation with the lady Upnal" → click_text "Ask about the local ruler"
keys A_TALK → ... "Change the subject" → "Inquire about any troubles"
keys A_TALK → ... "Ask about the beasts"
keys A_TALK → ... "Change the subject" → "Ask how listener is feeling"
keys LEAVESCREEN ... wait 3
```

DF's message log from that run, as the receipt kept it (her side-talk with the swordsman Ile is DF's too):

```
You: Tell me about the local ruler.
The lady Upnal Asluespir: We are in the right in all matters.
You: How have things been?
The lady Upnal Asluespir: Well, let's see...  we've got beasts.
The swordsman Ile Pakdirlu (to the lady Upnal Asluespir): The Witch of Chucking is not at war with us, but there is ill-will between our peoples.  The trouble started because of a dispute over torture.
You: Tell me about the beasts.
The lady Upnal Asluespir: A ferocious wild animal has been set on us by nature.  The creature is Brotherdwelling the Stance-Stability of Reputations the alligator.
You: How are you feeling right now?
The lady Upnal Asluespir: Everything's alright.
```

In the run before it, the script asked "Request duty or advice pertaining to service as a hearthperson", and DF gave the adventurer a quest:

```
You: I am your loyal hearthperson.  What do you command?
The lady Upnal Asluespir: You must kill the wicked ogre Tacnu Crypturns the Fated Twilight.  This night creature threatens our people with its very presence.  Seek your foe in the lair of The Dust of Crypts.  This vile fiend has killed three in his lust for murder, among them my eldest daughter!  Our hopes travel with you.
```

DF's journal (the options screen) then listed "An order from Upnal Circlemaze: Not yet completed". The game was saved into `DF_HOME/userdata`, DF was quit, the install was redone with the port file, and the save was loaded again ("Continue active game", "Active save") with no `DF_DFHACK_RUN` and no `DFHACK_PORT` set. With `CASS_PROFILE=full` and the agent loop on, `available()` said yes in 0.1 s, and the second call came from the cache. With `CASS_FEATURE_DWARF_FORTRESS=0` it said no.

**What went wrong on the way, kept honest.** There were four scripted runs. The first wrote a note saying "I talked with Upnal" when it had only opened the talk menu. That was a bug in the script, not the game, and we fixed the script. The second didn't know DF's follow-up menu ("What will you say about the trouble?") and asked only one thing. The third is the quest above. Each of the first three receipts started with lines that were already in DF's log before the run began, from our own exploring and the runs before. The connector kept them as the run's own, and the second run's memory quoted several of them, the game's opening message among them. That was a real connector bug, and it's fixed: what's on DF's log at a run's first look now goes into `df_messages_before` in the receipt and never into the memory. The fourth run, cited above, came after the fix. Its eight earlier lines are in `df_messages_before`.

Two smaller things we saw. `walk_to` reported "Something's in the way" with 0 steps once, while the target was already next to the adventurer. And the first `A_TALK` shows "Continue conversation with…" rather than "Start new conversation" when a conversation is still open.

The receipts and the script are on Kohl's machine under `~/.local/share/daemon-core/dwarf-fortress/proof/`, not in the repo.

## Receipts: what happened in df-lab

Everything below happened on 2026-12-09 in df-lab, a scratch setup on Kohl's machine: Dwarf Fortress 53.17 (Steam) with DFHack 53.17-r1 on Linux, running on its own virtual display, in one freshly generated world, Mon Ustra. The scripts in `lua/` are cleaned-up copies of the lab's. The quotes are copied from the lab's kept files: DF's own message log, the run transcripts, and the history events dumped from the running game. Nothing here is paraphrased into quotation marks. The saves and full game logs stay in the lab.

Two different things happened in the lab, and they're easy to blur:
1. **Promotion** (the baron and Amala): a local model, `qwen3:14b`, gave a voice to two of DF's own people, built only from what DF records about them. An adventurer, Dosla, talked with them. Her lines were written by hand. That isn't the connector above. It's in daemon-core now as [Promotion](#promotion), ported from the lab's script after these runs.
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

- With the graphical (Steam) tileset, the map is drawn as graphics, so `screen.lua` reads only the text UI and the `situation` JSON is how a daemon knows what's around it. Classic draws the map as text, so there it reads both.
- Fast travel, camping and combat had their own lab scripts. Here they're just keys, so the daemon has to work them out itself.
- No daemon has yet played a real run with its own model through this code (see Tests).
- The tutorial needs a right click, which the connector doesn't send; start adventurers without it.
- `walk_to` can report being stuck when the target is already adjacent.
- Promotion is in daemon-core behind `df_promotion` (off everywhere), but nothing calls it on its own: no daemon session offers it, so a script runs it. Its record has no tie between the person and the adventurer beyond meetings: in the 2026-12-24 demo Upnal told her own hearthperson "You are no hearthperson of mine", and `unsupported_claims` didn't catch it (it checks first-person kin and role claims only, not named people, events or claims about the listener).
- Whether a written-back emotion changes what anyone in DF does is still untested; we've only seen DF voice it.

## Waiting out a load (2026-12-24)

Loading a world takes minutes, and each DFHack call briefly pauses DF. df_look and df_act wait
through loading screens themselves. When DF has the house hook installed, the wait calls
nothing in DF: `dwarf_fortress/lua/hooks/house-state.lua` goes in DF's
`dfhack-config/scripts/`, with `house-state map` in `dfhack-config/init/onMapLoad.init` and
`house-state none` in `onMapUnload.init`. The hook writes `house-state.txt` beside
`dfhack-run`; the connector reads it (`map_state`), and the arcade serves it as `GET /df/map`.
Without the hook, the tools fall back to a look every 5 seconds. The installer doesn't place
the hook yet.
