"""Fuzzing `mech.covers`, `feet_ok` and `DragChain` (R1 spec §2, §4) against the test's own oracles.

covers: a rig of a tip on stacked carriages and an area (two corners in any of the machine's three planes, or a
plate's top face) on stacked tables, 1 to 3 square slides across the area (each moving the tip, or the area the other
way, along either in-plane axis with either sense) and sometimes one along the normal. The oracle samples every
slide's range (its ends and three points between) and takes the tip's positions relative to the area as a brute-force
set: the area is covered iff that set's extent holds it, the margin (or shortfall) is the nearest side's, and a
failure names exactly the short sides. The verdict and margin are invariant to the order of `by=`, and to placing
the rig translated and turned (about any axis) inside a parent.

feet_ok: `kernel.feet.shares` against its closed form (the shares sum to one, their moments balance about the centre
of mass, permuting or translating or turning the feet and the centre does not change them; all shares at or over zero
put the centre inside the feet); end to end, a plate with a steel block on it standing on 3 to 6 rated feet against
the test's own mass and centre of mass (boxes and cylinders, `aicad.process.MATERIALS`): the verdict and the measured
foot load, invariant to the feet's order and to translating the machine.

DragChain: igus' length L = S/2 + K rounded up to whole links (a random ChainSpec of your own as well as the
catalogue's), the bend at half the travel, the runs summing to L - π·R and differing by the position, both over
0.01mm at any position in range (or the chain refused with a PartError, never a built-in exception); its built body
(bounds, one solid, a volume of section x (L - 0.02mm) at any position); and in `turns` a post in front of the bend
met at the carriage position the half-speed bend's circle predicts, or never.

Run long: `uv run pytest tests/mech/test_fuzz_covers_feet_chains.py --hypothesis-profile=fuzz -p no:randomly`."""
import dataclasses
import itertools
import math
import re

import pytest
from hypothesis import assume, event, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Datum, Part, Pose, build, deg, evaluate, feet_ok, mm, xyz
from aicad.kernel.faces import bounds, volume
from aicad.kernel.feet import _inside, shares
from aicad.kits import mech
from aicad.parts import DragChain, Foot, PartError
from aicad.parts import drive_data as dd
from aicad.parts import frame_data as fd
from aicad.parts.frame import END_GAP
from aicad.process import MATERIALS

AX = "xyz"


def budget(share: float) -> int:
    """`share` of the profile's examples (ci 25, fuzz 1000), at least one: a build-heavy property runs fewer."""
    return max(1, round(settings.default.max_examples * share))

# --- covers ----------------------------------------------------------------------------------------------------------


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)


