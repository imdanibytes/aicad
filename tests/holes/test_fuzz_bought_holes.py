"""Fuzzing bought parts' holes (R1 spec §1, §7.1): every catalogue spec of every bought part with a maker's stated
hole (`hole.clearance(screw, d=, cbore=)`) or a tapped one, against random screws (the catalogue's bolts, and bolts of
your own), judged by oracles read from the spec data alone, never from the hole the part drew:

- a stated hole is the spec's: its own screw, the spec's diameter and counterbore, drilled from the side the screw's
  head goes (the docstrings' mounting side) through the spec's thickness; screw_fits and reach take it;
- `screw_fits` through it is refused (`bad-check-args`) iff the screw's major diameter does not pass the spec's hole,
  or its head does not bear on it (is no wider), or its head is not the counterbore's own kind; into a bought tapped
  hole iff the screw is not the tap's thread (another diameter or pitch); nothing else is ever raised;
- built on a plate (the screw's own tap below a stated hole, its own clearance hole above a tapped one) at a random
  gap, screw_fits passes iff the engagement past the grip (the spec's thickness and the gap, less the counterbore's
  depth for a socket head, plus a flat head's height on a plain hole: the documented convention) is at least 1·d and
  at most the tapped hole's depth, and reports that engagement; reach reads every stated hole (a verdict: passes, or
  names what blocks the key, never a refusal).

Known bugs (pinned strict-xfail below, their domains skipped in the properties):
- R1 final review M2: PillowBlock and ShaftSupport holes are drilled from the mounting face;
- a screw whose head is wider than a stated counterbore (UNC6_32 in a Keystone 728's Ø6.7) is accepted and its grip
  read from the counterbore's floor, which its head never reaches: the engagement is overstated by the counterbore's
  depth."""
import math
from dataclasses import dataclass
from typing import Callable

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Holes, Part, build, deg, hole, mm, reach, screw_fits, xyz
from aicad.catalog import ITEMS as CATALOG
from aicad.catalog import UNC6_32, Bolt
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.hole_checks import hole_axes
from aicad.parts import (BallNut, BearingBlock, Board, Bracket, Carriage, EndSupport, Extrusion, FlangeNut, Foot, Nema,
                         PillowBlock, Rail, ShaftSupport, TNut, data, drive_data, frame_data, nema, screw_data)
from aicad.parts.frame_data import NUT_FREE, TAP_DEPTH

TOL = 1e-6  # the kernel's FIT_TOL: a fit at its limit to within float noise passes
FUZZ = settings.default.max_examples > 25  # `--hypothesis-profile=fuzz`: every property runs its full count


def budget(ci: int) -> settings:
    """`ci` examples in the suite's profile (a build costs about 0.2s), the profile's own under `fuzz`."""
    return settings(max_examples=settings.default.max_examples if FUZZ else ci)

BOLTS = tuple(b for b in CATALOG if isinstance(b, Bolt))


def _v(q) -> float:
    return float(q.value)


@dataclass(frozen=True)
class Stated:
    """A bought part's stated holes, as its spec data says they are: `bore` (mm), `cbore` (diameter, depth) or None,
    drilled along `axis` (0 x, 1 y, 2 z) in direction `sign` from the head's plane at `head`, through `length` of
    material. `m2`: drilled from the mounting face (R1 final review M2)."""

    label: str
    make: Callable
    attr: str
    screw: Bolt
    bore: float
    cbore: tuple | None
    axis: int
    head: float
    sign: int
    length: float
    m2: bool = False
    count: int | None = None  # how many holes the spec says
    radius: float | None = None  # each hole's distance from the part's axis (a PCD's half)
    grid: tuple | None = None  # the holes' in-plane places, as the spec dimensions them

    def __repr__(self) -> str:  # Hypothesis prints it in a falsifying example
        return self.label


@dataclass(frozen=True)
class Tapped:
    """A bought part's tapped holes: `tap` the bolt, `depth` deep, the mouths on the plane `mouth` along `axis`,
    drilled in direction `sign`."""

    label: str
    make: Callable
    attr: str
    tap: Bolt
    depth: float
    axis: int
    mouth: float
    sign: int

    def __repr__(self) -> str:
        return self.label


