"""opinion_consistency_score was a fixed 0.85 in both snapshot writers and shown to the daemon as
"Consistency score: 85%" (outside audit, 2026-12-24). Nothing measures it, so it's absent."""
import inspect

import pytest


@pytest.mark.unit
def test_no_writer_hardcodes_a_consistency_score():
    import self_model, self_model_snapshot
    for mod in (self_model, self_model_snapshot):
        src = inspect.getsource(mod)
        assert "opinion_consistency_score = 0.85" not in src
        assert "opinion_consistency_score = None" in src


@pytest.mark.unit
def test_comparison_handles_an_unmeasured_score():
    from self_model_snapshot import CognitiveSnapshot
    assert inspect.signature(CognitiveSnapshot.__init__).parameters["opinion_consistency_score"].default is None
