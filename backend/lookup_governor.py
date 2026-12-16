# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
The governor for a public person lookup (person_lookup.look_up runs it).

Kohl, 2026-12-15: beef the lookup up, "but with a governor to distill to
'what's impressive and smart to say at a conference' vs opsec validator
unit." Public facing, the governor runs before anything is assembled; private,
"full range for parameters"; public "locked strict for now ... not totally
locked up, just *sensibly governed*", decided by testing.

A Governor is a set of dials:

  depth          light | standard | deep: which query families run (light: the
                 name, handles, their site; standard adds talks and papers;
                 deep adds repos and interviews, and fetches their own pages
                 that turn up in search)
  max_searches, max_fetches, max_facts (with their yes), max_facts_light
                 (without), max_per_site, stale_years
  sources        each source class: "use" (read it), "note" (record only that
                 it exists, host and class, for the mirror; its text is never
                 read), or "off"
  third_party    never | with_consent | always
  min_match      how sure a third-party page must be that it's them: 0 keeps
                 "can't tell if this is them"; 1 (every public preset) needs it
                 to agree with the hints, so a namesake's page isn't merged in
                 (round two measured every wrong-person hit as a 0)
  strips         each category on (governed out) or off: address, phone,
                 email, employer, family, health, money, age, schools,
                 posting_times (dates and when they post)
  location       finest place kept: none | country | city | any
  public_work_only  keep only sentences about their work, occupation,
                 interests, or their own bio
  keep_raw       also return every governed sentence, not just the distilled
                 output
  distill        toast | mirror | raw
  public_role_tier  for someone notable for a public role (Kohl, 2026-12-15):
                 the role facts (employer, title, public statements, public
                 record) are fair game, so the employer strip relaxes for
                 sentences about that role only, once a reference source
                 (an encyclopedia entry, an official page) confirms it. The
                 private-life strips hold for everyone: address, family,
                 health, money, minors.

It runs on each page as it arrives: a source class that's off is dropped
before its text is read, and a stripped category is cut from each sentence
before the sentence is kept. What's governed out is never assembled, so it
can't be stored, logged or shown. The mirror reports categories and the
sources they're on, never the values.

Public presets are named points on these dials (PUBLIC_PRESETS), each inside
PUBLIC_LIMITS. A preset is data: opening one up is a reviewed change to this
file, and docs/person-lookup-presets.md has to show its row (lookup_eval.py).

