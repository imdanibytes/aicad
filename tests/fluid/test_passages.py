"""`fluid.passages_ok` and `fluid.walls_ok` on a small assembly (the hose valve's checks): a brass tube, open at the bottom
(the inlet) and plugged at the top by a piston with two O-rings in glands; a side port through the wall. The chamber
joins the inlet and the side port and is sealed; without the O-rings it leaks through the plug's 0.05mm gap; the
plug moved down until its rings straddle the side port shuts it off; a thin tube fails `walls`."""
import pytest

from aicad import Assembly, Datum, Holes, Length, Part, Revolve, SignedLength, Sketch, build, mm
from aicad.core.graph import ModelError
from aicad.kits import fluid
from aicad.profile import Profile

GLAND = fluid.Gland(fluid.oring(17.4 * mm, 2 * mm), "piston", 20 * mm)


def section(points):
    return Sketch.polygon(points=[(r * mm, z * mm) for r, z in points])


class Tube(Part):
    """A tube Ø20 inside, z 0 to 50, `wall` thick; a Ø3 side port at z 20. Ports: `inlet` (its bottom, n -z) and
    `side` (the port's mouth, n +x)."""

    process = "turn"
    material = "brass"
    wall: Length = 5 * mm

    def build(self):
        self.axial = Datum.axial("+z")
        r = 10 + self.wall.value
        self.body = Revolve(section([(10, 0), (r, 0), (r, 50), (10, 50)]).on(self.axial))
        self.side_at = Datum.frame(at=(r * mm, 0 * mm, 20 * mm), normal="+x")
        self.side_hole = Holes(3 * mm).through(self.side_at)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("inlet", self.inlet_at)
        self.port("side", self.side_at)
        self.allow("turn-off-axis", on=self.side_hole, reason="a test")


