"""Reading someone's "let the house get to know you" answer on Babelr: a refusal is
reported as not permitted, not as not answered.

POST /users/lookup isn't open to agent tokens on Babelr (403 "Token scope does
not allow this"), and babelr_answer logged that as "unreadable ... treated as
not answered". Someone she's met on Babelr can be found by the id the organ
already keeps, without that call."""
import pytest

import person_lookup as pl


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(f"{status}: {message}")
        self.status = status


class Client:
    def __init__(self, answer=None, lookup_error=None, people=None):
        self.answer = answer
        self.lookup_error = lookup_error
        self.calls = []

    def _req(self, method, path, body=None):
        self.calls.append((method, path))
        if path == "/users/lookup":
            if self.lookup_error:
                raise self.lookup_error
            return {"id": "u-wren"}
        if path.endswith("/get-to-know"):
            return {"on": self.answer}
        raise AssertionError(path)


class Organ:
    def __init__(self, client, people):
        self.client = client
        self.state = type("S", (), {"data": {"people": people}})()


def wire(monkeypatch, client, people):
    import babelr_organ.organ as organ_mod
    monkeypatch.setattr(organ_mod, "get_babelr_organ", lambda: Organ(client, people))


def test_someone_she_has_met_is_read_without_the_lookup_call(monkeypatch):
    client = Client(answer=False, lookup_error=Refused(403, "Token scope does not allow this"))
    wire(monkeypatch, client, {"wren": "u-wren"})
    answer, known = pl.babelr_answer("wren")
    assert (answer, known) == (False, True)
    assert ("POST", "/users/lookup") not in client.calls


def test_a_403_is_reported_as_not_permitted(monkeypatch, caplog):
    client = Client(lookup_error=Refused(403, "Token scope does not allow this"))
    wire(monkeypatch, client, {})
    with caplog.at_level("INFO"):
        answer, known = pl.babelr_answer("wren")
    assert answer is None and known is False
    text = " ".join(r.getMessage() for r in caplog.records)
    assert "not permitted" in text
    assert "treated as not answered" not in text
    assert pl.babelr_answer_status("wren") == "not permitted"


def test_an_unanswered_person_is_still_not_answered(monkeypatch):
    client = Client(answer=None)
    wire(monkeypatch, client, {"wren": "u-wren"})
    assert pl.babelr_answer("wren") == (None, True)
    assert pl.babelr_answer_status("wren") == "not answered"


def test_another_failure_is_still_unreadable(monkeypatch):
    client = Client(lookup_error=Refused(500, "boom"))
    wire(monkeypatch, client, {})
    assert pl.babelr_answer("wren") == (None, False)
    assert pl.babelr_answer_status("wren") == "unreadable"
