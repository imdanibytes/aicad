"""Fuzz plan rev 2 item 2's invariants: `riders_on` reads every ride below a host, transitively, and none above it;
`kits.frame_in` composes nested `.at()` placements as the build places the parts; `build_order_md`'s runs of like
steps keep every step once, in order, each run's steps like each other and no two runs that could join. `ci` profile
in the suite; `--hypothesis-profile=fuzz` for more."""

import math

from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, deg, mm
from aicad.core.part import riders_on
from aicad.kernel import fab_export


class Bit(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)


# each part i > 0 rides on one before it, or on none (-1): a forest of rides
forests = st.integers(2, 7).flatmap(lambda n: st.tuples(*(st.integers(-1, i - 1) for i in range(n))))


@given(forests)
def test_riders_on_is_every_ride_below_a_host(parents):
    class Rides(Assembly):
        def build(self):
            for i in range(len(parents)):
                setattr(self, f"p{i}", Bit().at(i * 10 * mm, 0 * mm, 0 * mm))
            for i, up in enumerate(parents):
                if up >= 0:
                    self.ride(getattr(self, f"p{i}"), on=getattr(self, f"p{up}"))

    a = build(Rides()).built.part
    for h in range(len(parents)):
        below, todo = set(), [h]
        while todo:
            x = todo.pop()
            for i, up in enumerate(parents):
                if up == x and i not in below:
                    below.add(i)
                    todo.append(i)
        got = riders_on((getattr(a, f"p{h}"),))
        assert {int(p.name[1:]) for p in got} == below
        assert len(got) == len(below)


coords = st.floats(-200, 200, allow_nan=False)
turns = st.sampled_from([0, 30, 90, 135, 180, 270])


@given(coords, coords, coords, turns, coords, coords, coords, turns)
def test_frame_in_composes_the_placements(x1, y1, z1, t1, x2, y2, z2, t2):
    from aicad.kits import carry, frame_in

    class Inner(Assembly):
        def build(self):
            self.bit = Bit()

    class Middle(Assembly):
        def build(self):
            self.inner = Inner().at(x2 * mm, y2 * mm, z2 * mm, turn=t2 * deg)

    class Outer(Assembly):
        def build(self):
            self.middle = Middle().at(x1 * mm, y1 * mm, z1 * mm, turn=t1 * deg)

    top = build(Outer()).built.part
    bit = top.middle.inner.bit
    frame = frame_in(top, bit)
    o = carry(frame, (0.0, 0.0, 0.0))
    # by hand: the inner's origin turned by the middle's turn, then offset
    c, s = math.cos(math.radians(t1)), math.sin(math.radians(t1))
    want = (x1 + c * x2 - s * y2, y1 + s * x2 + c * y2, z1 + z2)
    assert all(abs(a - b) < 1e-6 for a, b in zip(o, want)), (o, want)
    u = carry(frame, (1.0, 0.0, 0.0), direction=True)
    t = math.radians(t1 + t2)
    assert abs(u[0] - math.cos(t)) < 1e-9 and abs(u[1] - math.sin(t)) < 1e-9 and abs(u[2]) < 1e-9


rows = st.lists(st.tuples(st.sampled_from(["P01", "P02", None]), st.sampled_from(["a", "b"]),
                          st.sampled_from([(), ("n",), ("m",)])), max_size=20)


@given(rows)
def test_like_runs_keep_every_step_once_in_order(spec):
    rows_ = [(str(i + 1), ident, f"x{i}", [words, "along -z"], list(notes))
             for i, (ident, words, notes) in enumerate(spec)]
    runs = fab_export._like_runs(rows_)
    assert [r for run in runs for r in run] == rows_
    for run in runs:
        assert all(fab_export._like(a, b) for a, b in zip(run, run[1:]))
    for a, b in zip(runs, runs[1:]):
        assert not fab_export._like(a[-1], b[0])