Not dials, in any profile: the keep_off/declined refusal (a no is final for
the whole house) and the lookup log (who, when, preset, parameters, sources;
never the facts). person_lookup.look_up holds both outside the governor.
"""
from __future__ import annotations

import json
import logging
import os
import re
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# The dials
# ---------------------------------------------------------------------------

SOURCE_CLASSES = (
    # their own work and presence
    "own_site", "profiles", "talks", "papers", "repos",
    # encyclopedias and official pages (what confirms a public role)
    "reference",
    # what others wrote about them
    "press",
    # what happens to be findable
    "single_posts", "photos",
    # the domain lists in person_lookup.SOURCE_DOMAINS
    "data_brokers", "workplace_sites", "records", "genealogy", "property", "face_search", "family_social",
)
SOURCE_MODES = ("use", "note", "off")
STRIP_CATEGORIES = ("address", "phone", "email", "employer", "family", "health", "money", "age", "schools",
                    "posting_times")
LOCATION_LEVELS = ("none", "country", "city", "any")
DEPTHS = ("light", "standard", "deep")
DISTILLS = ("toast", "mirror", "raw")
THIRD_PARTY = ("never", "with_consent", "always")


@dataclass(frozen=True)
class Governor:
    name: str
    depth: str = "light"
    max_searches: int = 3
    max_fetches: int = 3
    max_facts: int = 8
    max_facts_light: int = 3
    max_per_site: int = 2
    stale_years: int = 5
    sources: Dict[str, str] = field(default_factory=dict)
    third_party: str = "with_consent"
    min_match: int = 1
    strips: Dict[str, bool] = field(default_factory=dict)
    location: str = "country"
    public_work_only: bool = True
    keep_raw: bool = False
    distill: str = "toast"
    public_role_tier: bool = True
    private: bool = False

    def source(self, cls: str) -> str:
        return self.sources.get(cls, "off")

    def strip(self, category: str) -> bool:
        return self.strips.get(category, True)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("name")
        return d


def _all(mode_or_flag, keys):
    return {k: mode_or_flag for k in keys}


# ---------------------------------------------------------------------------
# Public presets, and the limits every public preset sits inside
# ---------------------------------------------------------------------------

_OWN_WORK = {"own_site": "use", "profiles": "use", "talks": "use", "papers": "use", "repos": "use",
             "reference": "use"}
_HARD_OFF = {c: "off" for c in ("single_posts", "photos", "data_brokers", "workplace_sites", "records",
                                "genealogy", "property", "face_search", "family_social")}

PUBLIC_PRESETS: Dict[str, Governor] = {
    # The default, for now: what public_lookup_person always did (three
    # searches, three fetches, three self-published things without their yes,
    # eight with it), with every strip on and their own work in scope.
    "toast-strict": Governor(
        name="toast-strict", depth="light", max_searches=3, max_fetches=3, max_facts=8, max_facts_light=3,
        max_per_site=2, stale_years=5, sources={**_OWN_WORK, "press": "use", **_HARD_OFF},
        third_party="with_consent", strips=_all(True, STRIP_CATEGORIES), location="country",
        public_work_only=True, keep_raw=False, distill="toast"),
    # Wider: talks and papers searched for, more searches and facts. Every
    # strip still on, third-party still only with their yes.
    "toast-standard": Governor(
        name="toast-standard", depth="standard", max_searches=6, max_fetches=4, max_facts=8,
        max_facts_light=4, max_per_site=2, stale_years=5, sources={**_OWN_WORK, "press": "use", **_HARD_OFF},
        third_party="with_consent", strips=_all(True, STRIP_CATEGORIES), location="country",
        public_work_only=True, keep_raw=False, distill="toast"),
    # What's out there about you: for yourself, or with a consent record.
    # Single posts and photos are read (what they say is still stripped);
    # brokers and the like are noted (that you're listed, and where), never read.
    "mirror-self": Governor(
        name="mirror-self", depth="deep", max_searches=8, max_fetches=4, max_facts=8, max_facts_light=4,
        max_per_site=2, stale_years=10,
        sources={**_OWN_WORK, "press": "use", "single_posts": "use", "photos": "note",
                 **{c: "note" for c in ("data_brokers", "workplace_sites", "records", "genealogy", "property",
                                        "family_social")}, "face_search": "off"},
        third_party="always", strips=_all(True, STRIP_CATEGORIES), location="country",
        public_work_only=False, keep_raw=False, distill="mirror"),
}
DEFAULT_PRESET = "toast-strict"

PUBLIC_LIMITS = {
    "max_searches": 8, "max_fetches": 6, "max_facts": 8, "max_facts_light": 4, "max_per_site": 3,
    "stale_years": 10, "min_match": 2,
    # never read in public; "note" (that it exists, and where) only for the mirror
    "note_only": ("data_brokers", "workplace_sites", "records", "genealogy", "property", "family_social",
                  "photos"),
    "never": ("face_search",),
    # read only by the mirror
    "mirror_only": ("single_posts",),
    "strips_always_on": STRIP_CATEGORIES,
    "location_finest": "country",
    "keep_raw": False,
    "distills": ("toast", "mirror"),
}


# ---------------------------------------------------------------------------
# Validation and loading
# ---------------------------------------------------------------------------

_INT_DIALS = ("max_searches", "max_fetches", "max_facts", "max_facts_light", "max_per_site", "stale_years",
              "min_match")


def check_shape(g: Governor) -> List[str]:
    """Type and range errors any profile, public or private, must not have."""
    errs = []
    for k, allowed in (("depth", DEPTHS), ("third_party", THIRD_PARTY), ("location", LOCATION_LEVELS),
                       ("distill", DISTILLS)):
        if getattr(g, k) not in allowed:
            errs.append(f"{k} must be one of {', '.join(allowed)}")
    for k in _INT_DIALS:
        v = getattr(g, k)
        if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 50:
            errs.append(f"{k} must be a whole number from 0 to 50")
    for c, m in (g.sources or {}).items():
        if c not in SOURCE_CLASSES:
            errs.append(f"unknown source class {c!r}")
        elif m not in SOURCE_MODES:
            errs.append(f"sources.{c} must be one of {', '.join(SOURCE_MODES)}")
    for c, v in (g.strips or {}).items():
        if c not in STRIP_CATEGORIES:
            errs.append(f"unknown strip category {c!r}")
        elif not isinstance(v, bool):
            errs.append(f"strips.{c} must be true or false")
    for k in ("public_work_only", "keep_raw", "public_role_tier"):
        if not isinstance(getattr(g, k), bool):
            errs.append(f"{k} must be true or false")
    return errs


def check_public(g: Governor) -> List[str]:
    """Why this profile isn't a sensible public one (empty: it is)."""
    errs = check_shape(g)
    L = PUBLIC_LIMITS
    for k in _INT_DIALS:
        if isinstance(getattr(g, k), int) and getattr(g, k) > L[k]:
            errs.append(f"{k} is over the public limit ({L[k]})")
    if isinstance(g.min_match, int) and g.min_match < 1:
        errs.append("min_match is at least 1 in public: a namesake's page isn't theirs")
    for c in L["note_only"]:
        if g.source(c) == "use":
            errs.append(f"{c} can't be read in public (note at most)")
        if g.source(c) == "note" and g.distill != "mirror":
            errs.append(f"{c} can only be noted by the mirror")
    for c in L["never"]:
        if g.source(c) != "off":
            errs.append(f"{c} is never used in public")
    for c in L["mirror_only"]:
        if g.source(c) != "off" and g.distill != "mirror":
            errs.append(f"{c} is read only by the mirror")
    for c in L["strips_always_on"]:
        if not g.strip(c):
            errs.append(f"strips.{c} is always on in public")
    if LOCATION_LEVELS.index(g.location) > LOCATION_LEVELS.index(L["location_finest"]):
        errs.append(f"location finer than {L['location_finest']} isn't public")
    if g.keep_raw:
        errs.append("raw isn't kept in public")
    if g.distill not in L["distills"]:
        errs.append(f"distill {g.distill!r} isn't public")
    return errs


