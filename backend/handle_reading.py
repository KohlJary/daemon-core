"""
Reading someone from a handle (Kohl, 2026-12-15: "going from a twitter
handle: same concept. She can go 'I read your tumblr, I really like X Y and Z'").

A handle they gave her, or one linked from their own bio or site, is
self-published: their posts are their work, so the single-post filter lifts
for that account, and only that one. read_handle takes the account's feed and
returns what she reads for: what they make, argue, love and joke about, as
"cares about" lines and openers.

The rules, in code:

* Provenance first. "given" (they gave it to her) or "linked_from_own" (the
  handle appears on their own bio or site, which is checked). Anything else
  is refused before a post is looked at.
* Only that account. A reblog, a reply by someone else, anything whose author
  isn't the handle is never read.
* The deep-scroll rule. She reads the recent stretch (RECENT_DAYS) and their
  pinned or best-known posts (if they're no older than PINNED_MAX_DAYS), at
  most MAX_POSTS, newest first. Older posts are skipped on their date alone:
  their text is never loaded (FeedPost.text is the only way in, and the test
  counts calls). "Bringing up a post from 2014 is the creepy tell even when
  it's public."
* Knowing isn't saying (the Boca architecture: it knows, so the bit moves to
  Reno). What they posted themselves about health, grief, relationships,
  family or money becomes a handle-with-care topic (person_card.CARE_NOTE):
  never an opener, never quoted, used only so she doesn't step on it. The
  post is used for nothing else. Third-party material about those things is
  never read (above).
* Location below the country and posting times stay out either way: a
  sentence that says where they are or when they're online is dropped.

The fetch is outside this module (a feed API or RSS; network, not built in
this run): read_handle takes FeedPost objects, whose text loads on demand.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

RECENT_DAYS = 90
PINNED_MAX_DAYS = 2 * 365
MAX_POSTS = 30
MAX_CARES = 3
GIST_CHARS = 90

GRIEF = re.compile(r"\b(?:lost (?:my|our)|losing (?:my|our)|grief|grieving|griev\w*|mourning|miss (?:him|her|them) "
                   r"so much|rest in peace|rip\b|passed away|passed on|died|funeral|memorial)\b", re.I)
RELATIONSHIP = re.compile(r"\b(?:break-?up|broke up|my ex\b|divorc\w*|dating|heartbr\w*|my (?:boyfriend|girlfriend|"
                          r"partner|wife|husband))\b", re.I)
MAKES = re.compile(r"\b(?:i|we)\s+(?:just\s+|finally\s+)?(?:made|finished|drew|painted|printed|carved|knit|wrote|"
                   r"recorded|released|built|shipped|published|cut|glazed|sewed|composed)\b|"
                   r"\b(?:new|latest|finished|wip)\s+(?:piece|print|painting|drawing|zine|song|track|album|game|"
                   r"comic|linocut|sketch|sculpture|quilt|post|essay|chapter)\b", re.I)
ARGUES = re.compile(r"\b(?:i think|i'd argue|i argue|hot take|unpopular opinion|is wrong|are wrong|is overrated|"
                    r"is underrated|should(?:n't)?|the problem with|the case for|the case against|nobody talks about|"
                    r"actually)\b", re.I)
JOKES = re.compile(r"\b(?:lol|lmao|joke|jokes|shitpost|bit\b|😂|🤣)", re.I)


@dataclass
class FeedPost:
    """One post as a feed lists it. The text loads only through text()."""
    url: str
    author: str
    posted_at: datetime
    pinned: bool = False
    best_known: bool = False
    loader: Callable[[], str] = field(default=lambda: "", repr=False)
    reads: List[str] = field(default_factory=list, repr=False)

    def text(self) -> str:
        self.reads.append(self.url)
        return self.loader() or ""


def _norm(h: str) -> str:
    import person_lookup as pl
    return pl._norm_handle(h).split("/")[-1].lstrip("@")


def _platform(handle: str, platform: str) -> str:
    if platform:
        return platform
    h = handle.lower()
    for name in ("tumblr", "bsky", "mastodon", "instagram", "twitter", "x.com", "threads"):
        if name in h:
            return {"bsky": "Bluesky", "x.com": "X"}.get(name, name)
    return "posts"


_SWAP = [(r"\bI'm\b", "you're"), (r"\bI’m\b", "you're"), (r"\bI've\b", "you've"), (r"\bI\b", "you"),
         (r"\bmy\b", "your"), (r"\bMy\b", "Your"), (r"\bme\b", "you"), (r"\bmine\b", "yours"),
         (r"\bwe\b", "you"), (r"\bour\b", "your")]


def gist(sentence: str) -> str:
    """Their line, turned to "you" and cut short: a gist, not a quote."""
    s = sentence.strip().rstrip(".!?")
    for a, b in _SWAP:
        s = re.sub(a, b, s)
    s = re.sub(r"https?://\S+|#\w+|@\w[\w.]*", "", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;:-")
    return s if len(s) <= GIST_CHARS else s[:GIST_CHARS].rsplit(" ", 1)[0] + "..."


def care_topic(text: str) -> Optional[str]:
    """Which handle-with-care topic a post is about, or None."""
    import person_lookup as pl
    if GRIEF.search(text):
        return "grief"
    if RELATIONSHIP.search(text):
        return "relationships"
    s = pl._DENY_EXCEPTIONS.sub(" ", text)
    for kind, topic in (("health", "health"), ("family", "family"), ("money", "money")):
        if pl._DENY[kind].search(s):
            return topic
    return None


def _kind(sentence: str) -> Optional[str]:
    import person_lookup as pl
    if MAKES.search(sentence):
        return "makes"
    if ARGUES.search(sentence):
        return "argues"
    if JOKES.search(sentence):
        return "jokes"
    if pl._ALLOW["interest"].search(sentence) or pl._ALLOW["work"].search(sentence):
        return "loves"
    return None


def _where_or_when(sentence: str) -> bool:
    """A place finer than the country, or when they're online or posting."""
    from lookup_governor import PUBLIC_PRESETS, DEFAULT_PRESET, sentence_denied
    return sentence_denied(sentence, PUBLIC_PRESETS[DEFAULT_PRESET]) in ("location", "posted")


