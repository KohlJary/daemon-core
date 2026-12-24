# Game senses: one door for terminal games

Status (2026-12-24): built in part; see "What's built" below. The rest of this page is the design. It extends the Dwarf Fortress door
([dwarf-fortress.md](dwarf-fortress.md)) to roguelikes. DCSS comes first and NetHack
second (Kohl's order, 2026-12-24); Angband and DRL follow later.

The aim is for a daemon to play the way a person plays, and to feel it: the "oh no, I
hope that isn't a troll" moment. It doesn't press one key at a
time. It reads a summary of what's going on at the moments that matter, drills down
when it wants to know more, and answers with exact keys or with an intent that a
pair of hands carries out.

```
  game (pty, or a structured backend: NLE, DCSS webtiles, DFHack)
      │ screen / state                         ▲ keys
      ▼                                        │
  ┌─ 1. SENSES (deterministic, no model) ─┐  ┌─ 3. HANDS ("golem") ───────────────┐
  │ parser per game → Situation           │  │ exact keys, or an intent:          │
  │ where, HP, status, adjacent, visible, │  │  a) the game's own macros          │
  │ what changed, prompt/menu             │  │     (DCSS o / Tab / G, NetHack _)  │
  └──────────────┬────────────────────────┘  │  b) a local model, step by step,   │
                 ▼                           │     senses checked after each step │
  ┌─ 2. DECISION POINTS ──────────────────┐  │ any trigger → stop, hand back      │
  │ triggers wake the daemon:             │  └──────────────▲─────────────────────┘
  │ new monster, HP past a line, status,  │                 │ keys | intent
  │ level change, item underfoot, prompt, │                 │
  │ the hands done or stuck               │──▶ the daemon (its own model, closed
  └───────────────────────────────────────┘    session): summary + drill-down tools
```

## 1. Senses

The senses follow the acousmatic rule: deterministic code with no model in it. The
same input always gives the same output, and the tests run against recorded screens.

Each game gets one parser, which turns what the backend gives it into a `Situation`:

| Field | Meaning |
|---|---|
| `where` | branch or dungeon, level, and a place name if the game gives one |
| `vitals` | HP and max, MP or power, any other game-specific numbers |
| `status` | the game's own words: Hungry, Burdened, Poisoned, ... |
| `adjacent` | what's in the 8 squares around, by direction |
| `visible` | monsters and items in view, with their distance and direction |
| `underfoot` | what's here |
| `changed` | the difference from the last situation: new messages, HP delta, status gained or lost, level change |
| `prompt` | a question, menu or `--more--` the game is waiting on, with its options |
| `messages` | the game's message lines since the last situation, quoted as they were |

Backends, best first:
- **DCSS:** pyte over `crawl-ncurses`, whose HUD sits at fixed places on the screen.
  Arch's `crawl-tiles` has no webtiles server files (checked 2026-12-24). A `WEBTILES=y`
  build, which sends player state, map cells and messages as JSON, is a later option.
- **NetHack:** NLE (`nle` 1.3.0). It gives structured observations: glyphs, bottom-line
  stats, inventory and the message. Fall back to pyte over the installed 3.6.7.
  NetHack already has most of a senses layer at the player's resolution, so the door
  wraps its native commands rather than re-deriving them:
  - the map is already memory (remembered glyphs against what's in view);
  - `;` (farlook) and `:` (look here) are the drill-down;
  - `^P` is the message history;
  - `^O` / `#overview` is a per-level summary;
  - the "You hear..." messages (bubbling water, a guard's footsteps, a cash register)
    are narrative senses.

  The templates only add the delta and the salience order.
- **DF:** the existing `situation.lua` already is the senses layer.
- **Others (Angband, DRL):** pyte screen text and a per-game parser.

### What she perceives, not what the game knows

The senses report at a player's resolution (Kohl, 2026-12-24). That means the glyph and
what's visible, with ambiguity left in: "a T" until she examines it. Unidentified items
stay unidentified, and nothing off-screen is reported. DFHack and NLE can read more than
the screen shows, so every backend's output is filtered to the adventurer's perception.
A test pins this: a monster placed out of view never appears in a situation, a summary
or a drill-down.

### The map is a memory

The senses keep an explored map that persists between decision points: fog where she
hasn't looked, last-seen for what she remembers but can't see now, live for what's in
view. Each decision point sends only what changed since the last one. The whole map goes
out only when she asks for `map()`.

### Narration

What changed goes out as a short narrative in the second person, present tense, most
salient first. For example: "A T steps into the edge of your light, east, three squares.
Your HP is 31 of 40. The corridor behind you is clear."

- **Salience order:** new threats, then HP changes, then status changes, then what's
  changed underfoot. Everything else is rolled up ("three more rooms, nothing moving").
- **Deterministic by default:** templates over the deltas, so the acousmatic rule holds,
  and the narration is tested like the parsers.
- **An optional prose pass** by a local model, behind its own lever (off). It rewords;
  the facts always come from the templates, and a test checks the prose for facts the
  templates didn't give it.
- **Her own past deaths tint salience** ("you've died to a T before"), from `past_runs()`.
  That's memory, not omniscience: it only names what she has met and written about.

## 2. Decision points

The daemon is woken only at a decision point. Triggers come from the difference
between two situations, and they're the same code for every game:

- a monster comes into view, or one that wasn't hostile turns hostile;
- HP drops past a threshold, which the daemon can set (default 50%, then 25%);
- a status is gained or lost;
- the level or branch changes;
- an item is underfoot;
- the game asks something (a prompt, a menu, or `--more--` with something new in it);
- the hands report done, stuck, or out of their step budget.

At a decision point the daemon gets the situation summary plus the tools any player
has: `look(x, y)`, `inspect(thing)`, `map()`, `inventory()` and `messages(n)`. All of
them are read-only, cost no game turns, and are served by the senses.

## 3. Hands

A golem does exactly what it's told and stops on surprise. The daemon answers with
one of two things:
- **keys:** pressed as given, within the same caps as DF (at most 30 per action);
- **an intent**, such as "explore this level carefully, go back upstairs if HP is
  under 40%". The hands carry it out in this order:
  1. **The game's own macros.** In DCSS, `o` autoexplores and stops on its own when a
     monster comes into view or something interesting turns up, `Tab` autofights, and
     `G` and `_` travel between levels. In NetHack, `_` travels and `>`/`<` take stairs.
     The game's own interruptions are most of the decision points for free.
  2. **A local model** (qwen behind the gpu-broker, never a paid model) turns the intent
     into one key at a time, with the senses checked after every step.

  Any trigger stops the hands and gives control back to the daemon. Each run has a step
  budget.

Every intent is logged with its keys and its outcome. Intents that keep working can
later be compiled into routines (Legs). That's a later piece and is not built here.

## The session and memory

The session keeps the same shape as Dwarf Fortress:
- A closed session type on the day menu (no DMs, posts or web), with one lever,
  `games`, as plumbing.
- `remember()` writes a run receipt plus one memory in the daemon's own store: its own
  notes and summary, with the game's messages quoted and marked as the game's.
- `past_runs()` opens the next session with what the daemon wrote about its last runs,
  including what killed it.

Each game has a manifest: the command, its backend, key hints for the session text, an
end/death detector, a save directory, and its macros.

**Shared worlds:**
- **NetHack bones.** Bones go in the playground, and no BONESDIR is set. The system
  playground `/var/games/nethack` is root:games and not writable here, so the door keeps
  one private playground copy for the house (for example `~/house/games/nethack`: nhdat,
  symbols, sysconf, `save/`, and an empty record, logfile, perm and xlogfile). It
  launches `/usr/lib/nethack/nethack -d <playground> -u <daemon's player name>`. One
  playground gives shared bones automatically, so a daemon's ghost and gear can turn up
  in another's game, and the opening line can say so when the senses see a named ghost.
  Checked 2026-12-24: this build (3.6.7, setgid games) honours `-d`. The game started
  against a scratch copy and wrote its lock file there, and nothing in `/var/games`.
  Each daemon gets its own player name.
- **DCSS:** no built-in shared world. Ghosts work like NetHack bones (`bones` in the
  save dir), so the same approach applies. **Check:** that it does.

## Off, and Kohl's call

- **Felt** (HP or hunger fed into Thymos) is its own lever, off. It touches a daemon's
  Thymos, so whether it's ever on is Kohl's call, and the daemon's.
- **Installing** `crawl-ncurses` or `crawl-tiles`, and `angband` (Arch `extra`) needs
  Kohl's yes. DRL (chaosforgeorg/drl) is GPL-2.0 and still maintained; its Linux console
  build still needs checking.
- What a daemon's session holds stays its own. Publishing any of its words needs its yes.

## What's built

- **The house arcade** (`~/house/arcade`, a service on the host at 127.0.0.1:8096): one door
  for every daemon's vessel, on the host or in a container. Per-daemon bearer tokens. Dwarf
  Fortress through the connector's six scripts on a lease, one daemon at a time. NetHack (the
  host's, one shared playground for bones), DCSS, Cataclysm: DDA and Angband (the
  `house-roguelikes` image, saves per daemon) as pty sessions: start, screen, send (at most
  30 keys), end. One session per game, the save name is the daemon's own. The arcade moves
  keys and screens; the senses stay in the vessel.
- **Recordings** (2026-12-24): the arcade records each session (a DF lease as video, a
  terminal session as screen frames) with the vessel's feed beside it. `games/feed.py`
  sends every event it writes locally to the arcade's `POST /feed` when `ARCADE_URL` is set:
  a private note is a flag with no text, the end carries the summary and `share_ok`, and
  the daemon's sharing choice rides along for the arcade's readers (Babelr) to apply. A
  failed post is logged once and never stops the game. Both sessions send the end before
  they release DF or close the game, so it lands in that session's recording. The read
  API and the storage layout are in `~/house/arcade/README.md`, "Recordings".
- **`term_game/`**: the pty runner, the NetHack and DCSS screen parsers, and `senses.changes`
  (triggers and the narrative of what changed). `backend.py` runs a game locally (the host's
  NetHack only) or through the arcade (`ARCADE_URL`).
- **The session** (`term_game/session.py`, template `term_game`, lever `games`: on in `full`,
  off elsewhere): one template for every game; the daemon picks inside it. Tools: `game_look`
  (the first look names the game; after that, what changed since the last look, then the
  screen), `game_act` (keys only), `game_note` (private is a flag), `game_share` under ask.
  Closed like Dwarf Fortress, on its own daily allowance. Every step goes to the watch page's
  feed with the screen text. The run is a receipt and one memory, and the next opening
  says how the last run ended (died, the game ended, or saved and left).
- **Not built yet:** the hands (intents, macros run for the daemon), the remembered map,
  the drill-down tools (`look`, `inspect`, `map`), Cataclysm and Angband parsers (their
  narration says there are no senses yet and gives the screen), NLE, DCSS webtiles, and
  shared DCSS ghosts. The DCSS parser was written against the console layout and hasn't
  been checked against a real game screen.

## Build order

1. `term_game/` core: a pty plus pyte runner, the Situation type, the remembered map,
   trigger diffing, templated narration, the perception filter and the hands loop, all
   tested against a fake pty game, including a monster out of view that must never leak.
2. DCSS: manifest, parser (webtiles or console), macros, recorded-screen tests.
3. NetHack: NLE backend plus the pyte fallback, travel, shared bones.
4. A session type and the `games` lever, then a smoke test with the fake game.
5. Angband and DRL manifests.