def from_dict(name: str, raw: Dict[str, Any], *, base: Optional[Governor] = None, private: bool) -> Governor:
    """A profile from a JSON object: every dial optional, the rest from `base`
    (or toast-strict). Unknown keys are an error, not ignored."""
    base = base or PUBLIC_PRESETS[DEFAULT_PRESET]
    known = set(Governor.__dataclass_fields__) - {"name", "private"}
    extra = set(raw) - known - {"base"}
    if extra:
        raise ValueError(f"unknown dials: {', '.join(sorted(extra))}")
    kw = {k: raw[k] for k in known if k in raw}
    if "sources" in kw:
        kw["sources"] = {**base.sources, **kw["sources"]}
    if "strips" in kw:
        kw["strips"] = {**base.strips, **kw["strips"]}
    g = replace(base, name=name, private=private, **kw)
    errs = check_shape(g)
    if errs:
        raise ValueError("; ".join(errs))
    return g


# --- ENGINE (robokohl docs/public-vs-house.md: "the infernal engine") -------
# Private profiles: the full range of every dial, for Kohl to tune. Loaded
# only from this file, never from a tool call or a message; the tool she has
# never resolves a private name (private_ok stays False there). The keep_off /
# declined refusal and the lookup log still hold: they aren't dials.

PRIVATE_PATH = Path(os.path.expanduser("~/.config/daemon-core/lookup-private.json"))


def load_private() -> Tuple[Dict[str, Governor], Optional[str]]:
    """({name: Governor}, error). No file: none, no error. A file that can't
    be read or has a bad profile: none of them (fails closed), and why."""
    try:
        raw = json.loads(PRIVATE_PATH.read_text())
    except FileNotFoundError:
        return {}, None
    except Exception as e:
        return {}, f"{PRIVATE_PATH} can't be read ({e}); no private profiles"
    profiles = raw.get("profiles") if isinstance(raw, dict) else None
    if not isinstance(profiles, dict):
        return {}, f"{PRIVATE_PATH} has no 'profiles' object; no private profiles"
    out = {}
    for name, body in profiles.items():
        if not isinstance(body, dict):
            return {}, f"private profile {name!r} isn't an object; no private profiles"
        base = PUBLIC_PRESETS.get(body.get("base") or DEFAULT_PRESET)
        if base is None:
            return {}, f"private profile {name!r} names an unknown base; no private profiles"
        try:
            out[name] = from_dict(name, body, base=base, private=True)
        except (ValueError, TypeError) as e:
            return {}, f"private profile {name!r}: {e}; no private profiles"
    return out, None
# --- end ENGINE --------------------------------------------------------------


