from __future__ import annotations
import numpy as np
from dataclasses import dataclass, field
from fuzzy.membership import FuzzySet


class LinguisticVariable:
    def __init__(
        self,
        name: str,
        universe_min: float,
        universe_max: float,
        resolution: int = 501,
    ):
        self.name = name
        self.universe_min = float(universe_min)
        self.universe_max = float(universe_max)
        self.resolution = resolution
        self.universe = np.linspace(
            self.universe_min, self.universe_max, self.resolution
        )
        self.fuzzy_sets: dict[str, FuzzySet] = {}
        self.sets = self.fuzzy_sets  # alias ώστε να λειτουργούν και τα δύο ονόματα

    def add(self, fuzzy_set: FuzzySet) -> "LinguisticVariable":
        self.fuzzy_sets[fuzzy_set.name] = fuzzy_set
        return self

    def fuzzify(self, value: float) -> dict[str, float]:
        return {
            term: float(fset.membership(value))
            for term, fset in self.fuzzy_sets.items()
        }

    def __getitem__(self, term: str) -> FuzzySet:
        return self.fuzzy_sets[term]


@dataclass
class Rule:
    antecedent: list[tuple[str, str]]
    consequent: str
    operator: str = "AND"
    weight: float = 1.0
    label: str = ""

    def firing_strength(self, fuzzified: dict[str, dict[str, float]]) -> float:

        if not self.antecedent:
            return 0.0

        degrees: list[float] = []
        for var_name, term_name in self.antecedent:
            print(
                f"  Looking up fuzzified[{var_name!r}][{term_name!r}] = {fuzzified.get(var_name, {}).get(term_name, 'NOT FOUND')}"
            )
            deg = fuzzified.get(var_name, {}).get(term_name, 0.0)
            degrees.append(deg)

        if self.operator.upper() == "AND":
            base_strength = min(degrees)
        elif self.operator.upper() == "OR":
            base_strength = max(degrees)
        else:
            raise ValueError(f"Unsupported operator: {self.operator}")

        return float(base_strength * self.weight)

    def as_text(self) -> str:
        parts = f" {self.operator} ".join(f"{v} = {t}" for v, t in self.antecedent)
        return f"IF {parts} THEN output = {self.consequent}"


@dataclass
class InferenceResult:
    crisp_value: float
    fuzzified: dict[str, dict[str, float]]
    fired_rules: list[tuple[Rule, float]] = field(default_factory=list)
    aggregated_output: np.ndarray | None = None

    def top_rules(self, n: int = 3) -> list[tuple[Rule, float]]:
        return sorted(self.fired_rules, key=lambda pair: pair[1], reverse=True)[:n]


class MamdaniEngine:
    def __init__(
        self,
        inputs: list[LinguisticVariable],
        output: LinguisticVariable,
        rules: list[Rule],
    ):
        self.inputs = {v.name: v for v in inputs}
        self.output = output
        self.rules = rules
        self._validate()

    def _validate(self) -> None:
        for i, rule in enumerate(self.rules):
            antecedents = getattr(rule, "antecedents", getattr(rule, "antecedent", []))
            for var_name, term_name in antecedents:
                if var_name not in self.inputs:
                    raise ValueError(
                        f"Rule {i}: Input variable '{var_name}' not found."
                    )
                var_dict = self.inputs[var_name].fuzzy_sets
                if term_name not in var_dict:
                    raise ValueError(
                        f"Rule {i}: Term '{term_name}' not found in variable '{var_name}'. "
                        f"Available terms: {list(var_dict.keys())}"
                    )

            out_dict = self.output.fuzzy_sets
            consequent_name = getattr(rule, "consequent", "")
            if consequent_name not in out_dict:
                raise ValueError(
                    f"Rule {i}: Consequent term '{consequent_name}' not found in output variable '{self.output.name}'. "
                    f"Available terms: {list(out_dict.keys())}"
                )

    def infer(self, values: dict[str, float]) -> InferenceResult:

        fuzzified: dict[str, dict[str, float]] = {}
        for var_name, var in self.inputs.items():
            val = values.get(var_name, var.universe_min)
            fuzzified[var_name] = var.fuzzify(val)

        aggregated = np.zeros_like(self.output.universe)
        fired_rules: list[tuple[Rule, float]] = []

        for rule in self.rules:
            strength = rule.firing_strength(fuzzified)
            if strength > 0:
                fired_rules.append((rule, strength))
                consequent_set = self.output[rule.consequent]
                consequent_curve = consequent_set.membership(self.output.universe)
                clipped = np.minimum(consequent_curve, strength)
                aggregated = np.maximum(aggregated, clipped)

        crisp_val = self._defuzzify(aggregated)

        return InferenceResult(
            crisp_value=crisp_val,
            fuzzified=fuzzified,
            fired_rules=fired_rules,
            aggregated_output=aggregated,
        )

    def _defuzzify(self, aggregated: np.ndarray) -> float:
        sum_mu = np.sum(aggregated)
        if sum_mu == 0.0:
            return (self.output.universe_min + self.output.universe_max) / 2.0

        x_vals = self.output.universe
        cog = np.sum(x_vals * aggregated) / sum_mu
        return float(cog)
