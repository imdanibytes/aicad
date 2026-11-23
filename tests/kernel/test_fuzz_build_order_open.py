"""Fuzz GitHub #48's invariant: a stack of pegged plates, each held under the next by a peg in its hole, its plates
dealt at random to the assembly and two sub-assemblies (so their parts interleave up the stack), has a build order,
and the one found is valid: every plate goes on once, next to those already on (the only way it goes on along a
clear path: a plate leaves up off the plate under it, or down off the one over it), and the order verifies
(`states.verify`, each step's way swept). `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, build_order, mm
from aicad.kernel.build_order import orders_of

T = 5.0  # mm: each plate's thickness


class _Plate(Part):
    """A 30 x 30 x 5 plate (x -10..20) with an 8 x 8 hole at x `HOLE`, and a 6 x 6 x 3 peg on its top at the other
    place (x 10 - `HOLE`), in the next plate's hole: a plate leaves only up, once the plates over it are off, or
    down, once those under it are."""

    HOLE = 0.0

    def build(self):
        h = self.HOLE
        self.left = Box((h + 6) * mm, 30 * mm, T * mm).at((h - 14) / 2 * mm, 0 * mm, 0 * mm)
        self.front = Box(8 * mm, 11 * mm, T * mm).at(h * mm, 9.5 * mm, 0 * mm)
        self.right = Box((16 - h) * mm, 30 * mm, T * mm).at((h + 24) / 2 * mm, 0 * mm, 0 * mm)
        self.back = Box(8 * mm, 11 * mm, T * mm).at(h * mm, -9.5 * mm, 0 * mm)
        self.peg = Box(6 * mm, 6 * mm, 3 * mm).at((10 - h) * mm, 0 * mm, T * mm)


class Even(_Plate):
    HOLE = 0.0


class Odd(_Plate):
    HOLE = 10.0


def _stack(owners):
    """An assembly of len(owners) plates, plate i at z = i * T, owned by the assembly (0) or sub-assembly a (1) or
    b (2)."""

    def plate(i):
        return (Even if i % 2 == 0 else Odd)().at(0 * mm, 0 * mm, i * T * mm)

    def sub(label):
        mine = [i for i, o in enumerate(owners) if o == label]

        class Sub(Assembly):
            def build(self):
                for i in mine:
                    setattr(self, f"p{i}", plate(i))

        return Sub if mine else None

    subs = {1: sub(1), 2: sub(2)}

    class Stack(Assembly):
        def build(self):
            for i, o in enumerate(owners):
                if o == 0:
                    setattr(self, f"p{i}", plate(i))
            if subs[1] is not None:
                self.a = subs[1]()
            if subs[2] is not None:
                self.b = subs[2]()

        def checks(self):
            yield build_order(self)

    return Stack


def _index(name: str) -> list:
    """The plates a step's name stands for: `p3`, `a.p3` one; `a` (a sub-assembly fitted whole) its own."""
    return [int(name.rsplit(".", 1)[-1][1:])] if name.rsplit(".", 1)[-1].startswith("p") else []


@given(st.lists(st.integers(0, 2), min_size=3, max_size=5))
def test_an_interleaved_stack_goes_on_next_to_what_is_on(owners):
    r = build(_stack(owners)(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    assert c.passed, c.message
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    assert plan.verified
    whole = {n: [int(k[1:]) for k in r.built.children[n].children] for n in ("a", "b") if n in r.built.children}
    seen = []
    for s in plan.steps:
        here = []
        for n in (s.part, *s.companions):
            here += whole.get(n, _index(n))
        assert here, s
        seen += here
        assert max(seen) - min(seen) + 1 == len(set(seen)) == len(seen), \
            (owners, [(s.part, s.companions) for s in plan.steps])
    assert sorted(seen) == list(range(len(owners))), (owners, seen)