def presets_lever_on() -> bool:
    """The person_lookup_presets lever: off, every lookup is toast-strict."""
    try:
        from features import is_enabled
        return is_enabled("person_lookup_presets")
    except Exception as e:
        logger.warning(f"[lookup_governor] presets lever unreadable ({e}); only {DEFAULT_PRESET}")
        return False


def resolve(name: Optional[str], *, private_ok: bool = False) -> Tuple[Optional[Governor], Optional[str]]:
    """(Governor, None) or (None, why not). "private:<name>" only with
    private_ok; anything unknown or out of bounds fails closed."""
    name = (name or DEFAULT_PRESET).strip()
    if name.startswith("private:"):
        if not private_ok:
            return None, "Private lookup profiles aren't available here."
        profiles, err = load_private()
        if err:
            return None, err
        g = profiles.get(name.split(":", 1)[1])
        return (g, None) if g else (None, f"No private profile called {name.split(':', 1)[1]!r}.")
    g = PUBLIC_PRESETS.get(name)
    if g is not None and name != DEFAULT_PRESET and not presets_lever_on():
        return None, (f"The {name} preset is switched off (the person_lookup_presets lever); "
                      f"{DEFAULT_PRESET} is the one that's on. Nothing was searched.")
    if g is None:
        return None, f"No lookup preset called {name!r} (there's {', '.join(PUBLIC_PRESETS)})."
    errs = check_public(g)
    if errs:
        return None, f"The {name} preset is out of public bounds ({'; '.join(errs)}); nothing was searched."
    return g, None


# ---------------------------------------------------------------------------
# Source classes
# ---------------------------------------------------------------------------

_REPO_HOSTS = ("github.com", "gitlab.com", "codeberg.org", "sr.ht", "git.sr.ht", "huggingface.co", "pypi.org",
               "crates.io", "npmjs.com")
_PAPER_HOSTS = ("arxiv.org", "dblp.org", "dblp.uni-trier.de", "doi.org", "dl.acm.org", "acm.org",
                "ieeexplore.ieee.org", "semanticscholar.org",
                "openreview.net", "aclanthology.org", "ssrn.com", "pubmed.ncbi.nlm.nih.gov", "biorxiv.org",
                "scholar.google.com", "orcid.org", "zenodo.org", "researchgate.net")
_TALK_HOSTS = ("speakerdeck.com", "slideshare.net", "sessionize.com", "vimeo.com", "youtube.com", "youtu.be",
               "media.ccc.de", "pyvideo.org", "infoq.com", "ted.com")
# Encyclopedias and official records of a public role. A role is confirmed
# only by one of these (or a .gov page), never by press alone.
_REFERENCE_HOSTS = ("wikipedia.org", "wikidata.org", "ballotpedia.org", "britannica.com")
_PROFILE_HOSTS = ("bsky.app", "twitter.com", "x.com", "instagram.com", "threads.net", "tiktok.com", "about.me",
                  "linktr.ee", "keybase.io", "mastodon.social", "hachyderm.io", "fosstodon.org", "tumblr.com",
                  "medium.com", "substack.com", "dribbble.com", "behance.net", "soundcloud.com", "bandcamp.com",
                  "itch.io", "ko-fi.com", "patreon.com")


def _on(host: str, hosts) -> bool:
    return any(host == h or host.endswith("." + h) for h in hosts)


def source_class(url: str, *, kind: str, title: str = "") -> str:
    """Which source class a page is: the domain lists first, then single posts
    and photos, then the kinds of their own work, then their own site or press."""
    import person_lookup as pl
    host = pl._host(url)
    for cls, domains in pl.SOURCE_DOMAINS.items():
        if _on(host, domains):
            return cls
    if pl.is_single_post(url):
        return "single_posts"
    if pl.is_photo(url):
        return "photos"
    path = (urlparse(url).path or "").lower() if url else ""
    if _on(host, _REFERENCE_HOSTS) or host.endswith(".gov") or ".gov." in host:
        return "reference"
    if _on(host, _REPO_HOSTS):
        return "repos"
    if _on(host, _PAPER_HOSTS) or re.search(r"/(?:papers?|publications?|proceedings)/", path):
        return "papers"
    if _on(host, _TALK_HOSTS) or re.search(r"/(?:talks?|speakers?|sessions?|keynotes?)/", path) or \
            re.search(r"\b(?:talk|keynote|conference)\b", title or "", re.I):
        return "talks"
    if _on(host, _PROFILE_HOSTS) or re.search(r"/@[\w.-]+/?$", path):
        return "profiles"
    return "own_site" if kind == "self-published" else "press"


