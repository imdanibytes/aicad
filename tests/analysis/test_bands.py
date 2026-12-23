"""How a value's band grows through analyses that read it, against every combination of the errors tried one by one: each of
a few formulas of one part has an error of its own, anywhere from -e to +e. A band holds the true range, or the value is
doubted: to the last digit where each formula says that it only rises with what it reads, else with a margin."""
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
    rises: tuple = ()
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
    "a peak near one end": ("sb", {"sa": ((), lambda: 1, 1.5), "sb": (("sa",), lambda a: 10 / (abs(a) + 1), 0)}, ()),  # #325
    "a peak at the edge": ("sb", {"sa": ((), lambda: 5.7, 6), "sb": (("sa",), lambda a: 1 / (a * a + 0.1), 0)}, ()),
    "six that only count together": ("sf", {  # #326
        "sa": ((), lambda: -1.9, 1.6), "sb": ((), lambda: 2.0, 1.7), "sc": ((), lambda: -0.3, 0.9),
        "sd": ((), lambda: -1.1, 1.8), "se": ((), lambda: 2.0, 1.9), "sg": ((), lambda: 4.9, 0.5),
        "sf": (tuple(f"s{n}" for n in "abcdeg"), lambda a, b, c, d, e, g: max(a + b - c - d - e, g), 0)}, ()),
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


TURNS = ("a dip", "a resonance", "a peak near one end")
STEEP = ("a peak at the edge",)
MANY = ("a sum of six", "a product of six", "six that only count together")
RISING = ("a sum", "the greater", "two errors in a loop where more means more", "a sum of six", "a product of six")


def solved(name, says: bool):
    what, formulas, loop = CASES[name]
    plugins = [Formula(f"toy.{n}", tuple(Coupled(r, why="the toy's loop") if r in loop else r for r in reads), (n,), f, e,
                       reads if says else ()) for n, (reads, f, e) in formulas.items()]
    with scratch(formulas):
        return run(schedule(plugins, wanted=[what]), Backbone({"part": [PART]}))[what], truth(formulas, what)


@pytest.mark.parametrize("name", CASES)
def test_a_band_holds_every_combination_of_errors(name):
    got, (low, high) = solved(name, says=False)
    doubt = "turns" if name in TURNS else "too fast" if name in STEEP else "too many" if name in MANY else None
    if doubt:
        assert doubt in got.doubts[PART]
        return
    below, above = low - got.bands[PART][0], got.bands[PART][1] - high
    assert not got.doubts and -2e-3 <= min(below, above) and max(below, above) <= 0.25 * (high - low)


@pytest.mark.parametrize("name", RISING)
def test_what_says_that_it_only_rises_is_bounded_by_its_ends(name):
    """However many errors there are."""
    got, bounds = solved(name, says=True)
    assert got.bands[PART] == pytest.approx(bounds, abs=2e-3) and not got.doubts
    assert not any("not proven" in str(a) for a in got.assumed)


def test_a_range_that_was_only_tried_says_so():
    got, _ = solved("a difference", says=False)
    assert "not proven" in str(got.assumed[-1])


@pytest.mark.parametrize("e", (0.3, 0.75, 1.5, 3))
def test_a_peak_is_held_to_a_hundredth_wherever_it_is_in_the_band(e):
    """`10 / (|x| + 1)` with its peak, 10, at every place across the band of x: steps show no more than that of a peak
    just inside the edge."""
    for at in range(-20, 21):
        formulas = {"sa": ((), lambda at=at: at / 20 * e, e), "sb": (("sa",), lambda a: 10 / (abs(a) + 1), 0)}
        with scratch(formulas):
            got = run(schedule([Formula(f"toy.{n}", reads, (n,), f, d) for n, (reads, f, d) in formulas.items()],
                               wanted=["sb"]), Backbone({"part": [PART]}))["sb"]
        assert got.doubts or got.bands[PART][1] >= 9.9, at