class Plug(Part):
    """A plug in the tube's top, z 30 to 55, its glands' grooves at z 33 and 40."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        r = GLAND.part_d.value / 2
        self.body = Revolve(section([(0, 30), (r, 30), (r, 55), (0, 55)]).on(self.axial))
        self.groove = Revolve(GLAND.section(33 * mm).on(self.axial), cut=True)
        self.upper = Revolve(GLAND.section(40 * mm).on(self.axial), cut=True)


class Pipe(Assembly):
    wall: Length = 5 * mm
    ring: SignedLength = 1 * mm  # 0: no O-ring
    shift: Length = 0 * mm  # the plug moved down in passages' second check
    pressure: Length = 15 * mm  # bar, as a length for a parameter

    def build(self):
        self.tube = Tube(wall=self.wall)
        self.plug = Plug()
        if self.ring.value:
            self.o_ring = fluid.ORing(GLAND, 33 * mm)
            self.upper_ring = fluid.ORing(GLAND, 40 * mm)

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.side, 6 * mm)
        yield fluid.passages_ok(inlet, side)
        if self.shift.value:
            down = (0 * mm, 0 * mm, -self.shift)
            yield fluid.passages_ok(inlet, side, joined=(), apart=[("inlet", "side")],
                                 moved={self.plug: down, self.o_ring: down, self.upper_ring: down})
        yield fluid.walls_ok(inlet, side, pressure=self.pressure.value * fluid.bar)


def _checks(**params):
    result = build(Pipe(**params), Profile(process="turn"), level="heavy")  # the chambers and walls: check levels
    return {c.name: c for c in result.checks}


def test_the_chamber_joins_the_openings_and_is_sealed():
    checks = _checks()
    joined = checks["passages(inlet, side)"]
    assert joined.status == "pass", joined.message
    assert "inlet and side: " in joined.message and "wetting tube, plug, o_ring;" in joined.message
    walls = checks["walls at 15bar"]
    assert walls.status == "pass", walls.message
    assert "tube 5.00mm" in walls.message and "a cylinder of bore r 10.0mm" in walls.message
    # Lamé at r 10 and 15: 1.5 (225 + 100) / (225 - 100) = 3.9MPa
    assert "3.9MPa against 50MPa (brass 200MPa / 4)" in walls.message


def test_without_its_o_ring_it_leaks():
    joined = _checks(ring=0 * mm)["passages(inlet, side)"]
    assert joined.status == "fail"
    assert "opening inlet's chamber reaches the outside air" in joined.message


def test_the_plug_moved_past_the_side_port_shuts_it():
    shut = _checks(shift=18 * mm)["passages(inlet, side) shut"]
    assert shut.status == "pass", shut.message
    assert "(moved: plug by (0, 0, -18)mm, o_ring by (0, 0, -18)mm, upper_ring by (0, 0, -18)mm)" in shut.message
    open_ = _checks(shift=1 * mm)["passages(inlet, side) shut"]
    assert open_.status == "fail" and "inlet and side share a chamber" in open_.message


def test_a_thin_wall_fails_at_its_pressure():
    walls = _checks(wall=0.3 * mm, pressure=100 * mm)["walls at 100bar"]
    assert walls.status == "fail"
    assert "tube's wall is 0.30mm" in walls.message and "a thicker wall" in walls.message


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.opening("inlet", 10 * mm), "frame port"),
    (lambda: fluid.passages_ok(), "at least one opening"),
    (lambda: fluid.walls_ok(pressure=1 * fluid.bar), "at least one opening"),
])
def test_refusals(call, words):
    with pytest.raises(ModelError, match=words):
        call()


# --- a leak placed (plan item 14, the valve's finding 7) --------------------------------------------------------------


def test_a_leak_is_traced_to_its_gap():
    joined = _checks(ring=0 * mm)["passages(inlet, side)"]
    assert "its way out narrows to 0.05mm between tube and plug at (-9.98, 0, 30.29)mm" in joined.message
    assert "see it: render --highlight diagnostics --section xz:0" in joined.message
    trail = joined.trail
    assert trail[0] == pytest.approx((0, 0, 0.8))  # the inlet's probe, 0.8mm inside its mouth
    assert trail[-1][2] > 55 + 2.9  # out past the plug's top, into the air round the bodies
    assert 9.9 < abs(joined.location[0]) < 10.0 and 30 <= joined.location[2] <= 55  # in the plug's gap
    # the side port leaks into the same air: traced once
    assert joined.message.count("narrows to") == 1
    # fluids round two: no seal near the gap names it an open one
    assert "no seal there: a gap left open (a groove without its ring" in joined.message


def test_an_open_passage_is_traced_between_its_openings():
    open_ = _checks(shift=1 * mm)["passages(inlet, side) shut"]
    assert open_.trail[0] == pytest.approx((0, 0, 0.8))
    assert open_.trail[-1][0] == pytest.approx(15 - 0.8, abs=1e-6)  # the side port's probe, 0.8mm inside its mouth


def test_a_sealed_chamber_has_no_trail():
    joined = _checks()["passages(inlet, side)"]
    assert joined.trail == () and "narrows" not in joined.message


def test_the_trail_is_kept_by_the_check_cache():
    from aicad.verdicts import dump_check, load_check

    joined = _checks(ring=0 * mm)["passages(inlet, side)"]
    back, _ = load_check(dump_check(joined, []))
    assert back.trail == joined.trail and back.location == joined.location


def test_a_render_draws_the_trail():
    from io import BytesIO

    import numpy as np
    from PIL import Image

    from aicad.kernel.render import TRAIL, render

    result = build(Pipe(ring=0 * mm), Profile(process="turn"), level="medium")  # the chambers trace the leak
    (front,) = render(result, views=("front",), size=(300, 240), highlight="diagnostics",
                      section={"plane": "xz", "offset": 0})
    im = np.asarray(Image.open(BytesIO(front.png)).convert("RGB")).astype(int)
    assert (np.abs(im - np.array(TRAIL)).max(axis=2) <= 2).sum() > 100
    (plain,) = render(result, views=("front",), size=(300, 240), section={"plane": "xz", "offset": 0})
    im = np.asarray(Image.open(BytesIO(plain.png)).convert("RGB")).astype(int)
    assert (np.abs(im - np.array(TRAIL)).max(axis=2) <= 2).sum() == 0  # only with --highlight diagnostics


# --- one chambers model, one leak (#62) ----------------------------------------------------------------------------


class Twice(Pipe):
    """Two passages checks of the same openings (the engine's oil and coolant circuits read one model)."""

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.side, 6 * mm)
        yield fluid.passages_ok(inlet, side, name="first circuit")
        yield fluid.passages_ok(inlet, side, joined=(), name="second circuit")
        yield fluid.walls_ok(inlet, side, pressure=15 * fluid.bar)