def _stated() -> list[Stated]:
    out = []
    nemas = [data.NEMA23] + [nema(23, model=m) for m in drive_data.NEMA23_MODELS]
    for s in nemas:  # through-bolted from the flange's back (its docstring): the head behind the flange
        t, b = _v(s.flange_t), _v(s.bolts) / 2
        out.append(Stated(f"Nema 23 {s.model or 'default'}", lambda s=s: Nema(spec=s), "screw_holes", s.screw,
                          _v(s.flange_hole), None, 2, -t, +1, t, count=4,
                          grid=tuple((x, y) for x in (-b, b) for y in (-b, b))))
    for s in data.FLANGE_NUTS.values():  # the heads under the flange, the carriage on its body side
        t = _v(s.flange_t)
        out.append(Stated(f"FlangeNut {s.name}", lambda s=s: FlangeNut(spec=s), "holes", s.screw, _v(s.hole_d), None,
                          2, -t, +1, t, count=s.holes, radius=_v(s.pcd) / 2))
    for s in screw_data.BALL_NUTS.values():  # "from the flange's far side so the heads bear on it"
        t = _v(s.flange_t)
        out.append(Stated(f"BallNut {s.name}", lambda s=s: BallNut(spec=s), "holes", s.screw, _v(s.hole_d), None,
                          2, -t, +1, t, count=s.holes, radius=_v(s.pcd) / 2))
    for s in screw_data.END_SUPPORTS.values():  # "its counterbored holes from the ears' top"; a flange's from its top
        t = _v(s.ear_h) if s.shape == "block" else _v(s.flange_t)
        u = _v(s.pitch) / 2
        if s.shape == "block":  # P across x; a BK's four P1 apart along y, a BF's two centred (assumed)
            along = (-_v(s.pitch_along) / 2, _v(s.pitch_along) / 2) if s.holes == 4 else (0.0,)
            where = dict(grid=tuple((x, y) for x in (-u, u) for y in along))
        else:  # on its PCD
            where = dict(radius=u)
        out.append(Stated(f"EndSupport {s.name}", lambda s=s: EndSupport(spec=s), "holes", s.screw, _v(s.hole_d),
                          (_v(s.cbore_d), _v(s.cbore_h)), 2, t, -1, t, count=s.holes, **where))
    for s in data.RAILS.values():  # counterbored from the rail's top
        h = _v(s.height)
        out.append(Stated(f"Rail {s.name}", lambda s=s: Rail(spec=s, length=100 * mm), "holes", s.screw,
                          _v(s.hole_d), (_v(s.cbore_d), _v(s.cbore_h)), 2, h, -1, h))
    for s in drive_data.KEYSTONE_FEET.values():  # "the head in its counterbore from below"
        h = _v(s.h)
        out.append(Stated(f"Foot {s.name}", lambda s=s: Foot(spec=s), "hole", s.screw, _v(s.hole_d),
                          (_v(s.cb_d), _v(s.cb_depth)), 2, -h, +1, h, count=1, grid=((0.0, 0.0),)))
    for s in drive_data.BOARDS.values():  # "drilled from the board's top", the screws down into standoffs
        t = _v(s.thickness)
        out.append(Stated(f"Board {s.name}", lambda s=s: Board(spec=s), "mounting_holes", s.screw, _v(s.hole_d),
                          None, 2, t, -1, t))
    for s in data.BEARING_BLOCKS.values():  # "takes an M3 from below", through the block's height
        h, u, v = _v(s.height), _v(s.pitch_across) / 2, _v(s.pitch_along) / 2
        out.append(Stated(f"BearingBlock {s.name}", lambda s=s: BearingBlock(spec=s), "through_holes", s.screw,
                          _v(s.hole_d), None, 2, 0.0, +1, h, count=4,
                          grid=tuple((x, y) for x in (-u, u) for y in (-v, v))))
    for s in frame_data.BRACKETS.values():  # "each leg's holes ... drilled from inside the L, so the heads bear on it"
        t = _v(s.thickness)
        out.append(Stated(f"Bracket {s.name} a", lambda s=s: Bracket(spec=s), "holes_a", s.screw, _v(s.hole_d), None,
                          2, t, -1, t, count=s.holes))
        out.append(Stated(f"Bracket {s.name} b", lambda s=s: Bracket(spec=s), "holes_b", s.screw, _v(s.hole_d), None,
                          0, t, -1, t, count=s.holes))
    for s in data.PILLOW_BLOCKS.values():  # M2: the heads go on top (the fix the review names), not under the base
        h = _v(s.height)
        out.append(Stated(f"PillowBlock {s.name}", lambda s=s: PillowBlock(spec=s), "holes", s.screw, _v(s.hole_d),
                          None, 2, h, -1, h, m2=True))
    for s in data.SHAFT_SUPPORTS.values():  # M2: from the base plate's top
        t = _v(s.base_t)
        out.append(Stated(f"ShaftSupport {s.name}", lambda s=s: ShaftSupport(spec=s), "holes", s.screw,
                          _v(s.hole_d), None, 2, t, -1, t, m2=True))
    return out


