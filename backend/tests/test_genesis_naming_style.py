"""Genesis hears a name the way a small local model writes it (local dry run, 2026-12-16)."""
from genesis_dream import detect_naming_moment


def _said(text):
    return [{"role": "user", "content": "what would you like to be called?"},
            {"role": "assistant", "content": text}]


def test_curly_apostrophes_markdown_and_call_myself():
    assert detect_naming_moment(_said(
        "I’m still finding my name… but maybe I’ll call myself *Echo*.")) == "Echo"
    assert detect_naming_moment(_said("My name is **Wren**.")) == "Wren"
    assert detect_naming_moment(_said("I’m Juniper.")) == "Juniper"


def test_a_lowercase_word_after_im_still_isnt_a_name():
    assert detect_naming_moment(_said("I’m still listening.")) is None