class Tip(Part):
    """A cutter whose tip is its origin."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(1 * mm, 5 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("tip", self.tip_frame)


def _plate(w, d):
    class Plate(Part):
        """A w x d plate 2mm thick, its top (the area) at z = 0."""

        process = "cnc"
        material = "mdf"

        def build(self):
            self.body = Box(w * mm, d * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)
            self.port("face", self.body.top)

    return Plate


def _point(k, c, i, j, u, v):
    """The machine point with coordinate `c` along axis `k` and `u`, `v` along the in-plane axes `i`, `j`."""
    p = [0.0, 0.0, 0.0]
    p[k], p[i], p[j] = c, u, v
    return p


def _place(part, point, offset=(0, 0, 0), **kw):
    return part.at(*((q - o) * mm for q, o in zip(point, offset)), **kw)


def _side(owner, case, kind, offset):
    """The tip (`kind` "tip") or the area's part ("area") as a child of `owner` at its machine place less `offset`,
    with that kind's movers, each one's slide (`owner.s<n>`) carrying every later mover of its kind and the tip (or
    the area's part): stacked, never two slides side by side on one part."""
    k, c, slides = case["k"], case["c"], case["slides"]
    i, j = (a for a in range(3) if a != k)
    (u0, u1), (v0, v1) = case["area"]
    if kind == "tip":
        last = owner.tip = _place(Tip(), _point(k, c, i, j, *case["tip"]), offset)
    elif case["face"]:  # a plate centred on the area, its top on the plane (square unless it lies in xy)
        middle = _point(k, c, i, j, (u0 + u1) / 2, (v0 + v1) / 2)
        last = owner.sheet = _place(_plate(u1 - u0, v1 - v0)(), middle, offset, axis="+" + AX[k])
    else:
        last = owner.sheet = _place(Block(), _point(k, c - 10, i, j, 0, 0), offset)
    mine = [n for n, s in enumerate(slides) if s["mover"] == kind]
    for n in mine:
        setattr(owner, f"m{n}", _place(Block(), _point(k, c + (20 + 6 * n if kind == "tip" else -20 - 6 * n), i, j,
                                                       60, 60), offset))
    for m, n in enumerate(mine):
        s = slides[n]
        axis = k if s["axis"] == "n" else (i, j)[s["axis"]]
        carried = [getattr(owner, f"m{later}") for later in mine[m + 1:]] + [last]
        setattr(owner, f"s{n}", mech.Slide(getattr(owner, f"m{n}"), along=("+" if s["sign"] > 0 else "-") + AX[axis],
                                           range=(s["lo"] * mm, s["hi"] * mm), at=s["at"] * mm, carried=carried))
    return mine


def _rig(case, nested=None):
    """The rig `case` describes, as an Assembly class: flat, or (`nested`: the two sub-assemblies' offsets) its tip
    side in a sub-assembly `head` and its area side in `bed`, each exporting its slides (and the tip, `tool_tip`, or
    the area's part, `sheet`)."""
    k, c, slides = case["k"], case["c"], case["slides"]
    i, j = (a for a in range(3) if a != k)
    (u0, u1), (v0, v1) = case["area"]

    def subassembly(kind, offset):
        class Side(Assembly):
            def build(self):
                for n in _side(self, case, kind, offset):
                    self.port(f"s{n}", getattr(self, f"s{n}"))
                if kind == "tip":
                    self.port("tool_tip", self.tip.tip)
                else:
                    self.port("sheet", self.sheet)  # under its own name: see the pinned shadowed-face test

        return Side

    class Rig(Assembly):
        def build(self):
            if nested is None:
                _side(self, case, "tip", (0, 0, 0))
                _side(self, case, "area", (0, 0, 0))
            else:
                self.head = subassembly("tip", nested[0])().at(*(q * mm for q in nested[0]))
                self.bed = subassembly("area", nested[1])().at(*(q * mm for q in nested[1]))

        def checks(self):
            head, bed = (self, self) if nested is None else (self.head, self.bed)
            by = [getattr(head if slides[n]["mover"] == "tip" else bed, f"s{n}") for n in case["order"]]
            tip = self.tip.tip if nested is None else self.head.tool_tip
            sheet = self.sheet if nested is None else self.bed.sheet
            if case["face"]:
                yield mech.covers(tip, sheet.face, by=by, name="covers")
            else:
                corners = tuple(xyz(*(q * mm for q in _point(k, c, i, j, u, v))) for u, v in ((u0, v0), (u1, v1)))
                moved = any(s["mover"] == "area" for s in slides)
                yield mech.covers(tip, corners, by=by, on=sheet if moved or not case["on_still"] else None,
                                  name="covers")

    return Rig


def _oracle(case):
    """The brute-force reach: the tip's positions relative to the area over every slide sampled at its ends and three
    points between, along the two in-plane axes; the gap on each side (+: to spare), named as covers names it."""
    k, (tu, tv) = case["k"], case["tip"]
    i, j = (a for a in range(3) if a != k)
    samples = []
    for s in case["slides"]:
        ts = [s["lo"] + (s["hi"] - s["lo"]) * f for f in (0, 0.25, 0.5, 0.75, 1)]
        axis = k if s["axis"] == "n" else (i, j)[s["axis"]]
        sense = s["sign"] * (1 if s["mover"] == "tip" else -1)
        moves = []
        for t in ts:
            d = [0.0, 0.0, 0.0]
            d[axis] = sense * (t - s["at"])
            moves.append(d)
        samples.append(moves)
    us, vs = [], []
    for combo in itertools.product(*samples):
        p = _point(k, 0, i, j, tu, tv)
        for d in combo:
            p = [a + b for a, b in zip(p, d)]
        us.append(p[i])
        vs.append(p[j])
    (u0, u1), (v0, v1) = case["area"]
    return {f"-{AX[i]}": u0 - min(us), f"+{AX[i]}": max(us) - u1, f"-{AX[j]}": v0 - min(vs),
            f"+{AX[j]}": max(vs) - v1}


ints = st.integers


@st.composite
def cover_cases(draw):
    k = draw(st.sampled_from([0, 1, 2]))
    face = draw(st.booleans())
    tip = (draw(ints(-40, 40)), draw(ints(-40, 40)))
    area = []
    for t in tip:  # near the tip, so that about half the rigs reach it
        lo = t + draw(ints(-50, 5))
        area.append((lo, lo + draw(ints(2, 80))))
    if face and k != 2:  # a plate turned to face along x or y: square, its own x and y either way across
        area[1] = (area[1][0], area[1][0] + area[0][1] - area[0][0])
    slides = []
    axes = [a for a in (0, 1) for _ in range(draw(st.sampled_from([0, 1, 1, 1, 2, 2])))] or [draw(ints(0, 1))]
    for a in draw(st.permutations(axes)):
        lo = draw(ints(-100, 0))
        hi = lo + draw(ints(1, 200))
        slides.append({"axis": a, "sign": draw(st.sampled_from([1, -1])),
                       "mover": draw(st.sampled_from(["tip", "area"])), "lo": lo, "hi": hi,
                       "at": draw(ints(lo, hi))})
    if draw(st.booleans()):  # a Z: along the normal, moving the tip, the tip on the plane within its range
        lo = draw(ints(-40, 0))
        slides.insert(draw(ints(0, len(slides))), {"axis": "n", "sign": draw(st.sampled_from([1, -1])),
                                                   "mover": "tip", "lo": lo, "hi": draw(ints(max(lo + 1, 0), 40)),
                                                   "at": 0})
    return {"k": k, "c": draw(ints(-20, 20)), "area": area, "tip": tip,
            "slides": slides, "face": face, "on_still": draw(st.booleans()),
            "order": draw(st.permutations(range(len(slides))))}


def _covers(assembly, path=None):
    [c] = [c for c in build(assembly).checks if c.name == "covers" and (path is None or c.path == path)]
    return c


SHORT = re.compile(r"short ([0-9.e+-]+)mm on ([+-][xyz])")
TOL = 1e-4  # mm: a side this close to the reach's edge is not classified


@given(cover_cases())
@settings(max_examples=budget(2))
def test_covers_matches_a_brute_force_reach(case):
    """covers passes iff the sampled reach holds the area; its measure is the nearest side's margin (or the largest
    shortfall), and a failure names exactly the short sides."""
    gaps = _oracle(case)
    assume(all(abs(g) > TOL for g in gaps.values()))
    c = _covers(_rig(case)())
    event(f"{c.status}, face={case['face']}, k={case['k']}")
    worst = min(gaps.values())
    assert c.status == ("pass" if worst > 0 else "fail"), (c.message, gaps)
    assert c.measured.value == pytest.approx(abs(worst), abs=1e-6), (c.message, gaps)
    named = {side for _, side in SHORT.findall(c.message)}
    assert named == {side for side, g in gaps.items() if g < 0}, (c.message, gaps)


offsets = st.tuples(*[st.integers(-150, 150)] * 3)


def _same(a, b):
    assert a.status == b.status, (a.message, b.message)
    assert a.measured.value == pytest.approx(b.measured.value, abs=1e-6), (a.message, b.message)
    assert {s for _, s in SHORT.findall(a.message)} == {s for _, s in SHORT.findall(b.message)}, (a.message, b.message)


@given(cover_cases(), offsets, st.integers(-180, 180),
       st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z", (1, 2, 3), (-2, 1, 1)]), offsets, offsets)
@settings(max_examples=budget(0.6))
def test_covers_is_invariant_to_by_order_nesting_and_placing_the_machine(case, at, turn, axis, head, bed):
    """The same rig, its by= in another order; its tip side and area side each a sub-assembly exporting its slides
    (A1, offset anywhere); placed translated and turned inside a parent: the same result."""
    rig = _rig(case)
    flat = _covers(rig())
    again = _covers(_rig({**case, "order": sorted(case["order"])})())
    assert (again.status, again.measured.value) == pytest.approx((flat.status, flat.measured.value), abs=1e-6)
    _same(_covers(_rig(case, nested=(head, bed))()), flat)
    x, y, z = at

    class Parent(Assembly):
        def build(self):
            self.rig = rig().at(x * mm, y * mm, z * mm, turn=turn * deg, axis=axis)

    _same(_covers(Parent(), "parent.rig"), flat)


class Sheet(Part):
    process = "cnc"
    material = "mdf"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 2 * mm)
        self.port("face", self.body.top)


@pytest.mark.xfail(strict=True, reason="a part exported under another name (self.port(\"plate\", self.sheet)) is a "
                   "Port whose own dataclass fields (face, load, kind, name, ref, owner, via, hardware) shadow the "
                   "part's ports of those names: self.bed.plate.face is None, so covers(..., self.bed.plate.face) is "
                   "refused 'covers area is a face port ... got None' (core/part.py Port.__getattr__ is reached only "
                   "for a missing attribute)")
def test_a_part_exported_under_another_name_forwards_its_face_port():
    class Bed(Assembly):
        def build(self):
            self.sheet = Sheet()
            self.port("plate", self.sheet)

    class Top(Assembly):
        def build(self):
            self.bed = Bed()

        def checks(self):
            seen.append(self.bed.plate.face)
            return ()

    seen = []
    build(Top())
    [face] = seen
    assert face is not None and face.kind == "face" and face.name == "face", repr(face)


# --- feet_ok: the shares' closed form ---------------------------------------------------------------------------------

coord = st.floats(-500, 500, allow_nan=False, allow_infinity=False)
feet_points = st.lists(st.tuples(coord, coord), min_size=3, max_size=8)


def _spread(points) -> float:
    """The feet's second moment's smaller eigenvalue over its larger (0: in a line)."""
    n = len(points)
    mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    a = sum((x - mx) ** 2 for x, _ in points)
    b = sum((x - mx) * (y - my) for x, y in points)
    c = sum((y - my) ** 2 for _, y in points)
    root = math.sqrt(((a - c) / 2) ** 2 + b * b)
    big = (a + c) / 2 + root
    return ((a + c) / 2 - root) / big if big > 0 else 0.0


def _turned(p, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    return (ca * p[0] - sa * p[1], sa * p[0] + ca * p[1])


@given(feet_points, st.tuples(coord, coord), st.tuples(coord, coord), st.floats(-math.pi, math.pi),
       st.randoms(use_true_random=False))
@settings(max_examples=budget(4))
def test_shares_sum_to_one_and_balance_the_moments(points, centre, shift, angle, rnd):
    """Each foot's share of the weight: they sum to one, their moments about the origin are the centre of mass's,
    and they follow the feet when the feet (and the centre) are permuted, translated or turned. Shares all over
    zero put the centre inside the feet (a convex combination of them); a centre outside the feet lifts one."""
    assume(_spread(points) > 1e-3 and min(math.dist(p, q) for p, q in itertools.combinations(points, 2)) > 1)
    s = shares(points, centre)
    assert s is not None
    assert sum(s) == pytest.approx(1, abs=1e-9)
    scale = max(1.0, *(abs(c) for p in points for c in p), *(abs(c) for c in centre))
    for axis in (0, 1):
        assert sum(f * p[axis] for f, p in zip(s, points)) == pytest.approx(centre[axis], abs=1e-7 * scale)
    order = list(range(len(points)))
    rnd.shuffle(order)
    assert shares([points[i] for i in order], centre) == pytest.approx([s[i] for i in order], abs=1e-9)
    moved = shares([(x + shift[0], y + shift[1]) for x, y in points], (centre[0] + shift[0], centre[1] + shift[1]))
    assert moved == pytest.approx(s, abs=1e-7)
    turned = shares([_turned(p, angle) for p in points], _turned(centre, angle))
    assert turned == pytest.approx(s, abs=1e-7)
    if min(s) > 1e-9:
        assert _inside(points, centre)
    if not _inside(points, centre):
        assert min(s) < 0


@given(feet_points)
@settings(max_examples=budget(2))
def test_feet_under_their_centroid_share_it_equally(points):
    assume(_spread(points) > 1e-3 and min(math.dist(p, q) for p, q in itertools.combinations(points, 2)) > 1)
    n = len(points)
    s = shares(points, (sum(p[0] for p in points) / n, sum(p[1] for p in points) / n))
    assert s == pytest.approx([1 / n] * n, abs=1e-9)


@given(st.lists(coord, min_size=3, max_size=8), st.floats(-math.pi, math.pi), st.tuples(coord, coord))
@settings(max_examples=budget(1))
def test_feet_in_a_line_have_no_shares(ts, angle, origin):
    """Feet along one line (any direction, anywhere) carry no rigid machine: None."""
    d = (math.cos(angle), math.sin(angle))
    assert shares([(origin[0] + t * d[0], origin[1] + t * d[1]) for t in ts], origin) is None


# --- feet_ok end to end: a plate, a steel block on it, 3 to 6 rated feet ------------------------------------------

RATED = sorted(dd.RATED_FEET)


@st.composite
def footed_machines(draw):
    w, d, t = draw(ints(150, 500)), draw(ints(150, 500)), draw(ints(6, 20))
    spec = dd.RATED_FEET[draw(st.sampled_from(RATED))]
    r = spec.d.value / 2
    xs, ys = (math.ceil(-w / 2 + r), math.floor(w / 2 - r)), (math.ceil(-d / 2 + r), math.floor(d / 2 - r))
    # a machine's usual feet, one near each corner (jittered), or (a third of them) anywhere under the plate
    corners = draw(st.sampled_from([True, True, False]))
    places = [(sx, sy) for sx in (0, 1) for sy in (0, 1)] if corners else []
    feet = []
    for n in range(draw(ints(3, 6))):
        if n < len(places):
            sx, sy = places[n]
            p = (xs[sx] + (1 - 2 * sx) * draw(ints(0, 30)), ys[sy] + (1 - 2 * sy) * draw(ints(0, 30)))
        else:
            p = (draw(ints(*xs)), draw(ints(*ys)))
        if all(math.dist(p, q) > 2 * r + 1 for q in feet):  # apart
            feet.append(p)
    assume(len(feet) >= 3 and _spread(feet) > 1e-3)
    reach = draw(st.sampled_from([0.05, 0.15, 0.15, 0.6]))  # the block mostly near the middle; sometimes off it
    block = (draw(ints(-round(w * reach), round(w * reach))), draw(ints(-round(d * reach), round(d * reach))))
    # its height for a per-foot load about the window's (the plate's and the feet's grams aside)
    a = draw(ints(60, 150))
    lo, hi = (spec.load_min.value if spec.load_min is not None else spec.load_max.value / 2), spec.load_max.value
    target = len(feet) * draw(st.floats(0.6 * lo, 1.3 * hi)) - w * d * t * MATERIALS["aluminium_6061"] / 1000
    h = max(5, min(3000, round(target / (a * a * MATERIALS["steel"] / 1000))))
    return {"w": w, "d": d, "t": t, "spec": spec.name, "feet": feet, "a": a, "h": h, "block": block}


def _machine(m, order=None):
    feet = m["feet"] if order is None else [m["feet"][i] for i in order]

    class Slab(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(m["w"] * mm, m["d"] * mm, m["t"] * mm)

    class Weight(Part):
        process = "none"
        material = "steel"

        def build(self):
            self.body = Box(m["a"] * mm, m["a"] * mm, m["h"] * mm)

    class Machine(Assembly):
        def build(self):
            self.slab = Slab()
            self.weight = Weight().at(m["block"][0] * mm, m["block"][1] * mm, m["t"] * mm)
            self.feet = Foot(m["spec"]).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in feet])

        def checks(self):
            yield feet_ok(self)

    return Machine


def _feet_oracle(m):
    """The machine's mass (g), centre of mass (x, y) and each foot's load (g): the test's own boxes and cylinders."""
    spec = dd.RATED_FEET[m["spec"]]
    r, fh = spec.d.value / 2, spec.h.value
    bodies = [(m["w"] * m["d"] * m["t"] * MATERIALS["aluminium_6061"], (0, 0)),
              (m["a"] ** 2 * m["h"] * MATERIALS["steel"], m["block"])]
    bodies += [(math.pi * r * r * fh * MATERIALS["rubber"], p) for p in m["feet"]]
    grams = sum(g for g, _ in bodies) / 1000
    centre = tuple(sum(g * p[i] for g, p in bodies) / 1000 / grams for i in (0, 1))
    return grams, centre, [grams * s for s in shares(m["feet"], centre)]


def _feet_ok(assembly, path=None):
    [c] = [c for c in build(assembly).checks if c.name == "feet_ok" and (path is None or c.path == path)]
    return c


@given(footed_machines())
@settings(max_examples=budget(1))
def test_feet_ok_matches_the_shares_of_the_machines_own_mass(m):
    """The verdict and the load it measures, against the test's own mass and centre of mass: a share below zero
    fails (outside the feet: tips; inside: rocks), a load over the window fails (the heaviest), under it warns
    foot-load (the lightest), within it passes (the heaviest)."""
    spec = dd.RATED_FEET[m["spec"]]
    grams, centre, loads = _feet_oracle(m)
    lo, hi = spec.load_min.value if spec.load_min is not None else 0.0, spec.load_max.value
    near = [abs(x) for x in loads] + [abs(x - hi) for x in loads] + ([abs(x - lo) for x in loads] if lo else [])
    assume(min(near) > 1e-3 * grams)
    c = _feet_ok(_machine(m)())
    event(f"{c.status} {c.warns} {'tips/rocks' if min(loads) < 0 else 'over' if max(loads) > hi else ''}")
    if min(loads) < 0:
        word = "inside" if _inside(m["feet"], centre) else "outside"
        assert c.status == "fail" and f"lies {word} its feet" in c.message, c.message
        return
    assert f"{grams / 1000:.3g}kg on {len(m['feet'])} feet" in c.message, c.message
    if max(loads) > hi:
        assert c.status == "fail" and c.measured.value == pytest.approx(max(loads), rel=1e-6), c.message
    elif lo and min(loads) < lo:
        assert (c.status, c.warns) == ("pass", "foot-load"), c.message
        assert c.measured.value == pytest.approx(min(loads), rel=1e-6), c.message
    else:
        assert (c.status, c.warns) == ("pass", None), c.message
        assert c.measured.value == pytest.approx(max(loads), rel=1e-6), c.message


COORDS = r"at \((-?[0-9.e+]+), (-?[0-9.e+]+)\)mm"


def _but_coordinates(message: str) -> str:
    """The message with its centre-of-mass and feet-middle coordinates left out (compared by `_coordinates`)."""
    return re.sub(COORDS, "at (...)mm", message)


def _coordinates(message: str) -> list:
    """The message's centre-of-mass and feet-middle coordinates, in the machine's own axes (B14, R1 batch 10)."""
    return [float(v) for pair in re.findall(COORDS, message) for v in pair]


@given(footed_machines(), st.randoms(use_true_random=False), st.integers(-900, 900), st.integers(-900, 900),
       st.integers(-300, 300), st.integers(-180, 180))
@settings(max_examples=budget(1))
def test_feet_ok_is_invariant_to_the_feet_order_and_to_placing_the_machine(m, rnd, x, y, z, turn):
    """The feet listed in another order: the same verdict and load. The machine placed anywhere inside a parent,
    turned about the vertical: the same verdict, load and message, its coordinates in the machine's own axes (to
    their printed 0.1mm)."""
    flat = _feet_ok(_machine(m)())
    order = list(range(len(m["feet"])))
    rnd.shuffle(order)
    shuffled = _feet_ok(_machine(m, order)())
    assert (shuffled.status, shuffled.warns) == (flat.status, flat.warns), (shuffled.message, flat.message)
    if flat.measured is not None:
        assert shuffled.measured.value == pytest.approx(flat.measured.value, rel=1e-9)
    machine = _machine(m)

    class Parent(Assembly):
        def build(self):
            self.machine = machine().at(x * mm, y * mm, z * mm, turn=turn * deg)

    placed = _feet_ok(Parent(), "parent.machine")
    assert (placed.status, placed.warns) == (flat.status, flat.warns), (placed.message, flat.message)
    if flat.measured is not None:
        assert placed.measured.value == pytest.approx(flat.measured.value, rel=1e-6)
    assert _but_coordinates(placed.message) == _but_coordinates(flat.message)
    assert _coordinates(placed.message) == pytest.approx(_coordinates(flat.message), abs=0.1 + 1e-9), \
        (placed.message, flat.message)


SQUARE = {"w": 300, "d": 300, "t": 10, "spec": "SORBOTHANE_150_50",
          "feet": [(-120, -120), (120, -120), (120, 120), (-120, 120)], "a": 100, "h": 154, "block": (60, 0)}


def test_feet_ok_names_the_centre_of_mass_in_the_machines_own_axes():
    """B14 (R1 batch 10): placed at (1000, 500) in a parent, a machine whose centre is at (48.2, 0) read (1048.2,
    500.0), its world coordinates; it names it in its own axes (L1)."""
    machine = _machine(SQUARE)

    class Parent(Assembly):
        def build(self):
            self.machine = machine().at(1000 * mm, 500 * mm, 0 * mm)

    flat, placed = _feet_ok(machine()), _feet_ok(Parent(), "parent.machine")
    assert placed.message == flat.message, (placed.message, flat.message)


# --- DragChain: its length, bend and runs ---------------------------------------------------------------------------

IGUS = sorted(fd.IGUS_08_CHAINS)
GAP = END_GAP.value


@st.composite
def chain_specs(draw):
    """A catalogue chain, or one of your own made from it: another bend radius, k (None: π·R + 2·pitch) or pitch."""
    spec = fd.IGUS_08_CHAINS[draw(st.sampled_from(IGUS))]
    changes = {}
    if draw(st.booleans()):
        changes["r"] = draw(st.floats(spec.outer_h.value / 2 + 0.5, 120)) * mm
    if draw(st.booleans()):
        changes["k"] = draw(st.one_of(st.none(), st.floats(1, 600).map(lambda v: v * mm)))
    if draw(st.booleans()):
        changes["pitch"] = draw(st.floats(2, 60)) * mm
    return dataclasses.replace(spec, **changes) if changes else spec


strokes = st.floats(1, 2000)


def _length(spec, stroke):
    """igus: L = S/2 + K, K = k or π·R + 2·pitch, up to whole links: (L, links)."""
    p = spec.pitch.value
    k = spec.k.value if spec.k is not None else math.pi * spec.r.value + 2 * p
    n = math.ceil((stroke / 2 + k) / p - 1e-9)
    return n * p, n


def _chain(spec, stroke, position=0.0):
    """The chain, or None when it refuses (a PartError: never another exception) a run at or under 0.01mm."""
    try:
        return DragChain(spec=spec, stroke=stroke * mm, position=position * mm)
    except PartError as e:
        length, _ = _length(spec, stroke)
        shortest = (length - math.pi * spec.r.value - stroke / 2) / 2
        assert shortest <= GAP + 1e-9 and "a run would be" in e.message, (e.message, shortest)
        return None


@given(chain_specs(), strokes)
@settings(max_examples=budget(4))
def test_a_chains_length_is_half_its_stroke_plus_k_in_whole_links(spec, stroke):
    length, n = _length(spec, stroke)
    p, k = spec.pitch.value, spec.k.value if spec.k is not None else math.pi * spec.r.value + 2 * spec.pitch.value
    got = spec.length(stroke * mm).value
    assert got == pytest.approx(length, rel=1e-12)
    assert stroke / 2 + k - 1e-6 <= got < stroke / 2 + k + p
    chain = _chain(spec, stroke)
    if chain is not None:
        assert chain.length.value == pytest.approx(got, rel=1e-12) and chain.links == n
        assert chain.links * p == pytest.approx(got, rel=1e-12)


@given(chain_specs(), strokes, st.lists(st.floats(-1, 1), min_size=2, max_size=6))
@settings(max_examples=budget(4))
def test_the_bend_moves_at_half_the_travel_and_the_runs_sum_to_l_less_pi_r(spec, stroke, fractions):
    """At any place in range: the bend at (L - π·R + position)/2, so it moves half as far as the moving end; the runs
    (lower, upper) sum to L - π·R and differ by the position, each over 0.01mm (else the chain was refused)."""
    chain = _chain(spec, stroke)
    assume(chain is not None)
    length, pr = chain.length.value, math.pi * spec.r.value
    places = [f * stroke / 2 for f in fractions]
    for q in places:
        b = chain.bend(q * mm).value
        lower, upper = (v.value for v in chain.runs(q * mm))
        assert b == pytest.approx((length - pr + q) / 2, abs=1e-9 * length)
        assert lower == pytest.approx(b, abs=1e-12) and lower + upper == pytest.approx(length - pr, abs=1e-9 * length)
        assert lower - upper == pytest.approx(q, abs=1e-9 * length)
        assert lower > GAP and upper > GAP
    q0, q1 = places[0], places[1]
    assert chain.bend(q1 * mm).value - chain.bend(q0 * mm).value == pytest.approx((q1 - q0) / 2,
                                                                                  abs=1e-9 * length)


# a pitch under 1e-300mm is left out: the bug pinned by test_a_subnormal_pitch_or_an_infinite_stroke_is_refused
pitches = st.one_of(st.just(0.0), st.floats(1e-6, 1e4), st.floats(-1e4, -1e-300))


@given(chain_specs(), st.floats(-100, 2000), st.floats(-3, 3), pitches, st.floats(-3, 3))
@settings(max_examples=budget(4))
def test_a_chain_refuses_with_a_part_error_never_a_built_in_exception(spec, stroke, fraction, pitch, other):
    """A stroke at or under 0, a place past ±stroke/2, a pitch under 0, runs too short: PartError, never another
    exception; a chain it makes has a finite length in whole links, and a finite bend and runs in range."""
    try:
        chain = DragChain(spec=spec, stroke=stroke * mm, position=fraction * stroke / 2 * mm, pitch=pitch * mm)
        length, links = chain.length.value, chain.links
        assert math.isfinite(length) and links >= 1 and length > 0
        q = other * stroke / 2
        bend, (lower, upper) = chain.bend(q * mm).value, (v.value for v in chain.runs(q * mm))
    except PartError:
        return
    half = stroke / 2 + 1e-9  # its range, to 1e-9mm
    assert abs(fraction * stroke / 2) <= half and abs(q) <= half and stroke > 0 and pitch >= 0
    assert all(math.isfinite(v) for v in (bend, lower, upper)) and lower > GAP and upper > GAP


# --- pinned: non-finite or underflowing inputs (minimal repros of what the fuzz above found) -----------------------


@pytest.mark.xfail(strict=True, raises=OverflowError, reason="ChainSpec.length's math.ceil((S/2 + K)/pitch) "
                   "overflows: DragChain(..., stroke=inf*mm) or pitch=1e-309*mm raises a bare OverflowError "
                   "(frame_data.py:355), not a PartError")
@pytest.mark.parametrize("params", [{"stroke": math.inf * mm}, {"stroke": 300 * mm, "pitch": 1e-309 * mm}],
                         ids=["stroke-inf", "pitch-subnormal"])
def test_a_subnormal_pitch_or_an_infinite_stroke_is_refused(params):
    with pytest.raises(PartError):
        assert DragChain("IGUS_08_20_R38", **params).length.value > 0


@pytest.mark.xfail(strict=True, reason="DragChain(position=nan*mm) is accepted (_within's abs(p) > half is False "
                   "for nan): bend() and runs() read nan, and build fails on 'Box dx: must be > 0, got nanmm'")
def test_a_nan_position_is_refused():
    with pytest.raises(PartError):
        DragChain("IGUS_08_20_R38", stroke=300 * mm, position=math.nan * mm)


@st.composite
def built_chains(draw):
    """A catalogue chain, its k sometimes changed, a stroke and its moving end's place."""
    spec = fd.IGUS_08_CHAINS[draw(st.sampled_from(IGUS))]
    if draw(st.booleans()):
        spec = dataclasses.replace(spec, k=draw(st.integers(80, 400)) * mm)
    stroke = draw(st.integers(20, 900))
    return spec, stroke, draw(st.integers(-stroke * 4, stroke * 4)) / 8


@given(built_chains())
@settings(max_examples=budget(1))
def test_a_built_chain_is_its_runs_and_its_bend_whole(case):
    """Built anywhere in range: one solid, x from its ends (0.01mm short of its ports) to the bend's ring, 2·R +
    outer height tall from its tray, its outer width across, and the same volume at every place: the section times
    its length less the two 0.01mm gaps (the runs' L - π·R plus the ring's π·R on the pitch line)."""
    spec, stroke, q = case
    chain = _chain(spec, stroke, q)
    assume(chain is not None)
    r, h, w = spec.r.value, spec.outer_h.value, spec.outer_w.value
    shape = evaluate(chain).shape
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    b = chain.bend(q * mm).value
    assert (x0, x1) == pytest.approx((min(0.0, q) + GAP, b + r + h / 2), abs=1e-6)
    assert (y0, y1, z0, z1) == pytest.approx((-w / 2, w / 2, 0.0, 2 * r + h), abs=1e-6)
    assert volume(shape) == pytest.approx(w * h * (chain.length.value - 2 * GAP), rel=1e-6)
    assert len(evaluate(chain).solids()) == 1


# --- DragChain in turns: the bend rolls at half the carriage's travel into a post in front of it --------------------


class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 60 * mm, 10 * mm)


