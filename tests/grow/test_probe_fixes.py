"""The grown bodies after-probe's findings fixed,
each on a small cast lever grown about two stated holes (`Grow.hole`), drawn flat so its layout and its solid are made
in seconds:

1. `machined(self.body.keep[i])` on a stated hole's ring builds: the ring's faces drawn square (cylinders), the rest
   drafted; a keep's outline is split only at its corners (a ring's sampled circle has none).
2. Every face path a lint or `query` prints (`body.keep[i]`, `body.side[k]`) resolves and measures.
3. `aicad inspect` of a grown body reads the build's profile: a project's own material gives its mass.
4. A stated hole's ring holds its wall at its thinnest after the taper, and `grown_ok` reads it there, on the body as
   built (a later bore that enlarges it counted).
6. `Grow.hole(..., stock=)` casts the bore under size for the part's own `Holes` to bore after.
7. Bores and arcs are exact cones (cylinders where square), not B-splines.
8. `grown_ok`'s mass is the body's as built.
9. A load or a support in a hole's bore is refused with its own code, saying where and what holds a pin; `Grow.pin`
   holds a body free to turn about a pin.
And the help's and the lints' wording, the built-in cast aluminium, and the drawn solid kept in the solve store."""
import math
import re
import types

import numpy as np
import pytest
import shapely
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder

from aicad import Datum, Holes, Length, N, Part, Sketch, build, mm
from aicad.kits.grown import Grow
from aicad.actions import ACTIONS, run
from aicad.kits.grown.grow import GrowKeep
from aicad.core.grow_types import GrowRules
from aicad.kits.grown.grown_types import Brief2D, GrownLoop, Region
from aicad.kits.grown.kernel import check_plane, draft_outline, forms_even
from aicad.kits.grown.kernel import flange as grow_flange
from aicad.kits.grown.kernel import form as grow_form
from aicad.kits.grown.kernel.draft_outline import _corners, _joins, split_at_keeps
from aicad.kits.grown.kernel.forms_even import _end_of, _snap_loop, _sweep
from aicad.kits.grown.kernel.symmetry import SymmetryMap
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, volume, volume_props
from aicad.kernel.feature_apply import local_frame
from aicad.kernel.frames import Frame
from aicad.kits.grown.kernel import apply
from aicad.kits.grown.kernel.draft import drafted
from aicad.kernel.measure_expr import measure
from aicad.kernel.ops import extrude
from aicad.kernel.surfaces import turning_samples
from aicad.materials import DENSITY_UNIT, PROJECT, Material, Value
from aicad.paths import resolve
from aicad.profile import Profile

TAPER = 10 * math.tan(math.radians(1.0))  # mm: the cast draft's (1deg) over the lever's 10mm


class Lever(Part):
    """A cast lever, flat: a 10mm pivot hole (5mm wall) held at four points on its ring, an 8mm pin hole (4mm wall)
    55mm along, 900N down on its bore."""

    process = "cast"
    material = "grey_iron"
    thickness: Length = 10 * mm
    stock = None

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.body = Grow(
            self.plane, thickness=self.thickness,
            space=Sketch.rect(85 * mm, 30 * mm).at(27.5 * mm, 0 * mm),
            keep=[Grow.hole((0 * mm, 0 * mm), 10 * mm, wall=5 * mm, stock=self.stock),
                  Grow.hole((55 * mm, 0 * mm), 8 * mm, wall=4 * mm)],
            loads=self.loads(), supports=self.supports(), margin=3, section="flat")

    def loads(self) -> list:
        return [Grow.bearing((55 * mm, 0 * mm), 4 * mm, 900 * N, toward="-v")]

    def supports(self) -> list:
        return [Grow.fixed((x * mm, y * mm)) for x, y in ((7.5, 0), (-7.5, 0), (0, 7.5), (0, -7.5))]


class Machined(Lever):
    """The lever with its pin hole's ring machined: its bore and its ring's outer face square."""

    def build(self):
        super().build()
        self.machined(self.body.keep[1])


class Stocked(Lever):
    """The pivot cast 1mm under (stock 0.5mm), bored to its 10mm after."""

    stock = 0.5 * mm
    bore = 10 * mm

    def build(self):
        super().build()
        self.pivot_at = Datum.frame(at=(0 * mm, 0 * mm, self.thickness + 1 * mm), normal="+z")
        self.pivot = Holes(self.bore, depth=self.thickness + 2 * mm, at=[(0 * mm, 0 * mm)]).through(self.pivot_at)
        self.machined(self.pivot)


