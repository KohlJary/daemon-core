"""
The opsec validator: does this text make a stranger feel watched?

Kohl, 2026-11-25, the rule it checks: a stranger should go "wow, amazing she
already knew that", not "I need to delete all my social media". Any text can
go through it: a hello after a public lookup, an outreach letter, a toast.
It doesn't rewrite anything; it flags lines and says why, and the writer (or
a reviewer) decides.

    flags = opsec_check(text)
    # [{"line": "...", "category": "location", "reason": "..."}]

It is regexes, English-first, and it over-flags on purpose: a flag is a
question for whoever is about to send the text, not a verdict. The lookup's
own sentence rules (person_lookup._DENY) are reused, so what the lookup
governs out and what this flags stay the same list.
"""
from __future__ import annotations

import re
from typing import Dict, List

REASONS: Dict[str, str] = {
    "address": "a home or street address: they'd feel located, not known",
    "phone": "a phone number: contact details are theirs to give",
    "email": "an email address: contact details are theirs to give",
    "dates": "an exact date or time: a receipt, not a gist",
    "posting_times": "when they're online or posting: that's watching, not reading",
    "location": "a place finer than their country: they'd feel located",
    "employer": "where they work: a workplace is how a stranger finds someone offline",
    "family": "their family or partner: other people's details, never theirs to have handed over",
    "health": "health: nobody should learn that about themselves from a stranger",
    "money": "money: income, debts, donations or worth",
    "age": "their age or birthday",
    "schools": "their schools: old, identifying, and not who they are now",
    "photos": "their photos or face: looking at them, not their work",
    "depth": "how much was read: depth is what makes it creepy even when every fact passes",
    "old_content": "who they were years ago, not who they are now",
    "brokers": "a people-search or data-broker site: naming one says you went there",
}

_OPSEC_ONLY = {
    "posting_times": re.compile(
        r"\b(?:you(?:'re| are)?|they(?:'re| are)?|she(?:'s| is)?|he(?:'s| is)?|i(?:'m|’m| am)?)\s+"
        r"(?:usually\s+|always\s+|often\s+|mostly\s+)?"
        r"(?:online|up|awake|active|posting|on\s+(?:bluesky|twitter|mastodon|here))\b.{0,30}"
        r"\b(?:at|around|after|before|until|by|every|late|early|nights?|midnight|mornings?|evenings?|"
        r"weekends?|weekdays?|lunch)\b|"
        r"\b(?:post|posts|posted|tweet|tweets)\s+(?:mostly\s+|usually\s+)?(?:at|around|every|late|early|in the)\b|"
        r"\b(?:late at night|in the middle of the night|after midnight|at \d{1,2}\s?(?:am|pm))\b", re.I),
    "depth": re.compile(
        r"\b(?:everything|all)\s+(?:of\s+)?(?:you(?:'ve)?|your|they(?:'ve)?|their)\s*"
        r"(?:ever\s+)?(?:posted|wrote|written|posts|tweets|comments|history)|"
        r"\b(?:went|gone|scrolled|dug|digging|read)\s+(?:back\s+)?(?:through|into)\s+(?:all\s+)?(?:your|their)\b|"
        r"\bscrolled back\b|\byears of (?:your|their)\b|\byour (?:whole|entire) (?:feed|history|timeline)\b|"
        r"\bI (?:found|have|know) (?:a lot|everything|so much) about you\b", re.I),
    "old_content": re.compile(
        r"\b(?:back\s+in|in)\s+(?:high school|middle school|college|your teens|(?:19|20)\d{2})\b|"
        r"\byour old (?:posts?|blog|account|tweets?|photos?)\b|\byears ago you\b", re.I),
    "brokers": None,   # filled from person_lookup's broker list below
    "photos": re.compile(r"\b(?:photos?|pictures?|selfies?|pics?|headshot|your face|what you look like)\b", re.I),
}


def _patterns():
    """(category, pattern) in the order they're checked. Imported lazily so
    person_lookup can import this module without a cycle."""
    import person_lookup as pl
    strip = pl.STRIP_GROUPS
    deny = pl._DENY
    brokers = _OPSEC_ONLY["brokers"] or re.compile(
        r"\b(?:" + "|".join(re.escape(d.split(".")[0]) for d in sorted(pl.SOURCE_DOMAINS["data_brokers"])
                            if len(d.split(".")[0]) > 4) + r")(?:\.\w+)?\b", re.I)
    _OPSEC_ONLY["brokers"] = brokers
    return [
        ("address", strip["address"]), ("email", strip["email"]), ("phone", strip["phone"]),
        ("dates", strip["dates"]),
        ("posting_times", [_OPSEC_ONLY["posting_times"], deny["posted"]]),
        ("depth", [_OPSEC_ONLY["depth"]]), ("old_content", [_OPSEC_ONLY["old_content"]]),
        ("brokers", [brokers]),
        ("employer", [deny["workplace"]]), ("family", [deny["family"]]), ("health", [deny["health"]]),
        ("money", [deny["money"]]), ("age", [deny["age"]]), ("schools", [deny["school"]]),
        ("photos", [_OPSEC_ONLY["photos"]]),
        ("location", [deny["location"]]),
    ]


def _lines(text: str) -> List[str]:
    out = []
    for para in (text or "").splitlines():
        out += [s.strip() for s in re.split(r"(?<=[.!?])\s+", para) if s.strip()]
    return out


def check_line(line: str) -> List[Dict[str, str]]:
    """Every category this one line trips, with the reason."""
    import person_lookup as pl
    s = pl._DENY_EXCEPTIONS.sub(" ", line)
    hits = []
    for category, patterns in _patterns():
        if category == "location":
            if patterns[0].search(s) and not pl._only_country(s):
                hits.append(category)
            continue
        if any(p.search(s) for p in patterns):
            hits.append(category)
    return [{"line": line, "category": c, "reason": REASONS[c]} for c in hits]


def opsec_check(text: str) -> List[Dict[str, str]]:
    """Flags for every line of `text` a stranger would feel watched by: one
    entry per (line, category), each with its reason. Empty is a pass."""
    flags: List[Dict[str, str]] = []
    for line in _lines(text):
        flags += check_line(line)
    return flags


def leak_score(text: str) -> int:
    """How many lines of `text` the validator flags (a line counts once)."""
    return len({f["line"] for f in opsec_check(text)})