def _tapped() -> list[Tapped]:
    out = []
    for size in (14, 17):  # "the screws go into the body's tapped holes", in the flange face (z = 0), down into it
        s = nema(size)
        out.append(Tapped(f"Nema {size}", lambda s=s: Nema(spec=s), "screw_holes", s.screw, _v(s.tapped), 2, 0.0, -1))
    for s in data.BEARING_BLOCKS.values():  # the four taps in its top
        out.append(Tapped(f"BearingBlock {s.name}", lambda s=s: BearingBlock(spec=s), "taps", s.tap,
                          _v(s.tap_depth), 2, _v(s.height), -1))
    for s in data.CARRIAGES.values():  # the four taps in its top
        out.append(Tapped(f"Carriage {s.name}", lambda s=s: Carriage(spec=s), "taps", s.tap, _v(s.tap_depth), 2,
                          _v(s.height), -1))
    for s in frame_data.TNUTS.values():  # tapped from its top (z = 0) down to the slot's floor
        out.append(Tapped(f"TNut {s.name}", lambda s=s: TNut(spec=s), "thread", s.screw,
                          _v(s.height) + _v(NUT_FREE), 2, 0.0, -1))
    for s in frame_data.EXTRUSIONS.values():  # an end tap in each end, TAP_DEPTH deep
        out.append(Tapped(f"Extrusion {s.name} end_a", lambda s=s: Extrusion(spec=s, length=100 * mm), "end_a", s.tap,
                          _v(TAP_DEPTH), 2, 0.0, +1))
        out.append(Tapped(f"Extrusion {s.name} end_b", lambda s=s: Extrusion(spec=s, length=100 * mm), "end_b", s.tap,
                          _v(TAP_DEPTH), 2, 100.0, -1))
    return out


STATED = _stated()
TAPPED = _tapped()
SOUND = [s for s in STATED if not s.m2]


# --- oracles, from the spec data -------------------------------------------------------------------------------------


def passes_stated(screw: Bolt, s: Stated) -> bool:
    """The declaration rule (R1 §1, audit I12): the screw's major diameter passes the spec's hole, its head is wider
    than it (bears), and a counterbore's screw keeps its own head's kind."""
    return (_v(screw.d) < s.bore and _v(screw.head_d) > s.bore
            and (s.cbore is None or screw.head == s.screw.head))


def head_enters(screw: Bolt, s: Stated) -> bool:
    """Whether the head can sit on the counterbore's floor (no wider than the counterbore). False is the known bug's
    domain: the kernel reads the grip from the floor anyway."""
    return s.cbore is None or _v(screw.head_d) < s.cbore[0]


def bearing(screw: Bolt, s: Stated) -> float:
    """How far below the head's plane the screw's length is counted from (Decision 16, `bearing_depth`'s documented
    convention): a counterbore's depth for a socket head in it, the surface for a socket head on a plain hole, a full
    head's height above it for a flat head on a plain hole."""
    if s.cbore is not None:
        return s.cbore[1]
    return -_v(screw.head_h) if screw.head == "flat" else 0.0


def same_thread(screw: Bolt, tap: Bolt) -> bool:
    if abs(_v(screw.d) - _v(tap.d)) > 1e-9:
        return False
    return screw.pitch is None or tap.pitch is None or abs(_v(screw.pitch) - _v(tap.pitch)) <= 1e-9


# --- strategies ------------------------------------------------------------------------------------------------------


@st.composite
def own_bolts(draw, pitched=False):
    """A bolt of your own: any diameter 1.5 to 10mm, a head 1.05 to 2.4 times it, socket or flat, a pitch (or none,
    unless `pitched`)."""
    d = draw(st.floats(1.5, 10.0).map(lambda x: round(x, 2)))
    head = draw(st.sampled_from(["socket", "flat"]))
    k = draw(st.floats(1.05, 2.4).map(lambda x: round(x, 2)))
    pitch = draw(st.sampled_from([0.35, 0.5, 0.7, 0.8, 1.0, 1.25])) if pitched or draw(st.booleans()) else None
    return Bolt(name=f"MINE_{d:g}_{k:g}_{head}", d=d * mm, head_d=round(d * k, 3) * mm, head_h=round(0.6 * d, 3) * mm,
                nut_af=round(1.6 * d, 3) * mm, nut_h=round(0.8 * d, 3) * mm, head=head,
                head_angle=90 * deg if head == "flat" else None, pitch=None if pitch is None else pitch * mm,
                clearances={"normal": round(d * 1.1 + 0.1, 3) * mm})