class Overbored(Stocked):
    """The pivot bored out to 12mm: its 5mm wall left 4mm."""

    bore = 12 * mm


class Pinned(Part):
    """A cast crank turning on a pin in its pivot hole (`Grow.pin`), a load down at its pin hole and the link at its
    tail pushing it down too, the other side of the pin: its moment about the pin held by the tail's contact alone."""

    process = "cast"
    material = "grey_iron"

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.body = Grow(
            self.plane, thickness=10 * mm,
            space=Sketch.rect(90 * mm, 30 * mm).at(15 * mm, 0 * mm),
            keep=[Grow.hole((0 * mm, 0 * mm), 10 * mm, wall=5 * mm),
                  Grow.hole((50 * mm, 0 * mm), 8 * mm, wall=4 * mm)],
            loads=[Grow.bearing((50 * mm, 0 * mm), 4 * mm, 600 * N, toward="-v")],
            supports=[Grow.pin((0 * mm, 0 * mm), 5 * mm), Grow.contact((-25 * mm, 0 * mm), "-v")],
            margin=3, section="flat")


def _faces(built, role, key=None):
    """The body's faces whose tags hold the Grow's `role` (and `key`)."""
    return [k.face for k, tags in built.local_body.table.faces.items()
            if any(t.role == role and (key is None or t.key == key) for t in tags)]


def _kinds(faces) -> set:
    return {BRepAdaptor_Surface(f).GetType() for f in faces}


@pytest.fixture(scope="module")
def lever():
    out = build(Lever())
    assert out.ok, str(out)
    return out


@pytest.fixture(scope="module")
def machined():
    return evaluate(Machined())


# --- 1, 7: a machined hole's ring, exact cones and cylinders ---------------------------------------------------------


def _bore(built, key: int, r: float) -> list:
    """The surface types of keep `key`'s faces on its bore (radius `r` at the plane, z 0)."""
    out = []
    for f in _faces(built, "keep", key):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cylinder and abs(s.Cylinder().Radius() - r) < 1e-6:
            out.append("cylinder")
        elif s.GetType() == GeomAbs_Cone and abs(s.Cone().RefRadius() - r) < 1e-6:
            out.append("cone")
    return out


def test_a_machined_hole_ring_grows_square_and_the_rest_drafted(machined):
    """The probe's crash (`GC_MakeArcOfCircle`): every sample of a ring's circle was taken for a corner and split the
    bore into slivers. Its bore now builds square (two half cylinders), the other drafted (two half cones)."""
    assert _bore(machined, 1, 4.0) == ["cylinder", "cylinder"]
    assert _bore(machined, 0, 5.0) == ["cone", "cone"]


def test_bores_are_cones_not_splines(lever):
    """A drafted bore is the cone it is (opening by the taper away from the plane), so `faces(type=cone)` and a
    drawing's hole callouts see it; a machined one a cylinder (above)."""
    assert _bore(lever.built, 0, 5.0) == ["cone", "cone"] and _bore(lever.built, 1, 4.0) == ["cone", "cone"]
    for f in _faces(lever.built, "keep", 0):
        s = BRepAdaptor_Surface(f)
        if s.GetType() == GeomAbs_Cone and abs(s.Cone().RefRadius() - 5.0) < 1e-6:
            assert math.degrees(abs(s.Cone().SemiAngle())) == pytest.approx(1.0, abs=1e-9)


def test_a_keeps_corners_are_its_turns_not_a_circles_samples():
    c, r0, r1 = (0.0, 0.0), 5.0, 10.0
    outer = [(r1 * math.cos(a), r1 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 145)]
    inner = [(r0 * math.cos(a), r0 * math.sin(a)) for a in np.linspace(2 * math.pi, 0, 73)]
    assert _corners(outer + inner) == []                      # a whole ring: its seam passed twice, no corner
    assert len(_corners([(0, 0), (4, 0), (4, 2), (0, 2)])) == 4
    region = Region((GrownLoop((("arc", (10.0, 0.0), (-10.0, 0.0), c, True),
                                ("arc", (-10.0, 0.0), (10.0, 0.0), c, True))),), ())
    brief = Brief2D(space=(), keep=(tuple(outer + inner),), avoid=(), cases=(), supports=(), thickness=1.0)
    assert split_at_keeps(region, brief) == region            # nothing to split: no slivers