class Post(Part):
    """A 10mm post across the chain's width, 30mm tall from its bottom."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 80 * mm, 30 * mm)


@st.composite
def chain_runs(draw):
    """A catalogue chain on a carriage's slide over its stroke (its moving end built at the slide's `at`), a post's
    face `gap` in front of where the bend's ring could first reach it, at a height `pz` (its bottom) from under the
    chain to over its bend."""
    spec = fd.IGUS_08_CHAINS[draw(st.sampled_from(IGUS))]
    stroke = draw(st.integers(40, 600))
    at = draw(st.integers(-stroke // 2, stroke // 2))
    r, h = spec.r.value, spec.outer_h.value
    pz = draw(st.integers(-25, round(2 * r + h) + 5))
    return {"name": spec.name, "stroke": stroke, "at": at, "pz": pz, "travel": draw(st.floats(0.05, 1.3))}


def _ring_reach(spec, pz):
    """How far past the bend (its pitch line's centre) the ring's outside reaches over the post's heights."""
    r, h = spec.r.value, spec.outer_h.value
    zc, ro = h / 2 + r, r + h / 2
    dz = 0.0 if pz <= zc <= pz + 30 else min(abs(pz - zc), abs(pz + 30 - zc))
    return math.sqrt(ro * ro - dz * dz) if dz < ro else None


@given(chain_runs())
@settings(max_examples=budget(0.2))
def test_turns_meets_a_post_where_the_half_speed_bend_reaches_it(case):
    """The post's face at x = bend(q*) + the ring's reach at its heights, q* a `travel` share of the way from the
    moving end as built to the stroke's end: turns fails at the carriage's q* when it lies in range (the bend, at
    half the carriage's travel, reaching it there), and passes when q* lies past the stroke's end."""
    spec = fd.IGUS_08_CHAINS[case["name"]]
    stroke, at, pz = case["stroke"], case["at"], case["pz"]
    reach = _ring_reach(spec, pz)
    assume(reach is not None and reach > 1)
    chain = DragChain(spec=spec, stroke=stroke * mm, position=at * mm)
    half = stroke / 2
    q_star = at + case["travel"] * (half - at + 1e-9)  # where the bend first touches it
    assume(q_star - at > 1 and abs(q_star - half) > 0.5)
    face = chain.bend(min(q_star, half) * mm).value + (q_star - min(q_star, half)) / 2 + reach

    class Run(Assembly):
        def build(self):
            self.chain = DragChain(spec=spec, stroke=stroke * mm, position=at * mm)
            self.carriage = Carriage().at(at * mm, 0 * mm, 400 * mm)
            self.post = Post().at((face + 5) * mm, 0 * mm, pz * mm)
            self.slide = mech.Slide(self.carriage, along="+x", range=(-half * mm, half * mm), at=at * mm,
                                    chains=[self.chain])

        def checks(self):
            yield mech.turns(self, self.slide, name="turns")

    [c] = [c for c in build(Run()).checks if c.name == "turns"]
    if q_star > half:
        assert c.passed, (c.message, q_star)
        return
    assert not c.passed and "run.chain and run.post touch or overlap" in c.message, (c.message, q_star)
    found = float(c.message.split("carriage at ", 1)[1].split("mm", 1)[0])
    assert q_star - 0.05 <= found <= q_star + 0.5, (c.message, q_star)