def read_handle(handle: str, posts: List[FeedPost], *, provenance: str, own_pages_text: str = "",
                platform: str = "", now: Optional[datetime] = None, recent_days: int = RECENT_DAYS,
                max_posts: int = MAX_POSTS) -> Dict[str, Any]:
    """Read one account they published themselves. Returns cares_about,
    openers, handle_with_care_topics, and what was read and skipped (URLs
    and counts; never the text of anything skipped)."""
    me = _norm(handle)
    if provenance == "linked_from_own":
        if not me or not re.search(rf"(?<![\w.]){re.escape(me)}(?![\w])", (own_pages_text or "").lower()):
            return {"success": False, "error": (
                f"@{me} isn't linked from their own bio or site, so it isn't theirs to read as their work. "
                "Nothing was read.")}
    elif provenance != "given":
        return {"success": False, "error": (
            "A handle is read as their work only when they gave it to you or it's linked from their own bio "
            "or site. Nothing was read.")}
    now = now or datetime.now(timezone.utc)
    recent_from = now - timedelta(days=recent_days)
    pinned_from = now - timedelta(days=PINNED_MAX_DAYS)
    skipped = {"other_accounts": 0, "older_than_the_recent_stretch": 0, "over_the_cap": 0}
    window: List[FeedPost] = []
    for p in posts:
        if _norm(p.author) != me:
            skipped["other_accounts"] += 1
            continue
        if p.posted_at >= recent_from or ((p.pinned or p.best_known) and p.posted_at >= pinned_from):
            window.append(p)
        else:
            skipped["older_than_the_recent_stretch"] += 1
    window.sort(key=lambda p: (not (p.pinned or p.best_known), -p.posted_at.timestamp()))
    if len(window) > max_posts:
        skipped["over_the_cap"] = len(window) - max_posts
        window = window[:max_posts]

    import person_lookup as pl
    read: List[str] = []
    care: List[str] = []
    found: Dict[str, List[Dict[str, Any]]] = {"makes": [], "argues": [], "loves": [], "jokes": []}
    dropped_where_when = 0
    for p in window:
        text = p.text()
        read.append(p.url)
        topic = care_topic(text)
        if topic:
            # Knowing isn't saying: a topic and a fixed note, nothing from the post.
            if topic not in care:
                care.append(topic)
            continue
        for s in pl._sentences(text):
            if _where_or_when(s):
                dropped_where_when += 1
                continue
            k = _kind(s)
            if k:
                found[k].append({"what": gist(s), "kind": k, "source": p.url})
                break
    cares = []
    for k in ("makes", "argues", "loves", "jokes"):
        for item in found[k]:
            if len(cares) < MAX_CARES and all(item["what"] != c["what"] for c in cares):
                cares.append(item)
    where = _platform(handle, platform)
    openers: List[str] = []
    likes = [c["what"] for c in cares if c["kind"] in ("makes", "loves", "jokes")]
    argued = [c for c in cares if c["kind"] == "argues"]
    if likes:
        openers.append(f"I read your {where}, and I really like " + _and([_object(x) for x in likes[:3]]) + ".")
    for a in argued[:1]:
        openers.append(f"I read your {where}: {a['what']}. I want to push on that a little.")
    return {"success": True, "account": me, "platform": where, "read": read, "skipped": skipped,
            "dropped_where_or_when": dropped_where_when, "cares_about": cares, "openers": openers,
            "handle_with_care_topics": care}


def _object(g: str) -> str:
    """'you finished a linocut of moths' -> 'the linocut of moths you finished', roughly; else 'that <gist>'."""
    m = re.match(r"you (?:just |finally )?(\w+) (?:a|an|the|this|my|your) (.+)$", g, re.I)
    if m:
        return f"the {m.group(2)} you {m.group(1)}"
    return f"that {g}"


def _and(xs: List[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
