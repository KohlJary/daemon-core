"""
Dwarf Fortress for daemons: a DFHack connector, a turn loop, and a memory writeback.

  connector.py   DFHack: observe the screen and the adventurer; act by keys and clicks
  game.py        Game and play(): observe, decide, act, remember
  memory.py      remember(): the run as a receipt file and one memory of the daemon's own
  session.py     the vessel session (agent loop as the decide step), behind lever dwarf_fortress
  fake_dfhack.py a stand-in dfhack-run with a tiny invented world, for tests and trying it out

  install.py     the free Classic build + DFHack, downloaded and checked (python -m dwarf_fortress install)

On in the `full` profile, offered only while a game answers. See docs/dwarf-fortress.md.
"""
from .connector import DFHack, DFHackError
from .game import Game, play
from .memory import remember

__all__ = ["DFHack", "DFHackError", "Game", "play", "remember"]
