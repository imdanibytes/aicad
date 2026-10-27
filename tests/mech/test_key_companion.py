"""`mech.Key` and the "key" trait (the helical reducer): a key jointed into its shaft's keyseat comes off with the
shaft in the build order, through the keyway of the hub it also touches. Before, a key touching its hub was no
companion (linked to something that stays), so with the hub held along the shaft (a frame's walls either side, as a
gearbox's housing holds a wheel) neither the shaft (blocked by the key at its keyseat's end), the key (by the shaft
and the hub) nor the hub (by the frame and the shaft) came off."""
from aicad import Assembly, Box, Cylinder, Datum, Extrude, Part, Sketch, build, build_order, joint, mm, sqrt
from aicad.kits import mech

KEY = mech.parallel_key(20 * mm)  # 6x6


class Shaft(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(10 * mm, 80 * mm).at(0 * mm, 0 * mm, -40 * mm)
        self.top = Datum.frame(at=(0 * mm, 10 * mm, 0 * mm), normal="+y")
        self.keyseat = Extrude(Sketch.slot(16 * mm, KEY.b, along="v").on(self.top), KEY.t1, cut=True)
        self.floor = Datum.frame(at=(0 * mm, 10 * mm - KEY.t1, 0 * mm), normal="+y")
        self.port("key_seat", self.floor)
        self.allow("turn-off-axis", on=self.keyseat, reason="milled")


class Hub(Part):
    process = "turn"
    material = "steel"

    def build(self):
        r, w = 10.02 * mm, KEY.b / 2
        y0 = sqrt(r * r - w * w)
        bore = (Sketch.path(start=(w, y0)).line_to((w, r + KEY.t2)).line_to((-w, r + KEY.t2)).line_to((-w, y0))
                .arc_to((w, y0), through=(0 * mm, -r)).close())
        self.body = Cylinder(25 * mm, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.bore = Extrude(bore.at(0 * mm, 0 * mm, 10 * mm), 20 * mm, cut=True)
        self.allow("turn-off-axis", on=self.bore, reason="broached")


class Frame(Part):
    """A block round the hub, its cavity open on +x, a Ø26 hole along z for the shaft and its key: the hub is held
    along the shaft between the cavity's walls, so it can't come off first."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 80 * mm, 44 * mm).at(0 * mm, 0 * mm, -22 * mm)
        self.cavity = Extrude(Sketch.rect(75 * mm, 70 * mm).at(7.5 * mm, 0 * mm, 11 * mm), 22 * mm, cut=True)
        self.hole = Extrude(Sketch.circle(13 * mm).at(0 * mm, 0 * mm, 22 * mm), 44 * mm, cut=True)


class Keyed(Assembly):
    def build(self):
        self.frame = Frame()
        self.hub = Hub()
        self.shaft = Shaft()
        self.key = mech.Key(d=20 * mm, length=16 * mm)
        joint(self.shaft.key_seat, self.key.seat, flip=True)

    def checks(self):
        yield build_order(self)


def test_a_key_comes_off_with_its_shaft_through_the_hub():
    r = build(Keyed(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed, c.message
    steps = [line.split()[1] for line in c.message.splitlines()[1:] if line.strip()[:1].isdigit()]
    assert "key" not in steps and steps.index("hub") < steps.index("shaft"), c.message


def test_the_key_sits_in_its_keyseat():
    r = build(Keyed())
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    b = Bnd_Box()
    BRepBndLib.Add_s(r.built.children["key"].shape, b)
    assert abs(b.CornerMin().Y() - (10 - KEY.t1.value)) < 1e-6 and abs(b.CornerMax().Y() - (10 - KEY.t1.value
                                                                                         + KEY.h.value)) < 1e-6
    assert abs(b.CornerMax().Z() - 8) < 1e-6 and abs(b.CornerMin().Z() + 8) < 1e-6
