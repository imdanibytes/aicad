"""Property-based fuzz of `mech.stands_ok` round two (loads from the model, spec section B), on the folding chair's
linkage with the seat a tube frame (side rails either side, cross rails at its ends).

The oracles:

- equilibrium with weight: under random link weights alone, each side's statics closes and the floor's pushes sum
  to the weight (the floor's grip is along it);
- splitting by side sums to the load: under vertical loads (no grip to share) the two sides' forces add up to the
  one-plane solve's, wherever across the frame the loads sit;
- a symmetric load gives equal sides: a load in the middle (z = 0) and weights at z = 0 solve the same on both sides;
- buckling is monotone: a longer strut's resistance is never more, chi falls as the slenderness grows, and curve c
  never gives more than curve a;
- a sling's pull is linear in its load and inverse in its sag, and its shares to the rails sum to its load.

`ci` runs a few examples of each; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_STANDS` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_stands.py --hypothesis-profile=fuzz
"""
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, N, Part, deg, kg, mm
from aicad.kits import mech, weld
from aicad.kits.mech.stands import _expand, _Load, _Pose, _up, buckling, chi, sling_pull

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_STANDS", "300"))
PA, PB, PC, PD = (235.7, 245.7), (118.9, 460.8), (304.5, 273.6), (172.4, 446.4)


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Seat(Assembly):
    """The chair's seat as a tube frame: side rails at z = -+225 from (70, 440) to (470, 452), cross rails at 85
    and 455."""

    def build(self):
        for side, z in (("l", -225), ("r", 225)):
            setattr(self, f"rail_{side}", weld.tube((70 * mm, 440 * mm, z * mm), (470 * mm, 452 * mm, z * mm),
                                                    od=22.225 * mm, wall=1.651 * mm))
        for name, x in (("back", 85.0), ("front", 455.0)):
            y = 440 + (x - 70) * 12 / 400
            setattr(self, name, weld.tube((x * mm, y * mm, -225 * mm), (x * mm, y * mm, 225 * mm), od=19.05 * mm,
                                          wall=1.245 * mm))


def chair():
    f, r, s, k = Block(), Block(), Seat(), Block()
    lk = mech.Linkage(f, [mech.LinkPin("a", f, PA, r, PA), mech.LinkPin("b", f, PB, s, PB), mech.LinkPin("c", r, PC, k, PC),
                          mech.LinkPin("d", k, PD, s, PD)], drive="a", range=(0 * deg, 86 * deg), normal="-y")
    feet = [(f, (430.0, 0.0)), (r, (-40.0, 0.0))]
    stops = [mech.Stop(r, (420, 418), s, (0, 1))]
    return lk, (f, r, s, k), feet, stops


def _sides(lk, loads, feet, stops, weight=False, sides=2):
    """Each side's `(x, miss, size)`: `stands`' own expansion of the loads, solved a side at a time."""
    up = _up(lk, None)
    pose = _Pose(lk, 0.0, [], feet, stops, up, None)
    points = _expand(lk, loads, weight, sides, pose, up, None)[0]
    out = []
    for k in range(sides):
        side = [_Load(p.link, p.at, tuple(c * (1.0 if p.plus is None else p.plus if k == 0 else 1 - p.plus)
                                          for c in p.force), None, p.what) for p in points]
        sp = _Pose(lk, 0.0, side, feet, stops, up, None)
        x, miss = sp.solve()
        out.append((sp, x, miss, max([1.0] + [math.hypot(*p.force) for p in side])))
    return out


masses = st.floats(0.1, 20)
centres = st.tuples(st.floats(-100, 500), st.floats(0, 800), st.floats(-200, 200))


@examples(20)
@given(st.lists(st.tuples(masses, centres), min_size=4, max_size=4))
def test_its_own_weight_is_held_and_the_floor_carries_it(given_):
    lk, links, feet, stops = chair()
    weight = {link: (m * kg, c) for link, (m, c) in zip(links, given_)}
    total = sum(m for m, _ in given_) * 9.80665
    pushes = 0.0
    for sp, x, miss, size in _sides(lk, [mech.Push(links[2], PB, (0 * N, 0 * N))], feet, stops, weight=weight):
        assert miss <= 1e-6 * size
        pushes += sum(v for (kind, _, c), v in zip(sp.cols, x) if kind == "foot" and c == "n")
    assert abs(pushes - total) <= 1e-6 * max(1.0, total)


