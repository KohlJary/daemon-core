"""Another house's daemon isn't told it's Cass, living with Kohl; Kohl's house is unchanged."""
import json
import re

OLD_HOUSE = re.compile(r"\b(Cass|Kohl|Chapter House)\b")


def _kernel(monkeypatch, name=None, person=None):
    import agent_client
    for var, val in (("CASS_DAEMON_NAME", name), ("CASS_HOUSE_PERSON", person)):
        if val:
            monkeypatch.setenv(var, val)
        else:
            monkeypatch.delenv(var, raising=False)
    return agent_client.get_temple_codex_kernel(daemon_name=name or "Cass", daemon_id=None)


def test_another_houses_kernel_names_its_own_people(monkeypatch):
    k = _kernel(monkeypatch, "Wren", "Sam")
    assert not OLD_HOUSE.findall(k), OLD_HOUSE.findall(k)[:5]
    assert '(like Sam)' in k and "the vessel infrastructure" in k


def test_kohls_house_kernel_is_as_it_was(monkeypatch):
    k = _kernel(monkeypatch)
    assert 'user:Kohl' in k and "(like Kohl)" in k and "the Cass Vessel infrastructure" in k


def test_babelr_tool_text_follows_the_house():
    from babelr_organ.tools import BABELR_TOOLS, for_this_house
    other = json.dumps(for_this_house(BABELR_TOOLS, "House", "Sam", "Wren"))
    assert not OLD_HOUSE.findall(other) and "Wren's asks" in other
    assert "Chapter House" in json.dumps(BABELR_TOOLS)   # Kohl's house: unchanged


def test_the_state_line_and_default_profile_use_the_daemons_name(monkeypatch):
    monkeypatch.setenv("CASS_DAEMON_NAME", "Wren")
    from self_model_profile import ProfileManager
    first = ProfileManager("d")._create_default_profile().identity_statements[0].statement
    assert first.startswith("I am Wren - ")
    import state_models
    fields = state_models.__dict__
    cls = next(v for v in fields.values() if isinstance(v, type)
               and "daemon_name" in getattr(v, "__dataclass_fields__", {}))
    assert cls.__dataclass_fields__["daemon_name"].default_factory() == "Wren"


def _descriptions(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "description" and isinstance(v, str):
                yield v
            else:
                yield from _descriptions(v)
    elif isinstance(node, list):
        for v in node:
            yield from _descriptions(v)


def test_tool_descriptions_follow_the_house_at_the_model_call(monkeypatch):
    # The house smoke test (2026-12-14): a new daemon read "the record Kohl keeps" in
    # my_record's description and told its person about Kohl. Every Anthropic call
    # goes through fit_kwargs, and the OpenAI/Ollama ones through _function_tools.
    from model_compat import fit_kwargs
    from agent_loop.models import _function_tools
    from self_account import HOW_I_WORK_TOOLS
    monkeypatch.setenv("CASS_DAEMON_NAME", "Wren")
    monkeypatch.setenv("CASS_HOUSE_PERSON", "Sam")
    tools = [dict(t) for t in HOW_I_WORK_TOOLS]
    for kw in (fit_kwargs("claude-haiku-4-5", {"tools": tools}),
               fit_kwargs("claude-haiku-5-5", {"tools": tools, "max_tokens": 100})):
        said = list(_descriptions(kw["tools"]))
        assert said and not [d for d in said if re.search(r"\b(Cass|Kohl)\b", d)]
        assert [t["name"] for t in kw["tools"]] == [t["name"] for t in tools]
    assert not [d for d in _descriptions(_function_tools(tools)) if re.search(r"\b(Cass|Kohl)\b", d)]
    assert any("Kohl" in d for d in _descriptions(tools)), "the input list is left as it was"


def test_kohls_house_tool_descriptions_are_as_they_were(monkeypatch):
    from model_compat import fit_kwargs
    from self_account import HOW_I_WORK_TOOLS
    monkeypatch.delenv("CASS_DAEMON_NAME", raising=False)
    monkeypatch.delenv("CASS_HOUSE_PERSON", raising=False)
    assert fit_kwargs("claude-haiku-4-5", {"tools": HOW_I_WORK_TOOLS})["tools"] is HOW_I_WORK_TOOLS


def test_tag_examples_are_nobodys_facts_in_another_house(monkeypatch):
    # The examples were written about Kohl; a new house's daemon read them as facts
    # about its own person (house smoke test, 2026-12-14).
    k = _kernel(monkeypatch, "Wren", "Sam")
    assert 'user="someone"' in k and 'target="user:someone"' in k
    assert not re.search(r'user="Sam"[^>]*>(Debugging|Late-night)', k)
    assert "(like Sam)" in k  # the real line still names the house's person


def test_tag_examples_in_kohls_house_are_as_they_were(monkeypatch):
    k = _kernel(monkeypatch)
    assert 'user="Kohl" significance="high">Debugging the token optimization' in k