screws = st.one_of(st.sampled_from(BOLTS), own_bolts())
pitched = st.one_of(st.sampled_from(BOLTS), own_bolts(pitched=True))  # a tapped hole for it needs one


# --- the plates the screws go into or come from -----------------------------------------------------------------------

_NORMALS = {(0, 1): "+x", (0, -1): "-x", (1, 1): "+y", (1, -1): "-y", (2, 1): "+z", (2, -1): "-z"}


def _points(part, attr: str):
    """The hole mouths and their direction, as the part drilled them (unplaced: its own axes are the world's)."""
    built = evaluate(part)
    return [(a.point, a.direction) for a in hole_axes(built, getattr(part, attr))]


def plate_class(points, axis: int, face: float, sign: int, thickness: float, spec, depth):
    """A plate whose face toward the bought part lies on `face` along `axis`, the plate beyond it in direction `sign`
    (`thickness` thick), its holes `spec` (`depth` deep, or through) drilled from that face at `points` (projected on
    it)."""
    others = [i for i in range(3) if i != axis]
    lo = [min(p[i] for p in points) - 10 for i in others]
    hi = [max(p[i] for p in points) + 10 for i in others]
    size = [h - l for l, h in zip(lo, hi)]
    mid = [(l + h) / 2 for l, h in zip(lo, hi)]
    near, far = face, face + sign * thickness
    if spec.purpose == "clearance":  # drilled from the far face, toward the part: the head's on the far side
        drill_face, normal = far, _NORMALS[(axis, sign)]
    else:
        drill_face, normal = near, _NORMALS[(axis, -sign)]

    def coord(i_axis, value, rest):
        c = [0.0, 0.0, 0.0]
        c[i_axis] = value
        for i, v in zip(others, rest):
            c[i] = v
        return c

    frame_at = coord(axis, drill_face, mid)
    centre = coord(axis, min(near, far) + thickness / 2, mid)
    dims = coord(axis, thickness, size)
    at = [xyz(**dict(zip("xyz", (c * mm for c in coord(axis, drill_face, [p[i] for i in others]))))) for p in points]

    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(dims[0] * mm, dims[1] * mm, dims[2] * mm).at(
                centre[0] * mm, centre[1] * mm, (centre[2] - dims[2] / 2) * mm)
            self.face = Datum.frame(at=tuple(c * mm for c in frame_at), normal=normal)
            self.holes = (Holes(spec, depth * mm, at=at) if depth is not None else Holes(spec, at=at)).through(
                self.face)

    return Plate


def _check(result, prefix: str):
    found = [c for c in result.checks if c.name.startswith(prefix)]
    assert len(found) == 1, [(c.name, c.status) for c in result.checks]
    return found[0]


def _dummy_tapped(screw):
    class Taps(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 10 * mm)
            self.taps = Holes(hole.tapped(screw), 8 * mm).through(self.slab.top)

    return Taps().record().taps


def _dummy_clearance(screw):
    class Lid(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 5 * mm)
            self.holes = Holes(hole.clearance(screw)).through(self.slab.top)

    return Lid().record().holes


# --- every catalogue spec: its stated holes are its spec's ------------------------------------------------------------


@pytest.mark.parametrize("s", [pytest.param(s, id=s.label, marks=pytest.mark.xfail(
    strict=True, reason="R1 final review M2: drilled from the mounting face (the heads under it)")) if s.m2 else
    pytest.param(s, id=s.label) for s in STATED])
