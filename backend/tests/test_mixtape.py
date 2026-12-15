"""Mixtape sessions (mixtape_turn.py): the guardrails live in the tools. Synthetic
people and a fake organ only; nothing reads a real daemon's data."""
import asyncio
from types import SimpleNamespace

import pytest

import mixtape_turn as M
import person_lookup as pl
from agent_loop.spec import session_spec


class FakeClient:
    def __init__(self, answers):
        self.answers = answers

    def _req(self, method, path, body=None):
        uid = path.split("/")[2]
        return {"on": self.answers.get(uid)}


class FakeOrgan:
    enabled = True

    def __init__(self, answers):
        self.state = SimpleNamespace(data={"people": {"wren": "u-wren", "juniper": "u-jun",
                                                      "moss": "u-moss", "cass": "u-me"}})
        self.me = {"username": "cass"}
        self.client = FakeClient(answers)
        self.sent = []

    def dm(self, person, content, **kw):
        self.sent.append((person, content))
        return {"success": True}


class FakeWeb:
    def __init__(self):
        self.queries, self.excluded = [], None

    async def web_search(self, query, num_results=6, exclude_domains=None, **kw):
        self.queries.append(query)
        self.excluded = exclude_domains
        return {"results": [{"url": "https://craft.example.org/sashiko", "title": "Sashiko", "snippet": "stitches"},
                            {"url": "https://www.spokeo.com/x", "title": "x", "snippet": "people search"}]}

    async def fetch_url(self, url, extract_mode="article"):
        return {"success": True, "title": "Sashiko", "content": "Running stitch patterns."}


class FakeDex:
    def __init__(self):
        self.notes = []

    def find_entities(self, q, limit=3):
        return []

    def create_entity(self, kind, name):
        return "e1"

    def add_attribute(self, eid, kind, value, **kw):
        self.notes.append((eid, value, kw.get("source_type")))


@pytest.fixture(autouse=True)
def lists(monkeypatch):
    monkeypatch.setattr(pl, "babelr_keep_off", lambda: ["moss"])
    monkeypatch.setattr(pl, "declined", lambda: [])


@pytest.fixture
def session(tmp_path):
    organ = FakeOrgan({"u-wren": True, "u-jun": None, "u-moss": True})
    s = M.Session(organ=organ, research=FakeWeb(), dex=FakeDex(), data_dir=tmp_path)
    return s, organ


def test_only_people_met_here_who_said_yes(session):
    s, _ = session
    assert [p["person"] for p in s.people({})["people"]] == ["wren"]   # juniper unanswered, moss keep_off
    assert "haven't met" in M.why_not("stranger", s.organ)
    assert "hasn't said yes" in M.why_not("juniper", s.organ)
    assert "asked not to be kept" in M.why_not("moss", s.organ)


def test_learn_searches_the_interest_never_the_person(session):
    s, _ = session
    out = asyncio.run(s.learn({"person": "wren", "query": "wren sashiko"}))
    assert "names someone" in out["error"] and s.research.queries == []
    out = asyncio.run(s.learn({"person": "wren", "query": "juniper's garden"}))
    assert "names someone" in out["error"]
    out = asyncio.run(s.learn({"person": "wren", "query": "sashiko stitch patterns"}))
    assert [r["url"] for r in out["results"]] == ["https://craft.example.org/sashiko"]   # broker dropped
    assert "spokeo.com" in s.research.excluded
    assert asyncio.run(s.learn({"person": "wren", "read": "https://elsewhere.example/x"}))["error"]
    assert asyncio.run(s.learn({"person": "wren", "read": "https://craft.example.org/sashiko"}))["text"]


def test_nobody_without_a_yes_gets_researched_kept_or_sent(session):
    s, organ = session
    assert asyncio.run(s.learn({"person": "juniper", "query": "gardening"}))["error"]
    assert s.keep({"person": "juniper", "note": "likes gardens"})["error"]
    assert s.offer({"person": "juniper", "message": "hi"})["error"]
    assert organ.sent == [] and s.dex.notes == []


def test_offer_goes_only_to_them_and_once(session, tmp_path):
    s, organ = session
    assert s.offer({"person": "wren", "message": "You mentioned sashiko, so I learned about it..."})["sent"]
    assert s.offer({"person": "wren", "message": "again"})["error"]
    assert organ.sent == [("wren", "You mentioned sashiko, so I learned about it...")]
    assert (tmp_path / "offered.jsonl").exists()
    assert s.keep({"person": "wren", "note": "loves sashiko"})["kept"]
    assert s.dex.notes == [("e1", "loves sashiko", "mixtape")]


def test_a_no_in_settings_stops_it(session):
    s, organ = session
    organ.client.answers["u-wren"] = False
    assert "said no" in s.offer({"person": "wren", "message": "hi"})["error"] and organ.sent == []


def test_the_session_is_closed_to_every_other_way_out():
    names = session_spec("mixtape").tool_names()
    assert {"mixtape_people", "mixtape_learn", "mixtape_keep", "mixtape_offer"} <= set(names)
    for out in ("babelr_dm", "babelr_post", "say", "use_tool", "find_tools", "web_search", "fetch_url"):
        assert out not in names


def test_off_by_default(levers):
    with levers():
        assert M.available() is False
