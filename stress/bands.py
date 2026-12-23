"""Uncertainty ranges against sums done by hand, on the redesign branch. A small kit of this file's own writes four facets
of a part, each a formula of the others with an error of its own that can be anywhere from -e to +e. The true range is found
by trying every combination of errors on a fine grid (`truth`), and the value aicad reads must hold it, or be doubted.

    python stress/bands.py          # in the redesign's environment"""
import itertools
import sys
import traceback
from dataclasses import dataclass
from typing import ClassVar

from situations import Slab, rows

from aicad import Assembly, build, limit
from aicad.analysis.entity_keys import PartKey
from aicad.analysis.facets import Facet
from aicad.analysis.kits import Solver
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.kit import Kit, registered

NAMES = ("sa", "sb", "sc", "sd")
FORMULAS: dict = {}  # name -> (what it reads, the formula of those, its error)


@dataclass(frozen=True)
class Formula:
    path: str
    source: str | None = None
    version: ClassVar[int] = 1
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        me = self.writes[0]
        reads, f, e = FORMULAS[me]
        k = PartKey(self.path)
        v = float(f(*(view.read(r).values.get(k, 0.0) for r in reads)))
        return {me: FacetValue({k: v}, self.name, bands={k: (v - e, v + e)} if e else {})}


def kit(formulas, loop=()):
    FORMULAS.clear()
    FORMULAS.update(formulas)
    solvers = []
    for n, (reads, _, _) in formulas.items():
        cls = type(f"Formula_{n}", (Formula,), {
            "name": f"stress.{n}", "writes": (n,),
            "reads": tuple(Coupled(r, why="the test's loop") if r in loop else r for r in reads)})
        globals()[f"make_{n}"] = lambda tree, cls=cls: cls(next(p.path for p in tree.parts if isinstance(p, Slab)))
        solvers.append(Solver(None, f"{__name__}:make_{n}", writes=(n,), reads=tuple(reads), level="heavy"))
    return Kit(name="stressbands", module=__name__, summary="formulas with errors",
               facets=tuple(Facet(n, ("part",), "1", tol=1e-6, means="a test's number") for n in formulas),
               solvers=tuple(solvers))


def truth(formulas, what, steps=9):
    """(low, high) of `what` over every combination of the errors, each tried at `steps` places; a loop by substitution."""
    names, found = list(formulas), []
    for errors in itertools.product(*([e * (2 * i / (steps - 1) - 1) for i in range(steps)] if e else [0.0]
                                      for _, _, e in formulas.values())):
        x = dict.fromkeys(names, 0.0)
        for _ in range(400 if any(x in r for r, _, _ in formulas.values() for x in names[names.index(next(k for k in names if formulas[k][0] == r)):]) else 1):
            for n, d in zip(names, errors):
                reads, f, _ = formulas[n]
                x[n] = f(*(x[r] for r in reads)) + d
        found.append(x[what])
    return min(found), max(found)