def test_every_stated_hole_is_its_specs_drilled_from_the_heads_side(s):
    """The hole's spec is the maker's: its own screw, the spec's diameter and counterbore; each mouth on the head's
    plane, drilled into the material; screw_fits with its own screw and reach take it."""
    part = s.make().record()
    holes = getattr(part, s.attr)
    spec = holes.spec
    assert spec is not None and spec.purpose == "clearance" and spec.fit == "stated", spec
    assert spec.item is s.screw and _v(spec.bore_d) == pytest.approx(s.bore, abs=1e-9)
    if s.cbore is None:
        assert spec.seat is None
    else:
        assert spec.seat == "counterbore" and _v(spec.seat_length) == pytest.approx(s.cbore[1], abs=1e-9)
        assert _v(spec.segments[0].d) == pytest.approx(s.cbore[0], abs=1e-9)
    found = _points(s.make(), s.attr)
    for point, direction in found:
        assert point[s.axis] == pytest.approx(s.head, abs=1e-6), (point, s.head)
        assert direction[s.axis] == pytest.approx(s.sign, abs=1e-9), direction
    plane = [tuple(p[i] for i in range(3) if i != s.axis) for p, _ in found]
    if s.count is not None:
        assert len(plane) == s.count, plane
    if s.radius is not None:
        assert all(math.hypot(*p) == pytest.approx(s.radius, abs=1e-6) for p in plane), (plane, s.radius)
    if s.grid is not None:
        assert sorted((round(u, 6), round(v, 6)) for u, v in plane) == sorted(
            (round(u, 6), round(v, 6)) for u, v in s.grid), plane
    assert screw_fits(s.screw, 30 * mm, through=holes, into=_dummy_tapped(s.screw)) is not None
    assert reach(holes) is not None


# --- screw_fits' declaration: any screw against the spec's hole -----------------------------------------------------


@budget(60)
@given(st.sampled_from(STATED), pitched, st.floats(1, 60).map(lambda x: round(x, 1)))
def test_screw_fits_through_a_stated_hole_is_refused_iff_the_screw_does_not_pass_or_bear(s, screw, length):
    """Refused (`bad-check-args`) iff the screw's major diameter does not pass the spec's hole, its head is no wider
    than it, or a counterbore's screw has another kind of head; never any other exception."""
    holes = getattr(s.make().record(), s.attr)
    into = _dummy_tapped(screw)
    try:
        screw_fits(screw, length * mm, through=holes, into=into)
    except ModelError as err:
        assert err.code == "bad-check-args", err
        assert not passes_stated(screw, s), f"refused a screw that fits: {err.message}"
        return
    assert passes_stated(screw, s), f"{screw.name} (d {screw.d}, head {screw.head_d} {screw.head}) accepted " \
                                    f"through {s.label}'s {s.bore}mm hole"


@budget(60)
@given(st.sampled_from(TAPPED), screws, st.floats(1, 60).map(lambda x: round(x, 1)))
def test_screw_fits_into_a_bought_tapped_hole_is_refused_iff_the_thread_differs(t, screw, length):
    """Into a bought part's tapped hole: refused iff the screw is not its tap's thread (another diameter or pitch)."""
    taps = getattr(t.make().record(), t.attr)
    assert taps.spec.purpose == "tapped" and taps.spec.item is t.tap
    try:
        screw_fits(screw, length * mm, through=_dummy_clearance(screw), into=taps)
    except ModelError as err:
        assert err.code == "bad-check-args", err
        assert not same_thread(screw, t.tap), f"refused {screw.name} into {t.label}'s {t.tap.name}: {err.message}"
        return
    assert same_thread(screw, t.tap), f"{screw.name} accepted into {t.label}'s {t.tap.name}"


# --- built: the engagement past the grip ------------------------------------------------------------------------------


def _engagement(draw, d: float, deepest: float) -> float:
    """An engagement near and between the limits d and `deepest`, never within 1µm..1mm of a limit (there the
    tolerance decides)."""
    e = draw(st.one_of(st.sampled_from([d, deepest]), st.floats(d - 3, deepest + 3).map(lambda x: round(x, 2))))
    for limit in (d, deepest):
        assume(not (TOL < abs(e - limit) < 1e-3))
    return e


@st.composite
def stated_stacks(draw):
    s = draw(st.sampled_from(SOUND))
    fits = [b for b in BOLTS if passes_stated(b, s) and head_enters(b, s)]  # head_enters: the known bug's domain
    screw = draw(st.sampled_from(fits))
    d = _v(screw.d)
    gap = draw(st.sampled_from([0.0, 0.5, 2.0, 4.5]))
    depth = draw(st.floats(d, 3 * d).map(lambda x: round(x, 1)))
    assume(depth >= d)
    e = _engagement(draw, d, depth)
    return s, screw, gap, depth, e


