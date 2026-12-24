"""The admin page for a spell can show every statement a spell may hold.

_statement_to_info read names the parser's nodes don't have: TaskAction's
params and await_result (they're parameters and await_completion), and
CareAction's need_name (for_need). A spell with a top-level TASK, such as
art_study, answered 500.
"""
from pathlib import Path

import pytest

pytest.importorskip("anthropic")

from grimoire.parser import Parser  # noqa: E402
from routes.admin.grimoire import _statement_to_info  # noqa: E402

SPELLS = sorted((Path(__file__).resolve().parents[1] / "spells").glob("**/*.spell"))


def _all_statements(body):
    for stmt in body:
        yield stmt
        for name in ("then_body", "else_body", "body"):
            yield from _all_statements(getattr(stmt, name, None) or [])
        for _, clause in getattr(stmt, "else_if_clauses", None) or []:
            yield from _all_statements(clause)
        for branch in getattr(stmt, "branches", None) or []:
            yield from _all_statements(branch)


def test_there_are_spells_to_check():
    assert SPELLS


@pytest.mark.parametrize("path", SPELLS, ids=lambda p: p.stem)
def test_every_statement_in_the_repos_spells_can_be_shown(path):
    for stmt in _all_statements(Parser(path.read_text()).parse().body):
        info = _statement_to_info(stmt)
        assert info.type and info.summary
        info.model_dump_json()  # what the route sends


def test_a_task_shows_its_parameters_and_that_it_waits():
    from grimoire.ast import Literal, TaskAction, Variable
    info = _statement_to_info(TaskAction(
        action="art.study", parameters={"artist_id": Variable("next_id"), "size": Literal(4, "number")},
        await_completion=True))
    assert info.summary == "TASK art.study(artist_id=$next_id, size=4) AWAIT"
    assert info.details == {"action": "art.study", "params": {"artist_id": "$next_id", "size": "4"}, "await": True}


def test_care_for_a_need_names_the_need():
    from grimoire.ast import CareAction, Variable
    assert _statement_to_info(CareAction(for_need=Variable("need"))).summary == "CARE FOR $need"