def test_a_run_over_half_a_turn_keeps_its_direction():
    """A hole's run of segments whose middle one ends past half a turn from its start was read clockwise by its
    middle point alone: the snapped arc then ran the long way round, through the body (an invalid face)."""
    c = (0.0, 0.0)

    def arc(a0, a1):
        return ("arc", (math.cos(math.radians(a0)), math.sin(math.radians(a0))),
                (math.cos(math.radians(a1)), math.sin(math.radians(a1))), c, a1 > a0)

    assert math.degrees(_sweep([arc(-80, 100), arc(100, 123)], c)) == pytest.approx(203)
    assert math.degrees(_sweep([arc(123, 100), arc(100, -80)], c)) == pytest.approx(-203)


# --- 5: inside corners at the casting fillet ---------------------------------------------------------------------------


@pytest.mark.parametrize("thickness", [8.0, 10.0, 12.0, 20.0, 40.0])
def test_a_flanged_pockets_floor_fillet_is_never_under_the_inside_radius(thickness):
    """The probe's pocket floors were filleted to 0.8 x a 3mm pocket's depth, 2.4mm, under the casting's 3mm (the
    cast-inside-corner lint). Now every fillet tried is at least the inside radius and every pocket tried deep enough
    for the largest."""
    rules = GrowRules(min_member=4.0, min_gap=4.0, inside_r=3.0, outside_r=1.5, tension=190.0, compression=190.0,
                      modulus=72000.0, taper_deg=1.0)
    brief = Brief2D(space=(), keep=(), avoid=(), cases=(), supports=(), thickness=thickness)
    assert min(apply.FILLET_STEPS) >= 1.0
    for c in grow_flange.candidates(brief, rules):
        assert grow_flange.FLOOR_FILLET * grow_flange.depth(brief, c) >= max(apply.FILLET_STEPS) * rules.inside_r


def test_a_line_run_on_from_a_machined_keep_is_named_by_it():
    """The engine's cam cap: its seat line runs on past the machined column's corner, drawn square (the mill crosses
    the plane), so it is named by the keep too and `machined(g.keep[0])` leaves it out of the draft lint."""
    loop = GrownLoop((("line", (0.0, 0.0), (10.0, 0.0)), ("line", (10.0, 0.0), (14.0, 0.0)),
                      ("arc", (14.0, 0.0), (0.0, 0.0), (7.0, 0.0), True)))
    region = Region((loop,), ())
    assert draft_outline.run_on_keeps(region, {0: (0,)}, {0}) == {0: (0,), 1: (0,)}
    assert draft_outline.run_on_keeps(region, {0: (0,)}, set()) == {}
    assert draft_outline._run_on(region, {0}) == frozenset({0, 1})


# --- 2: face paths ----------------------------------------------------------------------------------------------------


def test_every_printed_face_path_resolves_and_measures(lever):
    part = lever.built.part
    keep = resolve(part, "lever.body.keep[1]")
    side = resolve(part, "lever.body.side[3]")
    assert (keep.role, keep.key, side.role, side.key) == ("keep", 1, "side", 3)
    for expr in ("lever.body.keep[0].area", "lever.body.side[3].area", "body.keep[1].area"):
        out = measure(lever, expr)
        assert "error" not in out and out["value"]["unit"] == "mm2" and out["value"]["value"] > 0, out
    out = measure(lever, "lever.body.keep[2].area")
    assert out["error"]["code"] == "unknown-path" and "keep[0] to keep[1], not keep[2]" in out["error"]["message"]
    out = measure(lever, "lever.body.start[1].area")
    assert "only an operation's side" not in out["error"]["message"]
    assert "a Grow's keep[i] or side[k]" in out["error"]["message"]


# --- 3, 8: inspect under the project's profile, the mass as built ---------------------------------------------------


def test_inspect_reads_a_project_material_and_the_mass_as_built():
    """The probe's `unknown-material`: inspect's grown detail read `active_profile()` outside the build's."""
    own = Material("lever_iron", PROJECT, extends="grey_iron", values={"density": Value(7.0, DENSITY_UNIT)})
    part = type("Own", (Lever,), {"material": "lever_iron"})()
    out = build(part, Profile(materials={"lever_iron": own}))
    assert out.ok, str(out)
    got = run(ACTIONS["inspect"], out, {"path": "own.body"})
    assert "error" not in got, got
    mass = float(got["node"]["grown"]["mass"].rstrip("g"))
    assert mass == pytest.approx(volume_props(out.built.local_body.shape).Mass() * 7.0 / 1000, rel=1e-3)


