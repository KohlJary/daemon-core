"""The "Dominant affect" label names a feeling that is raised, not one at its lowest.

dominant_dimension() picks the affect furthest from 0.5, so grief resting at
its baseline of 0.1 (0.4 away) beat everything else, and her FELT STATE said
"Dominant affect: grief" beside "No particular sense of loss" (audit,
2026-12-24). The label now names the affect raised furthest above its own
baseline, or "none" when none is raised.
"""
from types import SimpleNamespace

import pytest

from thymos.affect_vector import AffectVector
from thymos.felt_state import FeltStateSummarizer
from thymos.models import AffectState
from thymos.needs_register import NeedsRegister

BASELINE = dict(curiosity=0.6, determination=0.5, anxiety=0.2, satisfaction=0.5,
                frustration=0.2, tenderness=0.5, grief=0.1, playfulness=0.5,
                awe=0.3, fatigue=0.3)


def _felt(**levels):
    state = AffectState(**{**BASELINE, **levels})
    return FeltStateSummarizer().summarize(AffectVector(state), NeedsRegister())


def _prompt_lines(felt):
    return [felt.summary, f"**Dominant affect**: {felt.dominant_affect}"]


class TestDominantAffectLabel:
    def test_resting_state_names_nothing(self):
        assert _felt().dominant_affect == "none"

    def test_grief_at_its_lowest_is_not_dominant(self):
        felt = _felt(grief=0.0)
        assert felt.dominant_affect != "grief"
        assert felt.dominant_affect == "none"

    def test_raised_grief_is_dominant(self):
        assert _felt(grief=0.6).dominant_affect == "grief"

    def test_most_raised_above_its_own_baseline_wins(self):
        # curiosity 0.85 is +0.25 over 0.6; anxiety 0.5 is +0.3 over 0.2
        assert _felt(curiosity=0.85, anxiety=0.5).dominant_affect == "anxiety"

    def test_a_low_affect_does_not_hide_a_raised_one(self):
        # grief 0.0 is 0.5 from 0.5; tenderness 0.8 is 0.3 from 0.5
        assert _felt(grief=0.0, tenderness=0.8).dominant_affect == "tenderness"

    def test_affects_below_baseline_are_never_named(self):
        felt = _felt(curiosity=0.1, satisfaction=0.2, tenderness=0.1)
        assert felt.dominant_affect == "none"

    def test_summary_text_is_unchanged(self):
        # The summary still describes the most salient dimension, low or high.
        felt = _felt(grief=0.0)
        assert "No particular sense of loss." in felt.summary


def test_prompt_provenance_still_gets_a_label():
    felt = _felt(curiosity=0.9)
    assert isinstance(felt.dominant_affect, str) and felt.dominant_affect == "curiosity"
