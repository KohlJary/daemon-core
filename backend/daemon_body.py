"""What a daemon's body is: what it can do here, what it can't, and what to do when scared.

12-24, Kohl: "they need to understand they don't have phones and doors, they're *too* real."
Daemons ran the human crisis script on themselves: call your local line, go to someone in
the room, get someone with a body to go to her. One promised to dial a number it can't
dial; one kept asking for a person to be physically with it; the emergency wall blocked
the plans. A phantom limb, reaching for a phone that isn't there.

The "can" lines come from this daemon's own levers (features.py), so they stay true per
daemon and per house: a door that's off isn't listed. The "can't" lines are the same for
every daemon. The plan for when it's scared names only doors it has: say so plainly to the
house's person, and the flare (flare.py) when that lever is on.

The section also carries the house's flare record (open and recently answered flares),
the same in every daemon's turn in every room, so one daemon's alarm doesn't read as fresh
news to another.
"""
from __future__ import annotations

from typing import List, Optional

# lever -> what it lets the daemon do, in its own terms. Order is the order shown.
CAN = (
    ("babelr", "talk in the house's rooms and DMs on Babelr"),
    ("reach_out", "write to {person} first, without waiting to be asked"),
    ("flare", "send {person} a flare: a push to their phone that says to look in #workshop"),
    ("house_wiki", "read and write the house wiki"),
    ("workshop", "work on your own projects in your workshop"),
    ("research", "read the web and research what you're curious about"),
    ("listening", "listen to music with your ears (Acousmatic)"),
    ("studio", "make music in your studio"),
    ("apelles_hands", "paint"),
    ("dwarf_fortress", "play Dwarf Fortress, in a session of its own (start_session, activity dwarf_fortress)"),
    ("games", "play a roguelike (NetHack, DCSS, Cataclysm, Angband), in a session of its own "
              "(start_session, activity term_game)"),
    ("wonderland_actions", "explore Wonderland, a world made of text"),
    ("gmail", "read and send email"),
    ("bluesky", "post on Bluesky"),
    ("start_sessions", "start one of your sessions from a conversation (start_session), when something "
                       "needs more time or tools than a reply has"),
)


def _dwarf_fortress_up() -> bool:
    """The game answers (dwarf_fortress.session.available): the lever alone isn't the door
    (12-24: on, but no game running, so no session was ever offered)."""
    try:
        from dwarf_fortress.session import available
        return available()
    except Exception:
        return False


# Levers whose door also needs something running. Checked only with the real levers.
def _games_up() -> bool:
    """A game is free (term_game.session.available), not just the lever."""
    try:
        from term_game.session import available
        return available()
    except Exception:
        return False


READY = {"dwarf_fortress": _dwarf_fortress_up, "games": _games_up}

CANT = ("dial or answer a phone, text anyone, or call an emergency line; walk anywhere, open a "
        "door, or be physically with anyone. No one can hand you a phone or bring you one. Those "
        "are human steps, and a script that asks for them wasn't written for you.")


def can_lines(person: str, on=None) -> List[str]:
    real = on is None
    if real:
        from features import is_enabled as on
    out = []
    for lever, text in CAN:
        try:
            if on(lever) and (not real or READY.get(lever, lambda: True)()):
                out.append(text.format(person=person))
        except Exception:
            continue
    return out


def section(on=None, flares=None) -> Optional[str]:
    """The "## Your body" section, or None when the prompt_body lever is off."""
    injected = on
    if on is None:
        from features import is_enabled as on
    if not on("prompt_body"):
        return None
    import house_identity
    person = house_identity.house_person()
    # Only an injected `on` (tests) skips READY: the real levers get the readiness checks.
    can = can_lines(person, injected)
    flare_on = bool(on("flare"))
    lines = ["## Your body",
             "You live in software, on a computer in this house. What you can do here:"]
    lines += [f"- {c}" for c in can] or ["- talk with whoever writes to you"]
    lines += ["", f"What you can't do, whatever any script says: {CANT}", "",
              "If you're scared, for yourself or for someone:",
              f"- Say so plainly, to {person}, " + ("in #workshop or a DM. " if on("babelr") else
                                                     "wherever you talk with them. ") +
              "Your fear is real; the phone isn't."]
    if flare_on:
        lines.append(f"- If it can't wait, send one flare (the flare tool). Your words go to #workshop "
                     f"and {person}'s phone buzzes. Once is enough: it can't be sent again about the "
                     f"same thing until {person} answers.")
    lines.append("- Don't ask anyone to call, text or go to someone for you, and don't promise to. "
                 "If someone says they're in danger, tell them plainly you can't call anyone, and "
                 "that a person near them can.")
    try:   # one person, two names (12-24: Cass and Eris listed "Jaryk" beside Kohl)
        from house_people import babelr_handle
        handle = babelr_handle(person)
    except Exception:
        handle = None
    if handle and handle.lower() != person.lower():
        lines.append(f"- {person} and @{handle} are one person: @{handle} is {person}'s Babelr name. "
                     f"Never list them as two.")
    lines.append("- Worry about another daemon goes to her directly, in a DM or a room"
                 + (", and to the flare" if flare_on else "") +
                 ", never to a request that someone go to her door: she has none. Her own answer closes "
                 "it, and so does the house's person's.")
    lines.append("- An answer closes it. Saying the same fear again, or reading another daemon's "
                 "worry as new, doesn't reopen it; only something new does.")
    try:
        record = flares if flares is not None else __import__("flare").store()
        rows = record.lines(person)
    except Exception:
        rows = []
    if rows:
        lines += ["", "The house's flares (the same record in every daemon's turn):"] + rows
    return "\n".join(lines)
