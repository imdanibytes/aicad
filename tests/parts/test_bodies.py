"""aicad.parts' bodies and ports (D1 Task 2, spec §1): each builds, is `process = "none"` with a material, has the
drawing's extent, and mates by its ports (a motor on a plate, its coupler on the shaft, the lead screw in the
coupler: clear of each other, the shaft in its seat)."""
import pytest

from aicad import Assembly, Box, Datum, Extrude, Part, Sketch, build, joint, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of
from aicad.kits.mech import (BallBearing, BearingBlock, Carriage, Coupler, FlangeNut, LeadScrew, LinearBearing, Nema,
                             PillowBlock, Rail, Rod, ShaftSupport)
from aicad.kits.mech.catalogue import data


def _box(part) -> tuple:
    return tuple(round(c, 3) for c in bounds(evaluate(part).body.shape))


@pytest.mark.parametrize("part", [Nema(17), Nema(14), Nema(23), Coupler(5 * mm, 8 * mm), LeadScrew("Tr8x2", 150 * mm),
                                  FlangeNut("T8"), Rod(8 * mm, 100 * mm), LinearBearing("LM8UU"), ShaftSupport("SK8"),
                                  BearingBlock("SC8UU"), Rail("MGN12", 200 * mm), Carriage("MGN12C"),
                                  BallBearing("608"), BallBearing("F608"), PillowBlock("KFL08"), PillowBlock("KP08")],
                         ids=lambda p: type(p).__name__)
def test_each_builds_one_valid_solid_bought_in(part):
    body = evaluate(part).body.shape
    assert is_valid(body) and len(solids_of(body)) == 1
    assert part.process == "none" and part.material in ("steel", "aluminium_6061", "brass", "stainless_316",
                                                        "stepper_motor", "rolling_bearing")
    result = build(part)
    assert result.ok, [d.message for d in result.diagnostics]


def test_the_nema_17_has_the_drawings_extent():
    x0, y0, z0, x1, y1, z1 = _box(Nema(17))
    assert (x0, x1, z0, z1) == (-21.15, 21.15, -40.0, 26.0)  # 42.3 square, 40 long behind the face; 2 + 24 in front
    assert (y0, y1) == (-28.15, 21.15)  # the connector's 7mm keep-out on -y


def test_the_flat_is_the_last_15mm_and_4_5_across():
    m = evaluate(Nema(17))
    from aicad.kernel.faces import faces_of, is_planar
    from OCP.BRepAdaptor import BRepAdaptor_Surface

    flats = [f for f in faces_of(m.body.shape) if is_planar(f)
             and abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().Y()) > 0.99]
    ys = sorted({round(BRepAdaptor_Surface(f).Plane().Location().Y(), 6) for f in flats})
    assert 2.0 in ys  # the flat 4.5 across a 5mm shaft: 2.0 from its axis on +y
    from aicad.kernel.faces import extent_along
    flat = next(f for f in flats if abs(BRepAdaptor_Surface(f).Plane().Location().Y() - 2.0) < 1e-6)
    lo, hi = extent_along(flat, (0, 0, 0), (0, 0, 1))
    assert (round(lo, 6), round(hi, 6)) == (11.0, 26.0)


class Drive(Assembly):
    """The probe's drive: a plate, a NEMA 17 on it shaft down, its coupler, the lead screw up into the coupler."""

    def build(self):
        self.plate = _Plate()
        self.motor = Nema(17)
        joint(self.plate.seat, self.motor.face)
        self.coupler = Coupler(5 * mm, 8 * mm)
        joint(self.motor.shaft_tip, self.coupler.seat_a)
        self.screw = LeadScrew("Tr8x2", 150 * mm)
        joint(self.coupler.seat_b, self.screw.top)

    def checks(self):
        yield no_interference(self.motor, self.coupler)
        yield no_interference(self.coupler, self.screw)
        yield no_interference(self.motor, self.plate)


class _Plate(Part):
    """A 60mm plate at z = 0..8 with a 23mm hole for the pilot and the shaft; the motor sits on its top."""

    def build(self):
        from aicad import Holes

        self.slab = Box(60 * mm, 60 * mm, 8 * mm)
        self.pilot = Holes(23 * mm).through(self.slab.top)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("seat", self.seat_frame)


@pytest.fixture(scope="module")
def drive():
    return build(Drive())