def test_grown_ok_gives_the_mass_as_built(lever):
    [check] = [c for c in lever.checks if c.name.startswith("grown_ok")]
    mass = float(re.search(r"mass ([\d.]+)g as built", check.message).group(1))
    assert mass == pytest.approx(volume_props(lever.built.local_body.shape).Mass() * 7.20 / 1000, rel=1e-3)


# --- 4, 6: the rings' walls at the taper's thinnest; stock and a later bore --------------------------------------------


def test_a_rings_wall_is_held_at_its_thinnest_after_the_taper():
    keep = GrowKeep("hole", inner=5.0)
    assert apply.hole_ring(keep, 4.0, TAPER, False) == pytest.approx((5.0, 5.0 + TAPER + 4.0 + TAPER))
    assert apply.hole_ring(keep, 4.0, TAPER, True) == pytest.approx((5.0, 9.0 + TAPER))   # machined: the bore square
    stocked = GrowKeep("hole", inner=5.0, stock=0.5)
    assert apply.hole_ring(stocked, 4.0, TAPER, False) == pytest.approx((4.5, 5.0 + 4.0 + TAPER))


def test_grown_ok_reads_the_rings_drafted_wall_and_the_lint_agrees(lever):
    [check] = [c for c in lever.checks if c.name.startswith("grown_ok")]
    walls = [float(w) for w in re.findall(r"hole \d wall ([\d.]+)mm", check.message)]
    assert walls == pytest.approx([5.0, 4.0], abs=check_plane.WALL_TOL)
    assert not [d for d in lever.diagnostics if d.code == "cast-thin-wall"], lever.diagnostics


def test_a_stocked_bore_is_bored_after_and_its_wall_read_from_the_bore_as_built():
    """Cast 9mm and bored 10mm: no `no-effect`, the wall read from the bore as finished (5mm); bored out to 12mm the
    same ring is left 4mm, and grown_ok fails naming the hole."""
    done = build(Stocked())
    assert done.ok, str(done)
    [check] = [c for c in done.checks if c.name.startswith("grown_ok")]
    assert check.status == "pass", check.message
    assert float(re.search(r"hole 0 wall ([\d.]+)mm", check.message).group(1)) == pytest.approx(5.0, abs=0.02)
    over = build(Overbored())
    [check] = [c for c in over.checks if c.name.startswith("grown_ok")]
    assert check.status == "fail" and "hole 0 at (0.0, 0.0) has a least wall of 4.00mm, under its 5mm" in \
        check.message, check.message


# --- 9: refusals and Grow.pin ---------------------------------------------------------------------------------------


class LoadInBore(Lever):
    def loads(self) -> list:
        return [Grow.force((0 * mm, 0 * mm), (0 * N, -900 * N))]


class HeldInBore(Lever):
    def supports(self) -> list:
        return [Grow.fixed((0 * mm, 0 * mm))]


class LoadOutside(Lever):
    def loads(self) -> list:
        return [Grow.force((200 * mm, 0 * mm), (0 * N, -900 * N))]


@pytest.mark.parametrize("part, code, said", [
    (LoadInBore, "grow-load-outside", ("in the bore of stated hole 0", "Grow.bearing(centre, r")),
    (HeldInBore, "grow-support-outside", ("in the bore of stated hole 0", "Grow.pin(centre, r)")),
    (LoadOutside, "grow-load-outside", ("lies outside the space",)),
])
def test_a_misplaced_load_or_support_is_refused_saying_where_and_what_holds_a_pin(part, code, said):
    out = build(part())
    [error] = [d for d in out.diagnostics if d.code.startswith("grow-")]
    assert error.code == code and all(x in error.message for x in said), error.message


def test_a_pinned_crank_turns_on_its_pin():
    """`Grow.pin` holds the body by four outward contacts on the pin's circle: no moment about it, so the tail's
    contact holds the crank's moment, and grown_ok passes it."""
    out = build(Pinned())
    assert out.ok, str(out)
    [check] = [c for c in out.checks if c.name.startswith("grown_ok")]
    assert check.status == "pass", check.message
    f = out.built.part.body
    brief, _ = apply.brief_of(f, lambda ref: local_frame(out.built.local_body, out.built.datums, ref, f,
                                                        out.built.roles))
    pins = [(p, fixes) for p, fixes in brief.supports if fixes in ("u+", "v+", "u-", "v-") and math.hypot(*p) < 6]
    assert sorted(fixes for _, fixes in pins) == ["u+", "u-", "v+", "v-"]
    assert all(math.hypot(*p) == pytest.approx(5.0) for p, _ in pins)