def test_checks_of_one_model_share_it_and_report_its_leak_once():
    result = build(Twice(ring=0 * mm), Profile(process="turn"), level="medium")  # the chambers, read once
    first, second = (next(c for c in result.checks if c.name == n) for n in ("first circuit", "second circuit"))
    assert first.status == second.status == "fail"
    assert "its way out narrows to 0.05mm between tube and plug" in first.message
    assert "the same leak as 'first circuit'; its way out narrows to 0.05mm between tube and plug" in second.message
    assert second.trail == first.trail and second.location == first.location
    declared = list(result.built.part.checks())
    assert len({d.shares() for d in declared}) == 1  # the walls too: measured in one process, the model made once


def test_an_opening_away_from_the_bodies_is_closed_within_the_air():
    """#117: the air box holds the caps too, so one past the bodies does not stand out of it and leave a way round."""
    from aicad import Box
    from aicad.kits.fluid.kernel.fluid_checks import MARGIN, Chambers
    from aicad.kits.fluid.passages import CAP, opening

    class Away(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.far = Datum.frame(at=(50 * mm, 0 * mm, 0 * mm), normal="+x")
            self.port("mouth", self.far)

    built = build(Away()).built
    chambers = Chambers(built, [opening(built.part.ports["mouth"], 8 * mm)], ())
    assert chambers.box[1][0] == pytest.approx(50 + CAP + MARGIN, abs=1e-3)


def test_a_flat_wall_is_rated_by_its_own_shape():
    """#293: a clamped plate by Roark, a round one by its radius and a rectangle by its short side and its a/b."""
    from aicad.kits.fluid.pressure_plates import rectangle_stress, round_stress

    assert round_stress(4.0, 3.0, 20.0) == pytest.approx(0.75 * 4 * (20 / 3) ** 2)
    assert rectangle_stress(0.1, 3.0, 200, 200) == pytest.approx(0.3078 * 0.1 * (200 / 3) ** 2)
    assert rectangle_stress(0.1, 3.0, 100, 130) == pytest.approx((0.3834 + 0.4356) / 2 * 0.1 * (100 / 3) ** 2)
    assert rectangle_stress(0.1, 3.0, 1000, 100) == pytest.approx(0.5 * 0.1 * (100 / 3) ** 2)


def test_a_flat_wetted_face_is_read_by_its_outline_however_it_lies():
    """#293: a disc with an off-centre port is round; a rectangle turned in its plane is that rectangle."""
    from aicad import Cylinder, Datum, Extrude, Holes, Part, Sketch, build, deg, xyz
    from aicad.kernel.faces import faces_of
    from aicad.kits.fluid.kernel.fluid_checks import _plate

    class Lid(Part):
        def build(self):
            self.body = Cylinder(30 * mm, 3 * mm)
            self.port_hole = Holes(8 * mm, at=[xyz(x=15 * mm, y=0 * mm)]).through(self.body.top)

    class Turned(Part):
        def build(self):
            self.at_frame = Datum.frame(turn=30 * deg)
            self.body = Extrude(Sketch.rect(100 * mm, 40 * mm).on(self.at_frame), 3 * mm)

    def flat(part):
        return max(faces_of(build(part).built.shape), key=lambda f: _area(f))

    def _area(face):
        from OCP.BRepGProp import BRepGProp
        from OCP.GProp import GProp_GProps

        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, props)
        return props.Mass()

    assert _plate(flat(Lid()), (0, 0, 1), 0.1, 3.0)[1] == "a clamped plate 60.0mm across"
    assert _plate(flat(Turned()), (0, 0, 1), 0.1, 3.0)[1] == "a clamped plate 40.0 x 100.0mm"