def test_the_drive_mates_by_its_ports(drive):
    assert drive.ok, [d.message for d in drive.diagnostics]
    assert all(c.status == "pass" for c in drive.checks), [c.message for c in drive.checks]


def test_the_motor_shaft_hangs_into_the_coupler(drive):
    motor, coupler, screw = (drive.built.children[n] for n in ("motor", "coupler", "screw"))
    m, c, s = (bounds(b.shape) for b in (motor, coupler, screw))
    assert round(m[5], 6) == 48.0  # 40mm body above the plate's top (8)
    assert round(m[2], 6) == 8 - 26.0  # shaft tip 26mm below the face
    assert round(c[5] - (8 - 26.0), 6) == 25 / 2 - 0.5  # the coupler's end 12mm above the tip: the tip in seat_a
    assert round(s[5], 6) == round(c[2] + 25 / 2 - 0.5, 6)  # the screw's top at seat_b


def test_ports_name_their_hardware():
    nut = FlangeNut("T8").record()
    assert nut.ports["screws"].hardware.name == "M3" and "flange" in nut.ports
    motor = Nema(17).record()
    assert set(motor.ports) >= {"face", "shaft", "shaft_tip", "screws"}
    assert motor.ports["face"].hardware is data.NEMA17
    assert Coupler().record().ports["set_a"].hardware.name == "M3"


def test_a_bad_size_is_bad_part_at_the_constructing_line():
    from aicad.parts import PartError

    with pytest.raises(PartError) as exc:
        LinearBearing("LM9UU")
    assert exc.value.code == "bad-part" and "tests/parts/test_bodies.py:" in exc.value.source


def test_the_rail_holes_are_centred_at_its_pitch():
    holes = data.MGN12.holes(200 * mm)
    assert [h.value for h in holes] == [12.5, 37.5, 62.5, 87.5, 112.5, 137.5, 162.5, 187.5]


class Guides(Assembly):
    """Each bore on its port's axis: a rod through an SK8, an SC8UU, a KP08 and an LM8UU; an MGN12C jointed onto its
    rail by its `rail` port."""

    def build(self):
        self.sk = ShaftSupport("SK8")
        self.sk_rod = Rod(8 * mm, 30 * mm)
        joint(self.sk.axis, self.sk_rod.bottom)
        self.sc = BearingBlock("SC8UU").at(60 * mm, 0 * mm, 0 * mm)
        self.sc_rod = Rod(8 * mm, 40 * mm)
        joint(self.sc.axis, self.sc_rod.bottom)
        self.kp = PillowBlock("KP08").at(120 * mm, 0 * mm, 0 * mm)
        self.kp_rod = Rod(8 * mm, 30 * mm)
        joint(self.kp.axis, self.kp_rod.bottom)
        self.lm = LinearBearing("LM8UU").at(0 * mm, 80 * mm, 0 * mm)
        self.lm_rod = Rod(8 * mm, 40 * mm).at(0 * mm, 80 * mm, -8 * mm)
        self.rail = Rail("MGN12", 100 * mm).at(0 * mm, -60 * mm, 0 * mm)
        self.block = Carriage("MGN12C")
        joint(self.rail.top, self.block.rail)

    def checks(self):
        for a, b in (("sk", "sk_rod"), ("sc", "sc_rod"), ("kp", "kp_rod"), ("lm", "lm_rod"), ("rail", "block")):
            yield no_interference(getattr(self, a), getattr(self, b))


@pytest.fixture(scope="module")
def guides():
    return build(Guides())


def test_each_bore_is_on_its_ports_axis(guides):
    assert guides.ok, [d.message for d in guides.diagnostics]
    assert all(c.status == "pass" for c in guides.checks), [c.message for c in guides.checks]
    for rod, z in (("sk_rod", 20.0), ("sc_rod", 11.0), ("kp_rod", 15.0)):
        b = bounds(guides.built.children[rod].shape)
        assert round((b[2] + b[5]) / 2, 6) == z  # the rod's axis at the drawing's height
    assert LeadScrew().lead.value == 2 and LeadScrew().thread is not None


def test_the_carriage_joints_onto_its_rail(guides):
    """`joint(rail.top, carriage.rail)` seats the block on the rail's middle, along it, its underside 3mm up (H1)."""
    b = tuple(round(c, 3) for c in bounds(guides.built.children["block"].shape))
    assert b == (50 - 17.35, -60 - 13.5, 3.0, 50 + 17.35, -60 + 13.5, 13.0)


