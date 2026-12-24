"""One door for terminal games (docs/game-senses.md).

pty.py runs a game in a pseudo-terminal and reads its screen with pyte; a per-game
parser (nethack.py, ...) turns the screen into a Situation at the player's resolution;
senses.py diffs two situations into decision-point triggers and a short narrative,
salience first. Deterministic throughout: no model in this package.
"""
