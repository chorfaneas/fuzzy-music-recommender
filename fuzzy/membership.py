from __future__ import annotations
import numpy as np


def triangular(x, a: float, b: float, c: float):
    x_arr = np.asarray(x, dtype=float)

    if a == b:
        left = 1.0
    else:
        left = (x_arr - a) / (b - a)

    if b == c:
        right = 1.0
    else:
        right = (c - x_arr) / (c - b)

    mu = np.minimum(left, right)
    mu = np.clip(mu, 0.0, 1.0)

    return float(mu) if np.isscalar(x) else mu


def trapezoidal(x, a: float, b: float, c: float, d: float):
    x_arr = np.asarray(x, dtype=float)

    if a == b:
        left = 1.0
    else:
        left = (x_arr - a) / (b - a)

    if c == d:
        right = 1.0
    else:
        right = (d - x_arr) / (d - c)

    mu = np.minimum(left, right)
    mu = np.clip(mu, 0.0, 1.0)

    return float(mu) if np.isscalar(x) else mu


class FuzzySet:
    KINDS = {"trimf": triangular, "trapmf": trapezoidal}

    def __init__(self, name: str, kind: str, params: list[float]):
        if kind not in self.KINDS:
            raise ValueError(
                f"Invalid kind '{kind}'. Must be one of {list(self.KINDS.keys())}."
            )

        expected_len = 3 if kind == "trimf" else 4
        if len(params) != expected_len:
            raise ValueError(
                f"Invalid number of parameters for '{kind}'. Expected {expected_len}, got {len(params)}."
            )

        self.name = name
        self.kind = kind
        self.params = [float(p) for p in params]
        self._func = self.KINDS[kind]

    def membership(self, x):
        return self._func(x, *self.params)

    def __repr__(self) -> str:
        return f"FuzzySet(name='{self.name}', kind='{self.kind}', params={self.params})"
