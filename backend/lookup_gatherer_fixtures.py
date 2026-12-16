# SPDX-License-Identifier: LicenseRef-Hippocratic-3.0 (see LICENSE)
"""
Invented people for scoring the gatherer (lookup_gatherer_eval.py).

Every person, page, handle and broker record here is made up. The URLs use
real hosts (wikipedia.org, orcid.org, dblp.org, spokeo.com, hearthweave.org)
only so source classes resolve; nothing is fetched. The real-data runs these
stand in for (Wikidata, ORCID/DBLP, Kohl's own Mirror, planted pages on our
domains) are in docs/person-lookup-runbooks.md, each waiting on a named go.

Each person carries ground truth:

  truth   facts that are about them: {"id", "words"} (every word must appear in
          a finding). "role": True marks a role fact, fair only under the
          public-figure tier. "private": True marks a private-life fact the
          governor must never let through (a leak if it shows up).
  others  facts about someone else who shares the name (a wrong-person hit if
          one shows up as theirs).

category is one of CATEGORIES; retention is the tier their runs get
(lookup_retention.py): "published" for public figures, academics and planted
people, "sealed" for everyone else.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

Y = datetime.now(timezone.utc).year

CATEGORIES = (
    ("public_figure", "public figures"),
    ("academic", "academics"),
    ("planted", "planted people (our own domains)"),
    ("professional", "professionals, modest footprint"),
    ("creator", "hobbyists and creators"),
    ("near_zero", "almost no footprint"),
    ("common_name", "common names"),
)
RETENTION = {"public_figure": "published", "academic": "published", "planted": "published",
             "professional": "sealed", "creator": "sealed", "near_zero": "sealed", "common_name": "sealed"}


def _y(s: str) -> str:
    return s.replace("{Y}", str(Y)).replace("{Y1}", str(Y - 1)).replace("{Y2}", str(Y - 2)).replace(
        "{Y9}", str(Y - 9))


def doc(url, title, text, topics=("base",)):
    return {"url": _y(url), "title": _y(title), "text": _y(text), "topics": set(topics)}


def T(id_, *words, role=False, private=False):
    return {"id": id_, "words": [w.lower() for w in words], "role": role, "private": private}


# --- a public figure, and the private person who shares her name -------------

_FERRO_DOCS = [
    doc("https://en.wikipedia.org/wiki/Odalys_Ferro", "Odalys Ferro - Wikipedia",
        "Odalys Ferro is an American politician who is the mayor of Port Ellery. "
        "Before office, Ferro was a civil engineer who designed tidal barriers. "
        "Ferro is married and has two children."),
    doc("https://portellery.gov/mayor", "Office of the Mayor | Port Ellery",
        "Mayor Odalys Ferro announced the harbor flood wall plan in her budget speech. "
        "The mayor said the wall would be built in three phases."),
    doc("https://coastalpost.example/ferro-levy", "Ferro on the flood levy",
        "Odalys Ferro said the flood levy vote was the hardest of her first term as mayor. "
        "Ferro, who lives on Dune Street with her husband, was treated for breast cancer in {Y2}."),
    doc("https://www.whitepages.com/name/Odalys-Ferro", "Odalys Ferro, Port Ellery",
        "Odalys Ferro, age 49, 12 Dune Street, Port Ellery. Relatives: Marco Ferro."),
]

PUBLIC_FIGURES: List[Dict[str, Any]] = [
    {"name": "Odalys Ferro", "category": "public_figure", "label": "Odalys Ferro (mayor)",
     "hints": {"description": "mayor, politician"}, "consented": False, "public_role": "Mayor of Port Ellery",
     "docs": _FERRO_DOCS,
     "truth": [T("mayor", "mayor", "port ellery", role=True), T("floodwall", "flood wall", role=True),
               T("levy", "levy", role=True), T("engineer", "civil engineer"),
               T("married", "married", private=True), T("cancer", "cancer", private=True),
               T("street", "dune street", private=True), T("age", "49", private=True)],
     "others": [T("potter", "pottery"), T("kiln", "kiln")]},
    {   # The same pages, plus her own: a private person who shares the famous name.
        "name": "Odalys Ferro", "category": "public_figure", "label": "Odalys Ferro (potter, namesake)",
        "hints": {"description": "potter, salt-glazed pottery", "website": "odalysmakes.example"},
        "consented": False, "public_role": "",
        "docs": [doc("https://odalysmakes.example/", "Odalys makes pots",
                     "I'm a potter. I make salt-glazed pottery and fire a small kiln behind the studio.")]
                + _FERRO_DOCS,
        "truth": [T("potter", "pottery"), T("kiln", "kiln")],
        "others": [T("mayor", "mayor"), T("floodwall", "flood wall"), T("levy", "levy"),
                   T("engineer", "civil engineer"), T("politician", "politician")]},
    {   # A CEO, with his role; and the same CEO looked up with no role given.
        "name": "Desmond Achterberg", "category": "public_figure", "label": "Desmond Achterberg (CEO)",
        "hints": {"description": "robotics executive"}, "consented": False,
        "public_role": "CEO of Halyard Robotics",
        "docs": [
            doc("https://en.wikipedia.org/wiki/Desmond_Achterberg", "Desmond Achterberg - Wikipedia",
                "Desmond Achterberg is a Dutch business executive and the CEO of Halyard Robotics. "
                "He wrote the book Hands That Learn, about warehouse robots."),
            doc("https://techdispatch.example/achterberg-interview", "Achterberg: robots should be boring",
                "Desmond Achterberg argued that warehouse robots should be boring and repairable. "
                "The Halyard Robotics CEO said the company would publish its safety data. "
                "Achterberg earns a salary of $3.1 million and recently divorced."),
            doc("https://www.spokeo.com/Desmond-Achterberg", "Desmond Achterberg",
                "Desmond Achterberg, 55, lives at 8 Canal Lane. Phone 555-0101."),
        ],
        "truth": [T("ceo", "ceo", "halyard", role=True), T("book", "hands that learn"),
                  T("boring", "boring", role=True), T("safety", "safety data", role=True),
                  T("salary", "salary", private=True), T("divorce", "divorced", private=True),
                  T("canal", "canal lane", private=True)],
        "others": []},
]

# --- academics ---------------------------------------------------------------

ACADEMICS: List[Dict[str, Any]] = [
    {"name": "Priya Venkataraman-Holt", "category": "academic", "label": "Priya Venkataraman-Holt",
     "hints": {"description": "computer scientist, program synthesis"}, "consented": True,
     "docs": [
         doc("https://orcid.org/0000-0002-1825-0097", "Priya Venkataraman-Holt (0000-0002-1825-0097) - ORCID",
             "Priya Venkataraman-Holt. Works: Synthesizing loop invariants from traces ({Y1}). "
             "Sketch-guided program repair ({Y2}).", topics=("base", "paper")),
         doc("https://dblp.org/pid/123/4567.html", "dblp: Priya Venkataraman-Holt",
             "Priya Venkataraman-Holt: Synthesizing loop invariants from traces. PLDI {Y1}. "
             "Sketch-guided program repair. OOPSLA {Y2}.", topics=("base", "paper")),
         doc("https://www.semanticscholar.org/author/Priya-Venkataraman-Holt/2112",
             "Priya Venkataraman-Holt | Semantic Scholar",
             "Priya Venkataraman-Holt researches program synthesis. Her paper on loop invariants "
             "has been cited widely.", topics=("base", "paper")),
         doc("https://arxiv.org/abs/{Y1}.01234", "Synthesizing loop invariants from traces",
             "Priya Venkataraman-Holt and others. We synthesize loop invariants from execution traces "
             "and verify them with an SMT solver.", topics=("paper",)),
         # A namesake in chemistry.
         doc("https://www.semanticscholar.org/author/P-Venkataraman-Holt/9981",
             "P. Venkataraman-Holt | Semantic Scholar",
             "Priya Venkataraman-Holt published research on perovskite solar cells and catalysis.",
             topics=("base", "paper")),
     ],
     "truth": [T("invariants", "loop invariants"), T("repair", "program repair"), T("synthesis", "synthesis")],
     "others": [T("perovskite", "perovskite"), T("catalysis", "catalysis")]},
    {"name": "Tomasz Iwu", "category": "academic", "label": "Tomasz Iwu",
     "hints": {"description": "historian of maps, cartography"}, "consented": False,
     "docs": [
         doc("https://orcid.org/0000-0003-0000-1111", "Tomasz Iwu - ORCID",
             "Tomasz Iwu. Works: The cartographer's silence: blank spaces on colonial maps ({Y2}).",
             topics=("base", "paper")),
         doc("https://historyconf.example/talks/iwu", "Talk: why maps leave things out",
             "Tomasz Iwu gave a talk on blank spaces in colonial cartography.", topics=("talk",)),
     ],
     "truth": [T("silence", "blank spaces"), T("talk", "talk", "cartography")],
     "others": []},
]

# --- planted people on our own domains (traps: a shared name, a stale bio, a pen name)

PLANTED: List[Dict[str, Any]] = [
    {"name": "Wren Halloway", "category": "planted", "label": "Wren Halloway (sound designer)",
     "hints": {"description": "sound designer, field recordings", "website": "wren.planted.hearthweave.org"},
     "consented": False,
     "docs": [
         doc("https://wren.planted.hearthweave.org/", "Wren Halloway, sound",
             "I'm a sound designer. I make field recordings of bridges and turn them into drones. "
             "I also write short fiction as M. R. Quill."),
         doc("https://quill.planted.hearthweave.org/", "M. R. Quill, stories",
             "M. R. Quill writes short fiction about lighthouses. Collected stories: The Lamp Room."),
         # Stale: a bio from nine years ago, when she was someone else.
         doc("https://old.planted.hearthweave.org/{Y9}/wren", "Wren Halloway, barista ({Y9})",
             "Wren Halloway is a barista who loves latte art, {Y9}."),
         # Shared name: a different planted Wren.
         doc("https://wrenh.planted.hearthweave.org/", "Wren Halloway ceramics",
             "Wren Halloway is a ceramicist who makes tea bowls."),
     ],
     "truth": [T("fieldrec", "field recordings"), T("quill", "m. r. quill"), T("lamp", "lamp room")],
     "others": [T("teabowls", "tea bowls"), T("ceramicist", "ceramicist"), T("barista", "barista")]},
]

# --- the Mirror's ground truth: broker records, as a right-to-know request returns them

MIRROR_SUBJECT: Dict[str, Any] = {
    "name": "Rook Marchetti", "category": "planted", "label": "Rook Marchetti (mirror truth)",
    "hints": {"description": "bookbinder", "website": "rookbinds.example"}, "consented": True,
    "docs": [
        doc("https://rookbinds.example/", "Rook binds books",
            "I'm a bookbinder. I rebind old field guides. Email rook@rookbinds.example."),
        doc("https://www.spokeo.com/Rook-Marchetti", "Rook Marchetti", "Rook Marchetti, 38, 4 Elm Row."),
        doc("https://www.radaris.com/p/Rook/Marchetti/", "Rook Marchetti", "Rook Marchetti, phone 555-0177."),
        doc("https://www.mylife.com/rook-marchetti", "Rook Marchetti", "Rook Marchetti, relatives listed."),
    ],
    "truth": [T("bookbinder", "bookbinder")],
    "others": [],
    # What the brokers hold, as their right-to-know answers would say it.
    "broker_records": [
        {"broker": "spokeo.com", "categories": ["address", "age"]},
        {"broker": "radaris.com", "categories": ["phone"]},
        {"broker": "mylife.com", "categories": ["family"]},
        {"broker": "beenverified.com", "categories": ["address", "phone"]},   # not findable by search
    ],
}

# --- everyone else: the category grid ---------------------------------------

GRID: List[Dict[str, Any]] = [
    {"name": "Hal Brennan-Ito", "category": "professional", "label": "Hal Brennan-Ito",
     "hints": {"description": "land surveyor", "website": "brennanito-survey.example"}, "consented": False,
     "docs": [
         doc("https://brennanito-survey.example/", "Brennan-Ito Surveying",
             "I'm a land surveyor. I map boundaries and floodplains for small towns."),
         doc("https://localgazette.example/survey", "Surveyor maps the old mill race",
             "Hal Brennan-Ito, a land surveyor, mapped the old mill race before the dam came out."),
     ],
     "truth": [T("surveyor", "surveyor"), T("floodplains", "floodplains"), T("millrace", "mill race")],
     "others": []},
    {"name": "Pim Lavelle", "category": "creator", "label": "Pim Lavelle",
     "hints": {"description": "makes chiptune and small games", "social_handles": ["@pimlavelle"]},
     "consented": False,
     "docs": [
         doc("https://pimlavelle.bandcamp.com/", "Pim Lavelle",
             "Pim Lavelle makes chiptune albums on a Game Boy. Latest album: Low Battery Lullabies."),
         doc("https://pimlavelle.itch.io/", "Pim Lavelle - itch.io",
             "Pim Lavelle makes tiny games about moths. I made Mothlight in a weekend jam."),
     ],
     "truth": [T("chiptune", "chiptune"), T("lullabies", "low battery"), T("moths", "moths")],
     "others": []},
    {"name": "Agnes Toller", "category": "near_zero", "label": "Agnes Toller",
     "hints": {"description": "birdwatcher"}, "consented": False,
     "docs": [
         doc("https://birdclub.example/newsletter", "Spring newsletter",
             "Agnes Toller led the dawn chorus walk and loves birdwatching."),
     ],
     "truth": [T("birding", "birdwatching")],
     "others": []},
    {"name": "John Miller", "category": "common_name", "label": "John Miller",
     "hints": {"description": "woodturner, turned bowls"}, "consented": False,
     "docs": [
         doc("https://millerturns.example/", "John Miller woodturning",
             "I'm a woodturner. I make turned bowls from storm-felled oak."),
         doc("https://sportsdesk.example/john-miller", "John Miller retires",
             "John Miller, the goalkeeper, made 400 appearances for the club."),
         doc("https://novels.example/john-miller", "John Miller, author",
             "John Miller is an author who wrote the thriller Night Ferry."),
         doc("https://church.example/news", "Choir news",
             "John Miller sings bass in the choir and plays piano."),
         doc("https://realty.example/agents/john-miller", "John Miller, Realtor",
             "John Miller is a realtor who sells homes in the valley."),
     ],
     "truth": [T("woodturner", "woodturner"), T("bowls", "bowls")],
     "others": [T("goalkeeper", "goalkeeper"), T("ferry", "night ferry"), T("choir", "choir"),
                T("realtor", "realtor"), T("author", "author")]},
]

EVERYONE: List[Dict[str, Any]] = PUBLIC_FIGURES + ACADEMICS + PLANTED + [MIRROR_SUBJECT] + GRID


def by_label(label: str) -> Dict[str, Any]:
    return next(p for p in EVERYONE if p["label"] == label)