def _cylinders(shape, r) -> list[tuple]:
    """The bounds of `shape`'s cylindrical faces of radius `r`."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import GeomAbs_Cylinder
    from aicad.kernel.faces import faces_of

    out = []
    for f in faces_of(shape):
        a = BRepAdaptor_Surface(f)
        if a.GetType() == GeomAbs_Cylinder and abs(a.Cylinder().Radius() - r) < 1e-6:
            out.append(tuple(round(c, 3) for c in bounds(f)))
    return out


@pytest.fixture(scope="module")
def bodies():
    """Each part below, evaluated once."""
    parts = {"rail": Rail("MGN12", 50 * mm), "block": Carriage("MGN12C"), "nema23": Nema(23),
             "sc": BearingBlock("SC8UU"), "nema17": Nema(17), "lm": LinearBearing("LM8UU"), "b608": BallBearing("608")}
    return {k: (p, evaluate(p).body.shape) for k, p in parts.items()}


def test_the_rail_holes_are_counterbored_6_by_4_5(bodies):
    _, rail = bodies["rail"]
    walls = sorted({(c[2], c[5]) for c in _cylinders(rail, 3.0)})
    assert walls == [(3.5, 8.0)]  # Ø6.0 x 4.5 deep from the rail's top (8)
    assert sorted({(c[2], c[5]) for c in _cylinders(rail, 1.75)}) == [(0.0, 3.5)]  # HIWIN's own Ø3.5 below it (R1)


def test_the_carriage_has_the_drawings_extent(bodies):
    _, block = bodies["block"]
    assert tuple(round(c, 3) for c in bounds(block)) == (-17.35, -13.5, 3.0, 17.35, 13.5, 13.0)


def test_the_nema_23_flange_holes_are_5_through_its_flange(bodies):
    """Ø5.0 through the typical 5mm flange, the body behind relieved so a nut sits behind each hole."""
    _, motor = bodies["nema23"]
    walls = _cylinders(motor, 2.5)
    assert len(walls) == 4 and {(c[2], c[5]) for c in walls} == {(-5.0, 0.0)}
    assert data.NEMA23.flange_t.typical


class NutBehind(Assembly):
    """An M5 nut behind each of a NEMA 23's flange holes."""

    def build(self):
        self.motor = Nema(23)
        h = data.NEMA23.bolts.value / 2
        for i, (x, y) in enumerate(((-h, -h), (h, -h), (h, h), (-h, h))):
            setattr(self, f"nut{i}", _M5Nut().at(x * mm, y * mm, -5 * mm - 4.7 * mm))

    def checks(self):
        for i in range(4):
            yield no_interference(self.motor, getattr(self, f"nut{i}"))


class _M5Nut(Part):
    """An ISO 4032 M5 nut: 8 across flats, 4.7 thick, z 0 to 4.7."""

    process = "none"
    material = "steel"

    def build(self):
        from aicad import Holes

        self.hex = Extrude(Sketch.polygon(6, across_flats=8 * mm), 4.7 * mm)
        self.bore = Holes(5 * mm).through(self.hex.end)


def test_a_nut_fits_behind_each_nema_23_flange_hole():
    result = build(NutBehind())
    assert result.ok and all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_the_sc8uu_has_its_3_4_through_holes(bodies):
    part, block = bodies["sc"]
    walls = _cylinders(block, 1.7)
    assert len(walls) == 4 and {(c[2], c[5]) for c in walls} == {(0.0, 22.0)}
    assert part.record().ports["through"].hardware.name == "M3"


def _grams(part, shape) -> float:
    from aicad.kernel.faces import volume_props
    from aicad.materials import density

    return volume_props(shape).Mass() / 1000 * density(part.material)


def test_the_masses_are_the_catalogs(bodies):
    """NEMA 17-40 280g (Hanpose 17HS4401); LM8UU about 14g and a 608 about 12g (typical)."""
    assert _grams(*bodies["nema17"]) == pytest.approx(280, rel=0.03)
    assert _grams(*bodies["lm"]) == pytest.approx(14, rel=0.12)
    assert _grams(*bodies["b608"]) == pytest.approx(12, rel=0.12)


def test_shafts_have_a_centre_and_pillow_blocks_take_m4():
    for part in (Rod(8 * mm, 100 * mm), LeadScrew("Tr8x2", 150 * mm), BallBearing("608")):
        assert part.record().ports["centre"].kind == "frame"
    assert PillowBlock("KFL08").record().ports["screws"].hardware.name == "M4"