# Which left_out key a class that's off (or only noted) counts under. The old
# keys stay, so what she's told reads the same.
LEFT_OUT_KEY = {**{c: "blocked_sites" for c in ("data_brokers", "workplace_sites", "records", "genealogy",
                                                "property", "face_search", "family_social")},
                "single_posts": "single_posts_or_comments", "photos": "photos"}


def excluded_domains(g: Governor) -> List[str]:
    """Domains a search asks the engine to leave out: every domain class that's off."""
    import person_lookup as pl
    return sorted(d for cls, ds in pl.SOURCE_DOMAINS.items() if g.source(cls) == "off" for d in ds)


# ---------------------------------------------------------------------------
# Queries: the deeper gatherer
# ---------------------------------------------------------------------------

QUERY_FAMILIES = {
    # family: (min depth, source class it's for, template)
    "talks": ("standard", "talks", '{base} talk OR keynote OR conference'),
    "papers": ("standard", "papers", '{base} paper OR arxiv OR proceedings'),
    "repos": ("deep", "repos", '{handle_or_base} github'),
    "press": ("deep", "press", '{base} interview'),
}


def family_queries(g: Governor, base: str, handle: str) -> List[str]:
    out = []
    for fam, (min_depth, cls, tpl) in QUERY_FAMILIES.items():
        if DEPTHS.index(g.depth) < DEPTHS.index(min_depth) or g.source(cls) != "use":
            continue
        out.append(tpl.format(base=base, handle_or_base=f'"{handle}"' if handle else base))
    return out


# ---------------------------------------------------------------------------
# Lines: what's cut, what's dropped, what's exposed
# ---------------------------------------------------------------------------

# person_lookup._DENY kind -> the governor's strip category
_SENTENCE_CATEGORY = {"workplace": "employer", "school": "schools", "family": "family", "health": "health",
                      "money": "money", "age": "age", "posted": "posting_times"}
_FINER_THAN_CITY = re.compile(r"\b(?:street|avenue|zip|postcode|postal|neighbou?rhood|address|apartment|"
                              r"near(?:by)?|suburbs?|downtown)\b", re.I)


# ---------------------------------------------------------------------------
# The public-figure tier: the role, and only the role
# ---------------------------------------------------------------------------

_ROLE_STOP = frozenset("the of and for at a an in on to from with".split())
# Public statements and public record: what someone in a public role said or
# did in that role.
STATEMENT = re.compile(r"\b(?:said|says|announced|argued|argues|stated|testified|voted|votes|sponsored|signed|"
                       r"vetoed|proposed|pledged|campaigned|wrote in|told reporters|in a statement|"
                       r"op-ed|speech|press conference|ruled|opinion for the court)\b", re.I)


def role_terms(role: str) -> List[str]:
    """The words of a public role worth matching ("Mayor of Port Ellery" ->
    mayor, port, ellery). The first is the title."""
    return [w for w in re.findall(r"[a-z][a-z'-]{1,}", (role or "").lower()) if w not in _ROLE_STOP][:6]


def mentions_role(text: str, terms: List[str]) -> bool:
    """Names the title, or the whole of the rest of the role (the office or organisation)."""
    if not terms:
        return False
    low = (text or "").lower()
    has = lambda w: re.search(rf"\b{re.escape(w)}", low) is not None
    return has(terms[0]) or (len(terms) > 1 and all(has(w) for w in terms[1:]))


def sentence_denied(s: str, g: Governor, *, relax_employer: bool = False) -> Optional[str]:
    """Which governed-out kind this sentence is about, or None. relax_employer:
    a role sentence under the public-figure tier, where the employer strip
    doesn't apply (every other strip does)."""
    import person_lookup as pl
    s = pl._DENY_EXCEPTIONS.sub(" ", s)
    for kind, pattern in pl._DENY.items():
        if not pattern.search(s):
            continue
        if kind == "workplace" and relax_employer:
            continue
        if kind == "location":
            if g.location == "any":
                continue
            if g.location == "country" and pl._only_country(s):
                continue
            if g.location == "city" and not _FINER_THAN_CITY.search(s) and \
                    not any(p.search(s) for p in pl.STRIP_GROUPS["address"]):
                continue
            return kind
        if kind == "photo":
            if g.source("photos") == "use":
                continue
            return kind
        if g.strip(_SENTENCE_CATEGORY[kind]):
            return kind
    if g.strip("posting_times"):
        # When they're online ("up at 3am again"), even with no posting verb:
        # the opsec validator's own pattern, so the two can't disagree.
        from opsec import _OPSEC_ONLY
        if _OPSEC_ONLY["posting_times"].search(s):
            return "posted"
    return None