@examples(20)
@given(st.lists(st.tuples(st.floats(120, 440), st.floats(0, 2000), st.floats(-300, 300)), min_size=1, max_size=3))
def test_the_sides_add_up_to_one_plane(given_):
    lk, (f, r, s, k), feet, stops = chair()
    loads = [mech.Push(s, (u, 447), (0 * N, -w * N), z=z * mm) for u, w, z in given_]
    two = _sides(lk, loads, feet, stops)
    one = _sides(lk, [mech.Push(s, (u, 447), (0 * N, -w * N)) for u, w, _ in given_], feet, stops, sides=1)
    size = max(1.0, sum(w for _, w, _ in given_))
    (_, a, _, _), (_, b, _, _) = two
    (_, x, _, _), = one
    for va, vb, vx in zip(a, b, x):
        assert abs(va + vb - vx) <= 1e-6 * size


@examples(20)
@given(st.floats(120, 440), st.floats(0, 2000), st.floats(0.1, 10))
def test_a_symmetric_load_gives_equal_sides(u, w, m):
    lk, (f, r, s, k), feet, stops = chair()
    loads = [mech.Push(s, (u, 447), (0 * N, -w * N), z=0 * mm),
             mech.Sling(s, s.rail_l, s, s.rail_r, load=w * N, sag=60 * mm, pad=200 * mm, at=(u, 447))]
    (_, a, _, _), (_, b, _, _) = _sides(lk, loads, feet, stops, weight={s: (m * kg, (280, 447, 0))})
    for va, vb in zip(a, b):
        assert abs(va - vb) <= 1e-9 * max(1.0, w)


@examples(30)
@given(st.floats(10, 3000), st.floats(1, 3), st.sampled_from(["a0", "a", "b", "c", "d"]))
def test_buckling_is_monotone(length, more, curve):
    area, inertia = 69.6, 2772.0
    short = buckling(area, inertia, length, 250.0, 200000.0, curve)
    long = buckling(area, inertia, length * more, 250.0, 200000.0, curve)
    assert long[0] <= short[0] + 1e-9 and 0 < long[3] <= short[3] <= 1
    assert chi(short[2], "c") <= chi(short[2], "a") + 1e-12


@examples(30)
@given(st.lists(st.tuples(st.floats(-225, 225), st.floats(0, 500)), min_size=1, max_size=8), st.floats(5, 200),
       st.floats(0.1, 5))
def test_a_slings_pull_is_linear_in_its_load_and_inverse_in_its_sag(loads, sag, k):
    h = sling_pull(loads, -225, 225, sag)
    assert abs(sling_pull([(z, p * k) for z, p in loads], -225, 225, sag) - k * h) <= 1e-9 * max(1.0, k * h)
    assert abs(sling_pull(loads, -225, 225, sag * k) - h / k) <= 1e-9 * max(1.0, h)


@examples(20)
@given(st.floats(10, 3000), st.floats(150, 420), st.one_of(st.none(), st.floats(50, 400)),
       st.one_of(st.none(), st.floats(-200, 200)))
def test_a_slings_shares_sum_to_its_load(w, u, pad, z):
    lk, (f, r, s, k), feet, stops = chair()
    sling = mech.Sling(s, s.rail_l, s, s.rail_r, load=w * N, sag=60 * mm, at=(u, 447),
                       pad=None if pad is None else pad * mm, z=None if z is None or pad is None else z * mm)
    up = _up(lk, None)
    points = _expand(lk, [sling], False, 2, _Pose(lk, 0.0, [], feet, stops, up, None), up, None)[0]
    down = sum(p.force[1] for p in points)
    assert abs(down + w) <= 1e-9 * w


@examples(20)
@given(st.floats(10, 3000), st.floats(150, 420), st.one_of(st.none(), st.floats(50, 300)),
       st.one_of(st.none(), st.floats(-200, 200)), st.floats(20, 120))
def test_a_canvas_between_crossing_rails_bears_its_load_and_pulls_them_equally(w, u, pad, z, sag):
    # round the seat's back and front cross rails: its points' forces sum to the load straight down, the pull on one
    # rail met by the pull on the other; a pad or no pad, wherever it sits
    lk, (f, r, s, k), feet, stops = chair()
    sling = mech.Sling(s, s.back, s, s.front, load=w * N, sag=sag * mm, at=(u, 447),
                       pad=None if pad is None else pad * mm, z=None if z is None or pad is None else z * mm)
    up = _up(lk, None)
    points = _expand(lk, [sling], False, 2, _Pose(lk, 0.0, [], feet, stops, up, None), up, None)[0]
    assert points
    assert abs(sum(p.force[1] for p in points) + w) <= 1e-9 * w
    assert abs(sum(p.force[0] for p in points)) <= 1e-9 * w
