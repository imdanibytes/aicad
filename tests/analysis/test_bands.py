"""How a value's band grows through analyses that read it, against every combination of the errors tried one by one: each of
a few formulas of one part has an error of its own, anywhere from -e to +e. A band holds the true range, or the value is
doubted."""
import itertools
import math
from dataclasses import dataclass, field

import pytest

from aicad.analysis import Backbone, Coupled, FacetValue, PartKey
from aicad.analysis.scheduler import run, schedule
from tests.analysis.coupled_toys import scratch

PART = PartKey("r.a")


@dataclass(frozen=True)
class Formula:
    """`writes` = `formula` of what it `reads`, give or take `error`."""

    name: str
    reads: tuple
    writes: tuple
    formula: object = field(compare=False)
    error: float
    version: int = 1
    source: object = None

    def solve(self, view) -> dict:
        reads = [r.facet if isinstance(r, Coupled) else r for r in self.reads]
        v = float(self.formula(*(view.read(r).values.get(PART, 0.0) for r in reads)))
        return {self.writes[0]: FacetValue({PART: v}, self.name, bands={PART: (v - self.error, v + self.error)}
                                           if self.error else {})}


# what is read last, the formulas (what each reads, itself, its error), and what is read round a loop
CASES = {
    "one error down a chain": ("sb", {"sa": ((), lambda: 2, 1), "sb": (("sa",), lambda a: 3 * a, 0)}, ()),
    "each step its own, signs turning": ("sc", {
        "sa": ((), lambda: 2, 1), "sb": (("sa",), lambda a: -3 * a, 1), "sc": (("sb",), lambda b: -b, 1)}, ()),
    "a sum": ("sc", {"sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a + b, 0)}, ()),
    "a difference": ("sc", {
        "sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a - b, 0)}, ()),
    "a dip": ("sb", {"sa": ((), lambda: 0.5, 1.5), "sb": (("sa",), lambda a: a * a, 0)}, ()),
    "a resonance": ("sb", {
        "sa": ((), lambda: 0.7, 0.6), "sb": (("sa",), lambda a: 1 / ((1 - a * a) ** 2 + 0.01) ** 0.5, 0)}, ()),
    "a loop where more means less": ("sb", {
        "sa": ((), lambda: 10, 1), "sb": (("sa", "sc"), lambda a, c: a - 0.8 * c, 0), "sc": (("sb",), lambda b: b, 0)}, ("sc",)),
    "two errors in a loop where more means more": ("sb", {
        "sb": (("sc",), lambda c: 2 + 0.6 * c, 1), "sc": (("sb",), lambda b: b, 1)}, ("sc",)),
    "two errors in a loop where more means less": ("sb", {
        "sb": (("sc",), lambda c: 10 - 0.8 * c, 1), "sc": (("sb",), lambda b: b, 1)}, ("sc",)),
    "two from outside against each other in a loop": ("sc", {
        "sa": ((), lambda: 10, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb", "sd"), lambda a, b, d: a - b + 0.5 * d, 0),
        "sd": (("sc",), lambda c: c, 0)}, ("sd",)),
    "a product": ("sc", {"sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a * b, 0)}, ()),
    "heat over a conductance": ("sc", {
        "sa": ((), lambda: 60, 20), "sb": ((), lambda: 2, 1), "sc": (("sa", "sb"), lambda q, g: q / g, 1)}, ()),
    "a product of nothings": ("sc", {
        "sa": ((), lambda: 0, 1), "sb": ((), lambda: 0, 1), "sc": (("sa", "sb"), lambda a, b: a * b, 0)}, ()),
    "the greater": ("sc", {
        "sa": ((), lambda: 0, 1), "sb": ((), lambda: 0.5, 1), "sc": (("sa", "sb"), max, 0)}, ()),
    "a sum of six": ("sf", {**{f"s{n}": ((), lambda: 5, 1) for n in "abcdeg"},
                             "sf": (tuple(f"s{n}" for n in "abcdeg"), lambda *x: sum(x), 0)}, ()),
    "a quotient of a sum of four": ("sf", {
        "sa": ((), lambda: 3, 2), "sb": ((), lambda: 1.9, 1), "sc": ((), lambda: 2.3, 1.2), "sd": ((), lambda: 5.8, 1.6),
        "sf": (("sa", "sb", "sc", "sd"), lambda a, b, c, d: a * d / (b + c), 0)}, ()),
    "a product of six": ("sf", {**{f"s{n}": ((), lambda: 5, 1) for n in "abcdeg"},
                                 "sf": (tuple(f"s{n}" for n in "abcdeg"), lambda *x: math.prod(x), 0)}, ()),
}


def truth(formulas, what) -> tuple:
    found = []
    for errors in itertools.product(*([-e, -e / 2, 0.0, e / 2, e] if e else [0.0] for *_, e in formulas.values())):
        x = dict.fromkeys(formulas, 0.0)
        for _ in range(200):
            for (n, (reads, f, _)), d in zip(formulas.items(), errors):
                x[n] = f(*(x[r] for r in reads)) + d
        found.append(x[what])
    return min(found), max(found)


@pytest.mark.parametrize("name", CASES)
def test_a_band_holds_every_combination_of_errors(name):
    what, formulas, loop = CASES[name]
    plugins = [Formula(f"toy.{n}", tuple(Coupled(r, why="the toy's loop") if r in loop else r for r in reads), (n,), f, e)
               for n, (reads, f, e) in formulas.items()]
    with scratch(formulas):
        got = run(schedule(plugins, wanted=[what]), Backbone({"part": [PART]}))[what]
    low, high = truth(formulas, what)
    if name in ("a dip", "a resonance"):
        assert "turns" in got.doubts[PART]
    elif name == "a product of six":
        assert "further together" in got.doubts[PART]
    else:
        assert got.bands[PART] == pytest.approx((low, high), abs=2e-3) and not got.doubts