CASES = {  # name -> (formulas, what is read, what is read round a loop)
    "one error down a chain": ({"sa": ((), lambda: 2, 1), "sb": (("sa",), lambda a: 3 * a, 0)}, "sb", ()),
    "a chain, each step with its own error": (
        {"sa": ((), lambda: 2, 1), "sb": (("sa",), lambda a: -3 * a, 1), "sc": (("sb",), lambda b: -b, 1)}, "sc", ()),
    "one error by two paths that cancel": (
        {"sa": ((), lambda: 2, 1), "sb": (("sa",), lambda a: 10 - a, 0), "sc": (("sa", "sb"), lambda a, b: a + b, 0)}, "sc", ()),
    "a sum of two errors": (
        {"sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a + b, 0)}, "sc", ()),
    "a difference of two errors": (
        {"sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a - b, 0)}, "sc", ()),
    "a dip off the middle": ({"sa": ((), lambda: 0.5, 1.5), "sb": (("sa",), lambda a: a * a, 0)}, "sb", ()),
    "a peak near one end of the band": ({"sa": ((), lambda: 1, 1.5), "sb": (("sa",), lambda a: 10 / (abs(a) + 1), 0)}, "sb", ()),
    "a peak off the middle, as at a resonance": (
        {"sa": ((), lambda: 0.7, 0.6), "sb": (("sa",), lambda a: 1 / ((1 - a * a) ** 2 + 0.01) ** 0.5, 0)}, "sb", ()),
    "a loop where more means less": (
        {"sa": ((), lambda: 10, 1), "sb": (("sa", "sc"), lambda a, c: a - 0.8 * c, 0), "sc": (("sb",), lambda b: b, 0)}, "sb", ("sc",)),
    "a loop where more means less, its error inside": (
        {"sb": (("sc",), lambda c: 10 - 0.8 * c, 1), "sc": (("sb",), lambda b: b, 0)}, "sb", ("sc",)),
    "two errors inside one loop, more means more": (
        {"sb": (("sc",), lambda c: 2 + 0.6 * c, 1), "sc": (("sb",), lambda b: b, 1)}, "sb", ("sc",)),
    "two errors inside one loop, more means less": (
        {"sb": (("sc",), lambda c: 10 - 0.8 * c, 1), "sc": (("sb",), lambda b: b, 1)}, "sb", ("sc",)),
    "two errors from outside against each other in a loop": (
        {"sa": ((), lambda: 10, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb", "sd"), lambda a, b, d: a - b + 0.5 * d, 0),
         "sd": (("sc",), lambda c: c, 0)}, "sc", ("sd",)),
    "a product, as of a voltage and a current": (
        {"sa": ((), lambda: 5, 1), "sb": ((), lambda: 3, 1), "sc": (("sa", "sb"), lambda a, b: a * b, 0)}, "sc", ()),
    "a quotient, as of heat over a conductance": (
        {"sa": ((), lambda: 60, 20), "sb": ((), lambda: 2, 1), "sc": (("sa", "sb"), lambda a, b: a / b, 0)}, "sc", ()),
    "two errors that matter only together": (
        {"sa": ((), lambda: 0, 1), "sb": ((), lambda: 0, 1), "sc": (("sa", "sb"), lambda a, b: a * b, 0)}, "sc", ()),
    "the greater of two": (
        {"sa": ((), lambda: 0, 1), "sb": ((), lambda: 0.5, 1), "sc": (("sa", "sb"), lambda a, b: max(a, b), 0)}, "sc", ()),
    "a step that only both together cross": (
        {"sa": ((), lambda: 1, 1), "sb": ((), lambda: 1, 1), "sc": (("sa", "sb"), lambda a, b: 10.0 * (a + b > 3.5), 0)}, "sc", ()),
}


def read(formulas, what, loop, low, high):
    """(passes and says nothing, message) of a limit that `what` stays within `low` and `high`: a range that crosses its
    limit passes with a `limit-band` warning, which counts as said."""
    class Held(Assembly):
        def build(self):
            self.slab = Slab()
            limit(self.slab, what, at_least=low, at_most=high)
    with registered(kit(formulas, loop)):
        result = build(Held(), level="heavy")
    row = next(r for n, r in rows(result).items() if what in n)
    return row.status == "pass" and "crosses the limit" not in row.message, row.message


def main():
    wrong = 0
    for name, (formulas, what, loop) in CASES.items():
        if len(sys.argv) > 1 and sys.argv[1] not in name:
            continue
        low, high = truth(formulas, what)
        slack, wide = 0.02 * (high - low) + 1e-3, 0.5 * (high - low) + 0.01
        try:
            sound, said = read(formulas, what, loop, low - wide, high + wide)
            under, said_low = read(formulas, what, loop, low + slack, None)
            over, said_high = read(formulas, what, loop, None, high - slack)
        except Exception:  # noqa: BLE001 - shown
            wrong += 1
            print("RAISED  ", name, traceback.format_exc()[-900:])
            continue
        varies = high - low > 1e-6
        bad = [w for w, p in (("passes in silence a limit it can fall under", under), ("passes in silence a limit it can go over", over)) if p and varies]
        wrong += bool(bad)
        print("WRONG   " if bad else "holds   " if sound else "careful ", f"{name}: truly {low:.3f} to {high:.3f};", "; ".join(bad))
        print("         ", said[:230])
    print(f"{wrong} wrong")


if __name__ == "__main__":
    sys.exit(main())