# --- the reply's words: what governs, an unjudged edge Kt --------------------------------------------------------------


def test_a_body_far_above_its_margin_says_what_set_its_size(lever):
    [check] = [c for c in lever.checks if c.name.startswith("grown_ok")]
    assert "far above 3" in check.message and "min_member governs" in check.message, check.message
    assert "edge Kt" in check.message, check.message


# --- the store: the drawn solid and the layout kept --------------------------------------------------------------------


def test_the_drawn_solid_is_kept_so_a_rebuild_does_not_make_it_again(lever, monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("drawn again")

    monkeypatch.setattr(apply, "drafted", refused)
    again = evaluate(Lever())
    assert volume(again.local_body.shape) == pytest.approx(volume(lever.built.local_body.shape), rel=1e-9)


class Failing(Lever):
    """The lever with a later feature that fails: a second cut of the bore the Grow already cut (`no-effect`)."""

    def build(self):
        super().build()
        self.again_at = Datum.frame(at=(0 * mm, 0 * mm, 11 * mm), normal="+z")
        self.again = Holes(10 * mm, depth=12 * mm, at=[(0 * mm, 0 * mm)]).through(self.again_at)


def test_a_failed_later_feature_costs_no_new_layout_or_solid(lever, monkeypatch):
    """The probe's 1m39s after a failed `Holes`: the layout and the drawn solid are read back from the store, so a
    build whose later feature fails, and the next one, make neither again."""
    def refused(*args, **kwargs):
        raise AssertionError("laid out or drawn again")

    monkeypatch.setattr(apply, "_memo", {})
    monkeypatch.setattr(apply.grow_layout, "layout", refused)
    monkeypatch.setattr(apply, "drafted", refused)
    out = build(Failing())
    assert [d.code for d in out.diagnostics if d.level == "error"] == ["no-effect"], out.diagnostics


# --- the help and the lints' wording, the built-in cast aluminium ------------------------------------------------------


def test_the_compression_ratio_is_said_to_be_grey_irons_alone():
    from aicad.kits.cast.cast_rules import (
        compression_ratio,
        fillet_citation,
        grow_text,
        wall_citation,
    )

    assert "for grey iron the" in grow_text() and "any other cast metal" in grow_text()
    assert compression_ratio("aluminium_a356") == 1.0
    assert "grey iron" in wall_citation("grey_iron") and "grey iron" not in wall_citation("aluminium_a356")
    assert "Bowmanville" not in fillet_citation("aluminium_a356")


def test_cast_aluminium_is_built_in_with_its_sources():
    from aicad.strength.data import material

    a356 = material("aluminium_a356")
    assert (a356.e.value, a356.yield_.value) == (72400.0, 190.0)
    assert "EN 1706" in a356.yield_.source.where and a356.yield_.source.url
    assert a356.e.source.url and "unread" not in (a356.e.source.note or "") + (a356.yield_.source.note or "")


def test_the_grow_help_tells_stock_and_pin():
    from aicad.kits.grown.help import grow_text

    text = grow_text()
    for said in ("stock=", "Grow.pin(centre, r)", "grow-support-outside", "as built"):
        assert said in text, said


def _ell(r: float) -> Region:
    """An L, its inside corner an arc of radius `r` (the body on its outside: clockwise on the counter-clockwise loop)."""
    segs = (("line", (0.0, 0.0), (20.0, 0.0)), ("line", (20.0, 0.0), (20.0, 10.0)),
            ("line", (20.0, 10.0), (10.0 + r, 10.0)), ("arc", (10.0 + r, 10.0), (10.0, 10.0 + r), (10.0 + r, 10.0 + r), False),
            ("line", (10.0, 10.0 + r), (10.0, 20.0)), ("line", (10.0, 20.0), (0.0, 20.0)),
            ("line", (0.0, 20.0), (0.0, 0.0)))
    return Region((GrownLoop(segs),), ())


@pytest.mark.parametrize(("r", "is_tight"), [(0.9, True), (2.95, True), (2.99, False), (3.0, False), (5.0, False)])
def test_an_evened_fit_with_an_inside_arc_under_the_casting_fillet_is_tight(r, is_tight):
    rules, brief = types.SimpleNamespace(inside_r=3.0), types.SimpleNamespace(holes=())
    assert forms_even.tight(_ell(r), brief, rules) is is_tight
    # a stated hole's bore is a bore, not an inside corner; a process with no inside radius has none
    bore = types.SimpleNamespace(holes=(((10.0 + r, 10.0 + r), r, None),))
    assert not forms_even.tight(_ell(r), bore, rules)
    assert not forms_even.tight(_ell(r), brief, types.SimpleNamespace(inside_r=0.0))


def test_a_degenerate_arc_samples_to_a_bounded_count():
    """A near-parallel solve's arc (radius 1e9 over a few mm: the fuzz's 419 GiB linspace) is sampled at most
    `SAMPLES_MAX` + 1 points, its ends exact."""
    arc = ("arc", (0.0, 0.0), (5.0, 0.0), (2.5, -1e9), False)
    pts = grow_form.segment_points(arc, 0.01)
    assert len(pts) <= grow_form.SAMPLES_MAX + 1
    assert tuple(pts[0]) == (0.0, 0.0) and tuple(pts[-1]) == (5.0, 0.0)
    big = ("arc", (0.0, 1e9), (1e9, 0.0), (0.0, 0.0), False)   # three quarters of a turn of radius 1e9
    assert len(grow_form.segment_points(big, 0.01)) == grow_form.SAMPLES_MAX + 1
    assert len(grow_form.segment_points(("line", (0.0, 0.0), (1e12, 0.0)), 0.01)) == grow_form.SAMPLES_MAX + 1


def test_a_tight_inside_arc_is_opened_to_the_inside_radius():
    rules, brief = types.SimpleNamespace(inside_r=3.0), types.SimpleNamespace(holes=())
    region = forms_even.opened(_ell(0.9), brief, rules)
    assert not forms_even.tight(region, brief, rules)
    arcs = [s for s in region.outer[0].segments if s[0] == "arc"]
    assert len(arcs) == 1 and math.isclose(math.dist(arcs[0][1], arcs[0][3]), 3.0)
    assert np.allclose(arcs[0][1], (13.0, 10.0)) and np.allclose(arcs[0][2], (10.0, 13.0))
    # the loop still closes: each segment ends where the next starts
    segs = region.outer[0].segments
    assert all(np.allclose(a[2], b[1]) for a, b in zip(segs, segs[1:] + segs[:1]))


def test_a_jog_in_a_fit_is_opened_over_its_two_arcs():
    """The bell crank's fit: a line, a 0.1mm arc of r 0.886 inside, another out, a line 3deg off the first (an
    S-bend of the fit, under the casting's fillet): the fillet of the inside radius runs over both arcs."""
    a = ("line", (8.886, -10.042), (35.60699057026908, -5.133001453825674))
    jog_in = ("arc", a[2], (35.707, -5.12), (35.767, -6.005), False)
    jog_out = ("arc", (35.707, -5.12), (35.807, -5.11), (35.597, -3.523), True)
    b = ("line", (35.807, -5.11), (42.837, -4.183))
    segs = (("line", (0.0, 0.0), a[1]), a, jog_in, jog_out, b, ("line", b[2], (0.0, 0.0)))
    rules, brief = types.SimpleNamespace(inside_r=3.0), types.SimpleNamespace(holes=())
    region = Region((GrownLoop(segs),), ())
    assert forms_even.tight(region, brief, rules)
    opened = forms_even.opened(region, brief, rules)
    out = opened.outer[0].segments
    assert not forms_even.tight(opened, brief, rules) and len(out) == len(segs) - 1
    assert all(np.allclose(p[2], q[1]) for p, q in zip(out, out[1:] + out[:1]))


@pytest.mark.parametrize("miss", [-1e-9, 0.0, 1e-12, 1e-9])
def test_circles_made_to_touch_meet_when_rounding_leaves_them_a_hair_apart(miss):
    # the engine's front cam cap on GitHub's runners: its fillet's far circle, made to touch the bore's,
    # missed it by a rounding there and the drafted sides "did not meet"
    from aicad.kits.grown.kernel.draft_outline import _crossings

    big = ("C", np.array([0.0, 0.0]), 12.831646233636132)
    centre = np.array([13.95116302, 1.16835377])
    r = float(np.linalg.norm(centre)) - big[2] + miss  # miss > 0 overlaps; < 0 stands off
    found = _crossings(big, ("C", centre, r))
    touch = centre / np.linalg.norm(centre) * big[2]
    assert found and all(np.linalg.norm(p - touch) < 1e-3 for p in found)
    line = ("L", np.array([0.0, big[2] - miss]), np.array([1.0, 0.0]))  # a line grazing the circle's top
    found = _crossings(line, big)
    assert found and all(np.linalg.norm(p - [0.0, big[2]]) < 1e-3 for p in found)


def test_circles_or_a_line_clear_of_a_circle_do_not_meet():
    from aicad.kits.grown.kernel.draft_outline import _crossings

    big = ("C", np.array([0.0, 0.0]), 10.0)
    assert _crossings(big, ("C", np.array([12.0, 0.0]), 1.0)) == []
    assert _crossings(("L", np.array([0.0, 10.001]), np.array([1.0, 0.0])), big) == []


@pytest.mark.parametrize("ccw", [True, False])
@pytest.mark.parametrize("first", [True, False])
def test_a_round_beside_a_machined_side_keeps_its_draft_up_to_a_step(ccw, first):
    """A rounding (`ccw`) or a fillet running on tangent from a machined side was drawn to a far circle, or a crossing,
    that kept the outline smooth: it had no draft at all where it met the side (the engine's cam caps and mount
    brackets). It is offset as the rest is, and the machined side's far end stands proud of it: one step, whichever
    comes first round the loop."""
    r, d = 6.0, 0.35
    centre = (0.0, r if ccw else -r)     # the machined side runs along the x axis, the body on its left (y over 0)
    turn = 1 if ccw else -1

    def on(x):
        return (x, turn * (r - math.sqrt(r * r - x * x)))

    if first:
        segs, ds = [("line", (-20.0, 0.0), (0.0, 0.0)), ("arc", (0.0, 0.0), on(5.0), centre, ccw)], [0.0, d]
    else:
        segs, ds = [("arc", on(-5.0), (0.0, 0.0), centre, ccw), ("line", (0.0, 0.0), (20.0, 0.0))], [d, 0.0]
    square, cast = _joins(segs, ds)[1] if first else _joins(segs, ds)[1][::-1]
    assert square == pytest.approx((0.0, 0.0)) and cast == pytest.approx((0.0, d))
    assert math.dist(cast, centre) == pytest.approx(r - turn * d)


# --- 6: what a crumb of the outline makes of its neighbours (#159, #160, #161) -------------------------------------------


def _closed(segments) -> bool:
    return all(math.dist(_end_of(a, True), _end_of(b, False)) < 1e-9
               for a, b in zip(segments, segments[1:] + segments[:1]))


def test_a_stub_across_a_hole_s_circle_is_no_circle():
    """A 0.02mm line across the circle's line was projected onto one point of it, and drawn as the whole circle."""
    stub = GrownLoop((("line", (10.0, 0.0), (10.02, 0.0)), ("line", (10.02, 0.0), (20.0, 0.0)),
                      ("line", (20.0, 0.0), (20.0, 10.0)), ("line", (20.0, 10.0), (10.0, 0.0))))
    assert _snap_loop(stub, [((0.0, 0.0), 10.0)]).segments == (
        ("line", (10.0, 0.0), (20.0, 0.0)), ("line", (20.0, 0.0), (20.0, 10.0)), ("line", (20.0, 10.0), (10.0, 0.0)))


@pytest.mark.parametrize("sweep", [90, 270])
def test_a_spline_on_a_hole_s_circle_is_drawn_as_its_arc(sweep):
    """A spline's first and last points are read as a line's or an arc's ends are: it raised a TypeError."""
    at = [math.radians(sweep * k / 24) for k in range(25)]
    points = tuple((10.0 * math.cos(a), 10.0 * math.sin(a)) for a in at)
    loop = GrownLoop((("spline", points, False), ("line", points[-1], (30.0, 30.0)), ("line", (30.0, 30.0), points[0])))
    segments = _snap_loop(loop, [((0.0, 0.0), 10.0)]).segments
    assert segments[0][0] == "arc" and segments[0][4] and _closed(segments)
    assert math.degrees(_sweep(segments[:1], (0.0, 0.0))) == pytest.approx(sweep)


def test_a_run_right_round_a_hole_is_its_whole_circle():
    points = tuple((10.0 * math.cos(math.radians(a)), 10.0 * math.sin(math.radians(a))) for a in range(90, 450, 15))
    loop = GrownLoop((("spline", points, True), ("line", points[0], (0.0, 15.0)), ("line", (0.0, 15.0), points[0])))
    segments = _snap_loop(loop, [((0.0, 0.0), 10.0)]).segments
    assert [s[0] for s in segments] == ["arc", "arc", "line", "line"] and _closed(segments)
    assert math.degrees(_sweep(segments[:2], (0.0, 0.0))) == pytest.approx(360)


def test_a_line_of_no_length_is_left_out_of_the_tidied_loop():
    """It was taken for a spline, and the crumb beside it made it a malformed one."""
    corner = ("line", (10.0, 0.0), (10.0, 0.0))
    segs = [("line", (10.0, 0.0), (10.0005, 0.0)), ("line", (10.0005, 0.0), (10.0, 10.0)),
            ("line", (10.0, 10.0), (0.0, 10.0)), ("line", (0.0, 10.0), (10.0, 0.0)), corner]
    out = grow_form._tidy(segs)
    assert [s[0] for s in out] == ["line"] * 3 and _closed(out)


def test_an_empty_region_is_nothing_drawn_whatever_its_symmetry(monkeypatch):
    mirror = types.SimpleNamespace(maps=[SymmetryMap((0.0, 0.0), 0.0, mirror=True)])
    monkeypatch.setattr(grow_form, "brief_symmetry", lambda brief, rules: mirror)
    assert grow_form._symmetric(shapely.Polygon(), None, None, shapely.Polygon()).is_empty


# --- 7: a drafted body's floor fillets and side planes (#171) ------------------------------------------------------------


_FLAT = Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
_CORNERS = ((0.0, 0.0), (10.0, 0.0), (20.0, 0.0), (20.0, 20.0), (0.0, 20.0))
_SQUARE = Region((GrownLoop(tuple(("line", a, b) for a, b in zip(_CORNERS, _CORNERS[1:] + _CORNERS[:1]))),), ())


@pytest.mark.parametrize("square", [0, 1])
def test_a_side_beside_a_machined_step_keeps_its_own_plane(square):
    """The step where a square side runs on drafted is a triangle tagged as the square side's: its plane took the
    side's place, whichever OpenCascade listed last."""
    sf = apply.region_face("g", _SQUARE, _FLAT)
    solid = drafted("g", _SQUARE, _FLAT, sf.edges, sf.face, 10.0, 2.0, "grow", square=frozenset({square}))
    faces = [k.face for k, tags in solid.table.faces.items() if any(t.key == square and t.role == "side" for t in tags)]
    assert len(faces) == 2
    [frame] = [f for tag, f in solid.frames.items() if tag.role == "side" and tag.key == square]
    assert frame.n == pytest.approx((0.0, -1.0, 0.0)) and frame.origin[0] == pytest.approx(5.0 + 10 * square, abs=0.5)


def test_a_floor_fillet_opencascade_throws_on_is_tried_at_the_next_radius(monkeypatch):
    box = extrude("g", apply.region_face("g", _SQUARE, _FLAT), 10.0)
    real, radii = apply.BRepFilletAPI_MakeFillet, []

    class Throws(real):
        def Add(self, r, edge):
            radii.append(r)
            super().Add(r, edge)

        def Build(self):
            if max(radii) == 1.0:
                raise RuntimeError("Standard_Failure")
            super().Build()

    monkeypatch.setattr(apply, "BRepFilletAPI_MakeFillet", Throws)
    assert is_valid(apply._floor_filleted("g", box, 1.0, "grow"))
    assert sorted(set(radii)) == [1.0, apply.FILLET_STEPS[1]]


def test_every_cast_side_of_a_drafted_body_leans_by_its_taper():
    """A machined side between two roundings: every other side leans by the taper all over, the roundings from the edge
    where they meet it. Only the machined side and its steps stand square."""
    at = ((4.0, 0.0), (16.0, 0.0), (20.0, 4.0), (20.0, 20.0), (0.0, 20.0), (0.0, 4.0))
    segs = (("line", at[0], at[1]), ("arc", at[1], at[2], (16.0, 4.0), True), ("line", at[2], at[3]),
            ("line", at[3], at[4]), ("line", at[4], at[5]), ("arc", at[5], at[0], (4.0, 4.0), True))
    region, taper = Region((GrownLoop(segs),), ()), 2.0
    sf = apply.region_face("g", region, _FLAT)
    solid = drafted("g", region, _FLAT, sf.edges, sf.face, 10.0, taper, "grow", square=frozenset({0}))
    leans = {}
    for key, tags in solid.table.faces.items():
        [tag] = tags
        if tag.role != "side":
            continue
        _, normals, inside = turning_samples(key.face)
        leans.setdefault(tag.key, []).extend(math.degrees(math.asin(n[2])) for n in normals[inside])
    assert set(leans) == set(range(6)) and all(lean == pytest.approx(0.0, abs=1e-6) for lean in leans[0])
    assert all(lean == pytest.approx(taper, abs=1e-6) for k in range(1, 6) for lean in leans[k])
