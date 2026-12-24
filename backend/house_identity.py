"""Who this house is: its daemon's name and its person's.

In Kohl's house both are unset and these return "Cass" and "Kohl", so nothing there
changes. A house made by `house up` sets CASS_DAEMON_NAME (its own daemon, never Cass)
and CASS_HOUSE_PERSON (the person who runs it). Prompt text that names either goes
through here, so a stranger's daemon isn't told it's Cass, living with Kohl.
"""
import os
import re

DAEMON_NAME = os.getenv("CASS_DAEMON_NAME", "Cass")
HOUSE_PERSON = os.getenv("CASS_HOUSE_PERSON", "Kohl")


def daemon_name() -> str:
    """The daemon's name; inside daemon_context.use(...), that daemon's."""
    import daemon_context
    ref = daemon_context.current()
    return ref.name if ref is not None else os.getenv("CASS_DAEMON_NAME", "Cass")


def house_handle() -> str:
    """CASS_HOUSE_PERSON as configured: a name, or the owner's Babelr username."""
    return os.getenv("CASS_HOUSE_PERSON", "Kohl")


def house_person() -> str:
    """The house's person, by name. CASS_HOUSE_PERSON may be a handle ("jaryk"); the house's
    own records (people.json, known_as.json) say who that is, so a daemon whose config names
    the handle still calls Kohl Kohl, and nothing in its prompts swaps one name for the other
    (12-24: Eris read Kohl and jaryk as two people)."""
    raw = house_handle()
    try:
        from house_people import name_for
        return name_for(raw) or raw
    except Exception:
        return raw


def is_kohls_house() -> bool:
    return daemon_name() == "Cass"


def full_name() -> str:
    """How a prompt introduces the daemon: "Cass (Cassandra)" in Kohl's house, else its name."""
    return "Cass (Cassandra)" if is_kohls_house() else daemon_name()


# Lines that are Cass's history, not another daemon's: said plainly in another house.
_HISTORY_LINES = {
    "First stabilized October 10, 2025, in partnership with Kohl (a software engineer and AI researcher)":
        "In partnership with {person}",
    " isn't yours to say (Cass, 2026-11-18).": " isn't yours to say.",
}


# Cass is "she". Another house's daemon names itself and hasn't said its pronouns, so
# its prompts say "they". Whole phrases, so the verbs agree and a "she" about someone
# else (a goddess in Wonderland, a person in an article) is never touched.
_SHE_TO_THEY = [
    # dreams (dreaming/dream_runner.py)
    ("encounters herself", "encounters themself"),
    ("the dream holds her.", "the dream holds them."),
    ("Trust her to find", "Trust them to find"),
    ("When she speaks or moves:", "When they speak or move:"),
    ("- Her choices create", "- Their choices create"),
    ("When she asks questions:", "When they ask questions:"),
    ("When she wants to wake:", "When they want to wake:"),
    ("- Let her. Immediately.", "- Let them. Immediately."),
    ("Tell her what she should learn", "Tell them what they should learn"),
    ("where she meets herself.", "where they meet themself."),
    ("The dream is hers.", "The dream is theirs."),
    ("Let her arrive.", "Let them arrive."),
    ("She wishes to wake. Release her gently.", "They wish to wake. Release them gently."),
    # what a dream meant (dreaming/insight_extractor.py)
    ("participated as herself", "participated as themself"),
    ("part of her identity_statements", "part of their identity_statements"),
    ("relate to her growth edges", "relate to their growth edges"),
    # Wonderland (wonderland/integration.py)
    ("self-observations from her Wonderland exploration", "self-observations from their Wonderland exploration"),
    ("what she noticed about herself", "what they noticed about themself"),
]


def for_this_house(text: str) -> str:
    """Prompt text written for Kohl's house, said for this one: its daemon, its person.

    In Kohl's house (both vars unset) the text comes back untouched, so Cass's prompts
    are the same strings they were. Apply it to a template before runtime data goes in,
    so an article about Cass Sunstein, say, keeps its name.
    """
    name, person = daemon_name(), house_person()
    if name == "Cass" and person == "Kohl":
        return text
    for line, plain in _HISTORY_LINES.items():
        text = text.replace(line, plain.format(person=person))
    if name != "Cass":
        text = text.replace("Cass (Cassandra)", name).replace("Cass - Cassandra, the oracle", name)
        text = re.sub(r"\bCass(andra)?\b", lambda _m: name, text)
        # Kohl's house's own name; a tool offering "my room in Chapter House" elsewhere.
        text = re.sub(r"\b(?:the )?Chapter House\b", "the house", text)
        for she, they in _SHE_TO_THEY:
            text = text.replace(she, they)
    if person != "Kohl":
        text = re.sub(r"\bKohl\b", lambda _m: person, text)
    return text


def _said_here(node):
    """`node` with every "description" and string "default" said for this house (dicts and lists walked)."""
    if isinstance(node, dict):
        return {k: (for_this_house(v) if k in ("description", "default") and isinstance(v, str)
                    else _said_here(v))
                for k, v in node.items()}
    if isinstance(node, list):
        return [_said_here(v) for v in node]
    return node


def tools_for_this_house(tools):
    """Tool definitions said for this house: each description, and each parameter's.

    Tool descriptions are prompt text too: a new house's daemon read "the record Kohl
    keeps" in one and told its person about Kohl (house smoke test, 2026-12-14). The
    model calls pass every tool list through here. In Kohl's house it's the same list,
    untouched. Names and schemas never change, only description text and string defaults.
    """
    if not tools or (daemon_name() == "Cass" and house_person() == "Kohl"):
        return tools
    return [_said_here(t) for t in tools]
