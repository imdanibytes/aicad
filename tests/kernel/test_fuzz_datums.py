"""Fuzzing datums (spec §8.8, the datums row): random chains of
`Datum.offset`, `Datum.frame` and `Datum.offsets` over a part's origin, a
box's faces and earlier datums, with random heights, normals from the six
direction strings and random turns.

Invariants, for every datum frame of every chain:
- right-handed and unit: |u x v - n| < 1e-9 and |u| = |v| = |n| = 1;
- a datum offset from a face lies `h` along the face's n from the face's
  plane, with n parallel to it: offset 0 lies in the face's plane (within
  1e-6 mm)."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Datum, Part, deg, mm
from aicad.core.datums import DatumPattern
from aicad.kernel.evaluate import evaluate

FACES = ("top", "bottom", "front", "back", "left", "right")
NORMALS = ("+x", "-x", "+y", "-y", "+z", "-z")

height = st.one_of(st.just(0.0), st.floats(-50, 50, allow_nan=False))
step = st.tuples(
    st.sampled_from(["offset", "frame", "offsets", "frame-default"]),
    st.integers(0, 1000),  # which base: origin, a face or an earlier datum
    height,
    st.sampled_from(NORMALS),
    st.floats(-360, 360, allow_nan=False),
    st.tuples(height, height, height),
    st.lists(height, min_size=1, max_size=4),
)
chains = st.tuples(st.tuples(st.floats(5, 60), st.floats(5, 60), st.floats(5, 60)), st.lists(step, max_size=6))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _chain_part(size, steps):
    """A part built from `steps`, and `(name, index, base, h)` of every
    offset datum (`base` the frame ref it is offset from, `h` its height)."""
    offsets = []

    class Chain(Part):
        def build(self):
            self.base = Box(*(s * mm for s in size))
            bases = [self.origin] + [getattr(self.base, role) for role in FACES]
            for i, (kind, pick, h, normal, turn, at, hs) in enumerate(steps):
                base = bases[pick % len(bases)]
                name = f"d{i}"
                if kind == "offset":
                    datum = Datum.offset(base, h * mm)
                elif kind == "offsets":
                    datum = Datum.offsets(base, [x * mm for x in hs])
                elif kind == "frame":
                    datum = Datum.frame(ref=base, at=tuple(c * mm for c in at), normal=normal, turn=turn * deg)
                else:
                    datum = Datum.frame(normal=normal, turn=turn * deg)
                setattr(self, name, datum)
                if kind in ("offset", "offsets"):
                    for index, height_ in enumerate([h] if kind == "offset" else hs):
                        offsets.append((name, index if kind == "offsets" else None, base, height_))
                if isinstance(datum, DatumPattern):
                    bases.extend(datum[j] for j in datum.indices())
                else:
                    bases.append(datum)

    return Chain(), offsets


@given(chains)
def test_random_datum_chains(chain):
    size, steps = chain
    part, offsets = _chain_part(size, steps)
    built = evaluate(part)
    assert len(built.datums) == sum(len(s[6]) if s[0] == "offsets" else 1 for s in steps)
    for (datum, index), f in built.datums.items():
        for axis in (f.u, f.v, f.n):
            assert abs(math.sqrt(_dot(axis, axis)) - 1) < 1e-9, (datum, index, f)
        assert math.dist(_cross(f.u, f.v), f.n) < 1e-9, (datum, index, f)
        assert abs(_dot(f.u, f.v)) < 1e-9
    for name, index, base, h in offsets:
        frame = built.datums[(getattr(part, name), index)]
        below = built.frame_of(base)  # a face's nominal frame, a datum's or the origin's
        assert math.dist(frame.n, below.n) < 1e-12  # parallel, same side
        assert math.dist(frame.u, below.u) < 1e-12 and math.dist(frame.v, below.v) < 1e-12
        rise = _sub(frame.origin, below.origin)
        assert abs(_dot(rise, below.n) - h) < 1e-6
        assert math.dist(rise, tuple(h * c for c in below.n)) < 1e-6  # straight along n
        if h == 0:  # a face-based datum at 0 lies in the face's plane
            assert abs(_dot(rise, below.n)) < 1e-6