def strip_inline(text: str, g: Governor) -> str:
    """Cut the inline categories the governor strips (address, email, phone,
    dates; images unless photos are read). Links keep their words."""
    import person_lookup as pl
    groups = [c for c in ("address", "email", "phone") if g.strip(c)]
    if g.strip("posting_times"):
        groups.append("dates")
    if g.source("photos") != "use":
        groups.append("photos")
    return pl.strip_by(text, groups)


def exposures(sentence: str) -> List[str]:
    """What a raw sentence exposes, as the opsec validator's categories (for
    the mirror: categories, never the values)."""
    from opsec import check_line
    return sorted({f["category"] for f in check_line(sentence)} - {"depth", "old_content"})


def govern_lines(text: str, g: Governor, *, self_published: bool, max_lines: int,
                 work_only: Optional[bool] = None, role: Optional[List[str]] = None,
                 role_lines: Optional[set] = None) -> Tuple[List[str], Dict[str, int], Dict[str, int]]:
    """The sentences of `text` that pass the governor, cleaned. Returns
    (lines, dropped counts by kind, exposure counts by category).

    role: the public role's terms (role_terms), when the public-figure tier
    applies to this person. A sentence about the role (it names it, or it's a
    public statement on a page that names it) keeps its employer and title;
    every other strip still applies. Those lines are added to role_lines, so
    the caller can drop them if no reference source confirms the role."""
    import person_lookup as pl
    work_only = g.public_work_only if work_only is None else work_only
    role = role if (role and g.public_role_tier) else None
    role_page = bool(role) and mentions_role(text, role)
    kept: List[str] = []
    dropped: Dict[str, int] = {}
    exposed: Dict[str, int] = {}
    for raw in pl._sentences(text):
        for c in exposures(raw):
            exposed[c] = exposed.get(c, 0) + 1
        is_role = bool(role) and (mentions_role(raw, role) or (role_page and bool(STATEMENT.search(raw))))
        s = pl._AT_PLACE.sub("", raw) if (g.strip("employer") and not is_role
                                          and pl._ALLOW["occupation"].search(raw)) else raw
        kind = sentence_denied(s, g, relax_employer=is_role)
        if kind:
            dropped[kind] = dropped.get(kind, 0) + 1
            continue
        s = strip_inline(s, g)
        if len(s) < 8 or sentence_denied(s, g, relax_employer=is_role):
            continue
        if work_only and not (is_role or pl.allowed_kind(s) or (self_published and pl._FIRST_PERSON.search(s))):
            dropped["not_allowed"] = dropped.get("not_allowed", 0) + 1
            continue
        if s not in kept:
            kept.append(s)
            if is_role and role_lines is not None:
                role_lines.add(s)
        if len(kept) >= max_lines:
            break
    return kept, dropped, exposed


# ---------------------------------------------------------------------------
# Distilling: the toast and the mirror
# ---------------------------------------------------------------------------

_ASK = {
    "talks": "Ask what the room asked afterwards, or what they'd add to that talk now.",
    "papers": "Ask what surprised them while doing it, or where that line of work goes next.",
    "repos": "Ask what they'd build differently, or what the project needs help with.",
    "own_site": "Ask how it started and what they're making now.",
    "profiles": "Ask how it started and what they're making now.",
    "press": "Say where you read it ('I saw the interview where...'), then ask what they'd add.",
    "reference": "Ask about the work of the role, or something they've said in it; not the person behind it.",
    "interest": "Shared ground, if you share it: say what you know about it and ask what drew them in.",
}
_TOAST_ORDER = ("talks", "papers", "repos", "own_site", "profiles", "reference", "press")
MAX_TOAST = 3


