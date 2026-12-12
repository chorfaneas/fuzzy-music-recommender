import numpy as np
import pytest

from fuzzy.engine import LinguisticVariable, MamdaniEngine, Rule
from fuzzy.membership import FuzzySet, trapezoidal, triangular


class TestMembershipFunctions:
    def test_triangular_peak_and_edges(self):
        assert triangular(0.5, 0.0, 0.5, 1.0) == pytest.approx(1.0)
        assert triangular(0.0, 0.0, 0.5, 1.0) == pytest.approx(0.0)
        assert triangular(1.0, 0.0, 0.5, 1.0) == pytest.approx(0.0)

    def test_triangular_slopes(self):
        assert triangular(0.25, 0.0, 0.5, 1.0) == pytest.approx(0.5)
        assert triangular(0.75, 0.0, 0.5, 1.0) == pytest.approx(0.5)

    def test_triangular_outside_support_is_zero(self):
        assert triangular(-1.0, 0.0, 0.5, 1.0) == pytest.approx(0.0)
        assert triangular(2.0, 0.0, 0.5, 1.0) == pytest.approx(0.0)

    def test_triangular_left_shoulder(self):
        # a == b: everything at or below the peak has membership 1
        assert triangular(0.0, 0.0, 0.0, 0.5) == pytest.approx(1.0)
        assert triangular(0.25, 0.0, 0.0, 0.5) == pytest.approx(0.5)

    def test_triangular_accepts_arrays(self):
        result = triangular(np.array([0.0, 0.5, 1.0]), 0.0, 0.5, 1.0)
        assert np.allclose(result, [0.0, 1.0, 0.0])

    def test_trapezoidal_plateau(self):
        assert trapezoidal(0.5, 0.2, 0.4, 0.6, 0.8) == pytest.approx(1.0)
        assert trapezoidal(0.3, 0.2, 0.4, 0.6, 0.8) == pytest.approx(0.5)
        assert trapezoidal(0.7, 0.2, 0.4, 0.6, 0.8) == pytest.approx(0.5)
        assert trapezoidal(0.1, 0.2, 0.4, 0.6, 0.8) == pytest.approx(0.0)

    def test_trapezoidal_shoulder(self):
        # "Low" set: flat 1 from the start, then falling
        low = FuzzySet("Low", "trapmf", [0.0, 0.0, 0.15, 0.40])
        assert low.membership(0.0) == pytest.approx(1.0)
        assert low.membership(0.15) == pytest.approx(1.0)
        assert low.membership(0.40) == pytest.approx(0.0)


@pytest.fixture
def engine():
    """Two inputs, one output, three rules: the worked example."""
    content = LinguisticVariable("content", 0.0, 1.0)
    content.add(FuzzySet("Low", "trapmf", [0.0, 0.0, 0.15, 0.40]))
    content.add(FuzzySet("Medium", "trimf", [0.25, 0.50, 0.75]))
    content.add(FuzzySet("High", "trapmf", [0.60, 0.85, 1.0, 1.0]))

    social = LinguisticVariable("social", 0.0, 1.0)
    social.add(FuzzySet("Weak", "trapmf", [0.0, 0.0, 0.15, 0.40]))
    social.add(FuzzySet("Medium", "trimf", [0.25, 0.50, 0.75]))
    social.add(FuzzySet("Strong", "trapmf", [0.60, 0.85, 1.0, 1.0]))

    out = LinguisticVariable("recommendation", 0.0, 100.0)
    out.add(FuzzySet("Low", "trimf", [12.0, 30.0, 48.0]))
    out.add(FuzzySet("Medium", "trimf", [35.0, 50.0, 65.0]))
    out.add(FuzzySet("High", "trimf", [52.0, 70.0, 88.0]))
    out.add(FuzzySet("VeryHigh", "trapmf", [78.0, 92.0, 100.0, 100.0]))

    rules = [
        Rule([("content", "Low"), ("social", "Weak")], "Low"),
        Rule([("content", "Low"), ("social", "Medium")], "Low"),
        Rule([("content", "Low"), ("social", "Strong")], "Medium"),
        Rule([("content", "Medium"), ("social", "Weak")], "Low"),
        Rule([("content", "Medium"), ("social", "Medium")], "Medium"),
        Rule([("content", "Medium"), ("social", "Strong")], "High"),
        Rule([("content", "High"), ("social", "Weak")], "Medium"),
        Rule([("content", "High"), ("social", "Medium")], "High"),
        Rule([("content", "High"), ("social", "Strong")], "VeryHigh"),
    ]
    return MamdaniEngine([content, social], out, rules)


class TestInference:
    def test_fuzzification(self, engine):
        degrees = engine.inputs["content"].fuzzify(0.70)
        assert degrees["Low"] == pytest.approx(0.0)
        assert degrees["Medium"] == pytest.approx(0.2)
        assert degrees["High"] == pytest.approx(0.4)

    def test_firing_strength_uses_min_for_and(self, engine):
        fuzzified = {
            "content": engine.inputs["content"].fuzzify(0.70),
            "social": engine.inputs["social"].fuzzify(0.55),
        }
        # High(0.4) AND Medium(0.8) -> 0.4 (Βρίσκεται στον κανόνα 7)
        assert engine.rules[7].firing_strength(fuzzified) == pytest.approx(0.4)

        # Low(0.0) AND Weak(...) -> 0.0 (Χρησιμοποιούμε έναν κανόνα με Low, π.χ. τον 0)
        assert engine.rules[0].firing_strength(fuzzified) == pytest.approx(0.0)

    def test_worked_example(self, engine):
        """The example computed by hand: should land in the high sixties."""
        result = engine.infer({"content": 0.70, "social": 0.55})
        assert 62.0 < result.crisp_value < 68.0

    def test_strong_inputs_give_high_output(self, engine):
        result = engine.infer({"content": 0.95, "social": 0.95})
        assert result.crisp_value > 85.0

    def test_weak_inputs_give_low_output(self, engine):
        result = engine.infer({"content": 0.05, "social": 0.05})
        assert result.crisp_value < 35.0

    def test_monotonic_in_content(self, engine):
        """More content similarity must never lower the score."""
        scores = [
            engine.infer({"content": c, "social": 0.5}).crisp_value
            for c in [0.1, 0.3, 0.5, 0.7, 0.9]
        ]
        assert scores == sorted(scores)

    def test_no_rule_fires_returns_universe_midpoint(self, engine):
        """Defuzzifying an empty aggregate must not divide by zero."""
        value = engine._defuzzify(np.zeros_like(engine.output.universe))
        assert value == pytest.approx(50.0)

    def test_fired_rules_are_recorded(self, engine):
        result = engine.infer({"content": 0.70, "social": 0.55})
        assert len(result.fired_rules) >= 2
        top_rule, strength = result.top_rules(1)[0]
        assert strength == pytest.approx(0.4)


class TestValidation:
    def test_unknown_variable_raises(self, engine):
        content = engine.inputs["content"]
        social = engine.inputs["social"]
        bad = [Rule([("nonexistent", "High")], "High")]
        with pytest.raises(ValueError):
            MamdaniEngine([content, social], engine.output, bad)

    def test_unknown_term_raises(self, engine):
        content = engine.inputs["content"]
        social = engine.inputs["social"]
        bad = [Rule([("content", "Enormous")], "High")]
        with pytest.raises(ValueError):
            MamdaniEngine([content, social], engine.output, bad)