def stated_stack(s: Stated, screw: Bolt, gap: float, depth: float, length: float):
    points = [p for p, _ in _points(s.make(), s.attr)]
    face = s.head + s.sign * (s.length + gap)
    Plate = plate_class(points, s.axis, face, s.sign, depth + 4, hole.tapped(screw), depth)

    class Stack(Assembly):
        def build(self):
            self.bought = s.make()
            self.plate = Plate()

        def checks(self):
            yield screw_fits(screw, length * mm, through=getattr(self.bought, s.attr), into=self.plate.holes)
            yield reach(getattr(self.bought, s.attr), desk=False)

    return Stack()


@budget(12)
@given(stated_stacks())
def test_a_screw_through_a_stated_hole_engages_its_length_less_the_specs_grip(stack):
    """Built: the screw passes iff it engages 1·d to the tapped depth past the spec's grip (its thickness and the gap,
    less the counterbore or plus a flat head's height), and reports that engagement; reach reads the holes."""
    s, screw, gap, depth, e = stack
    grip = s.length + gap - bearing(screw, s)
    length = grip + e
    assume(length > 0.5)
    result = build(stated_stack(s, screw, gap, depth, length))
    c = _check(result, "screw_fits")
    d = _v(screw.d)
    assert c.passed == (d - TOL <= e <= depth + TOL), (c.message, e, d, depth)
    assert _v(c.measured) == pytest.approx(e, abs=1e-4), (c.message, e)
    if not c.passed:
        assert ("engages only" in c.message) == (e < d), c.message
    r = _check(result, "reach")  # read: a verdict, never a refusal (a long NEMA 23's body can block the key's hand)
    assert r.passed or r.code == "tool-blocked", (r.status, r.code, r.message)


@st.composite
def tapped_stacks(draw):
    t = draw(st.sampled_from(TAPPED))
    d = _v(t.tap.d)
    gap = draw(st.sampled_from([0.0, 0.5, 2.0]))
    thickness = draw(st.sampled_from([3.0, 5.0, 8.0]))
    e = _engagement(draw, d, t.depth)
    return t, gap, thickness, e


@budget(10)
@given(tapped_stacks())
def test_a_screw_into_a_bought_tapped_hole_engages_its_length_less_the_plate(stack):
    """Built: the tap's own screw through a plate's clearance hole (`thickness` thick, `gap` off the part) into the
    bought part's tapped hole passes iff it engages 1·d to the spec's tapped depth, and reports that engagement."""
    t, gap, thickness, e = stack
    screw = t.tap
    length = thickness + gap + e
    assume(length > 0.5)
    points = [p for p, _ in _points(t.make(), t.attr)]
    for _, direction in _points(t.make(), t.attr):
        assert direction[t.axis] == pytest.approx(t.sign, abs=1e-9)
    Plate = plate_class(points, t.axis, t.mouth - t.sign * gap, -t.sign, thickness, hole.clearance(screw), None)

    class Stack(Assembly):
        def build(self):
            self.bought = t.make()
            self.plate = Plate()

        def checks(self):
            yield screw_fits(screw, length * mm, through=self.plate.holes, into=getattr(self.bought, t.attr))

    c = _check(build(Stack()), "screw_fits")
    d = _v(screw.d)
    assert c.passed == (d - TOL <= e <= t.depth + TOL), (c.message, e, d, t.depth)
    assert _v(c.measured) == pytest.approx(e, abs=1e-4), (c.message, e)


# --- the known bug, pinned ------------------------------------------------------------------------------------------


@pytest.mark.xfail(strict=True, reason="a screw whose head is wider than a stated counterbore (UNC6_32's 7.09mm in "
                                       "the Keystone 728's 6.7mm) is accepted and its grip read from the "
                                       "counterbore's floor: its engagement overstated by the counterbore's depth")
def test_a_head_wider_than_the_counterbore_is_refused_or_rests_on_the_face():
    s = next(x for x in STATED if x.label == "Foot 728")
    assert passes_stated(UNC6_32, s) and not head_enters(UNC6_32, s)
    gap, depth, length = 0.0, 8.0, 12.0  # its head on the foot's face (11.1 tall): 0.9mm engaged, not 12 - 4.7 = 7.3
    try:
        screw_fits(UNC6_32, length * mm, through=getattr(s.make().record(), s.attr), into=_dummy_tapped(UNC6_32))
    except ModelError as err:  # refused at the user's line: one fix
        assert err.code == "bad-check-args"
        return
    c = _check(build(stated_stack(s, UNC6_32, gap, depth, length)), "screw_fits")
    assert _v(c.measured) == pytest.approx(length - s.length - gap, abs=1e-4), c.message  # the other fix