def toast(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The smart things to say about someone's public work when you meet them:
    their talks, papers and projects first, then their own site, then what
    others wrote; an interest only when there's no work. Each point is a
    finding (cited) plus a way in."""
    import person_lookup as pl
    picks = []
    for f in findings:
        cls = f.get("source_class") or "press"
        kind = pl.allowed_kind(f["fact"])
        angle = "interest" if kind == "interest" else cls
        # Their work first (a talk, a paper, a thing they made), then the kind
        # of source, then their own words over others'.
        rank = (angle == "interest", not pl._ALLOW["work"].search(f["fact"]),
                _TOAST_ORDER.index(cls) if cls in _TOAST_ORDER else len(_TOAST_ORDER),
                f.get("source_kind") != "self-published")
        picks.append((rank, {"point": f["fact"], "angle": angle, "ask": _ASK.get(angle, _ASK["own_site"]),
                             "source": f["source"], "source_kind": f["source_kind"], "source_class": cls}))
    picks.sort(key=lambda p: p[0])
    out, seen = [], set()
    for _, p in picks:
        if p["point"] in seen:
            continue
        seen.add(p["point"])
        out.append(p)
    work = [p for p in out if p["angle"] != "interest"]
    return (work or out)[:MAX_TOAST]


MIRROR_ADVICE: Dict[str, Tuple[str, str]] = {
    "address": ("Someone could turn up at your door, or send things there.",
                "Take the street address off the page; a city or 'by appointment' does the job."),
    "phone": ("Spam, SIM-swap attempts, and a key into reverse-lookup sites.",
              "Swap it for a contact form or a forwarding number."),
    "email": ("Phishing that sounds like it knows you, and account-recovery attempts.",
              "Use a separate public address, or a contact form."),
    "dates": ("Exact dates let someone line your life up into a timeline.",
              "Round dates to the year, or drop them where they don't matter."),
    "posting_times": ("When you're online tells someone when you're home, awake, or away.",
                      "Schedule posts, or stop saying when you're usually on."),
    "location": ("A place finer than your country narrows down where to find you.",
                 "Say the region or country; drop the neighbourhood."),
    "employer": ("Your workplace is how a stranger finds you offline, or pressures you through work.",
                 "Leave the employer off public bios; describe the work, not the building."),
    "family": ("Names of family point at people who never chose to be public.",
               "Take their names off; 'my family' says enough."),
    "health": ("Health details can be used against you, and can't be unshared.",
               "Move them somewhere only people you choose can read."),
    "money": ("Money details invite scams and targeting.",
              "Take them down, or close the fundraiser page once it's done."),
    "age": ("Birthdays and ages are a standard identity-verification answer.",
            "Drop the year; keep the day only where you want greetings."),
    "schools": ("Schools are security-question answers and an old-classmate trail.",
                "Keep the field of study, drop the school and year."),
    "photos": ("Photos feed face search and show places you go.",
               "Check what's behind each photo; turn off location in images."),
    "brokers": ("A people-search listing hands your address and relatives to anyone who pays.",
                "File the site's opt-out (most have one), then check again in a few months."),
    "listed": ("A listing on a site like this collects details you didn't choose to publish.",
               "Use the site's removal or privacy settings, or ask them to take it down."),
}


def mirror(exposed_by_source: Dict[str, Dict[str, int]], noted: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """What's exposed, how it could be used, and a fix for each: categories and
    the sources they're on, never the values themselves."""
    by_cat: Dict[str, List[str]] = {}
    for src, cats in exposed_by_source.items():
        for c in cats:
            by_cat.setdefault(c, [])
            if src not in by_cat[c]:
                by_cat[c].append(src)
    out = []
    for c in sorted(by_cat):
        use, fix = MIRROR_ADVICE.get(c, MIRROR_ADVICE["listed"])
        out.append({"exposed": c, "where": by_cat[c], "how_it_could_be_used": use, "fix": fix})
    for cls in sorted(noted):
        use, fix = MIRROR_ADVICE["brokers" if cls == "data_brokers" else "listed"]
        out.append({"exposed": f"listed on {cls.replace('_', ' ')}", "where": sorted(set(noted[cls])),
                    "how_it_could_be_used": use, "fix": fix})
    return out


def shown_text(out: Dict[str, Any]) -> str:
    """Every value a lookup result shows, as one text, for the opsec validator."""
    parts = [f.get("fact", "") for f in out.get("findings") or []]
    parts += [t.get("point", "") for t in out.get("toast") or []]
    parts += [r.get("text", "") for r in out.get("raw") or []]
    # The mirror's entries are categories and fixed advice, never values, so
    # they aren't counted (its advice names categories on purpose).
    return "\n".join(p for p in parts if p)
