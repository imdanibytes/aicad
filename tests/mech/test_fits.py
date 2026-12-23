"""Fits on turned diameters and the keyseat (hardware-fits spec §1): `Part.fit` declares an ISO 286 class on the
feature that makes a diameter (metadata only); `mech.fits_ok` reads each against its mate, found by coaxial touch (a
bearing's rings by ISO 492, a bore's class), names the fit's kind and passes on the kind the pair asks for; the
drawing calls a fitted diameter out with its limits; `mech.keyseat` mills DIN 6885-1's keyseat and draws its width's
class and its depth."""
import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, build, hole, mm
from aicad.core import iso286_tables as tab
from aicad.core.graph import ModelError
from aicad.core.iso286 import limits
from aicad.drawing.kernel.drawing import part_drawing
from aicad.kits import mech
from aicad.kits.mech import fits as F
from aicad.kits.mech import BallBearing, ball_bearing

B = ball_bearing("6202")


class Shaft(Part):
    """A Ø15 shaft: a 6202's seat, a collar, a keyed hub seat and a run a spacer slides on."""

    process = "turn"
    material = "steel"
    seat_fit = "k6"
    hub_fit = "k6"
    run_fit = "g6"

    def build(self):
        self.seat = Cylinder(7.5 * mm, 20 * mm)
        self.collar = Cylinder(10 * mm, 5 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.hub_seat = Cylinder(7.5 * mm, 20 * mm).at(0 * mm, 0 * mm, 25 * mm)
        self.run = Cylinder(7.5 * mm, 10 * mm).at(0 * mm, 0 * mm, 45 * mm)
        mech.keyseat(self, "key", d=15 * mm, z0=27 * mm, z1=43 * mm)
        for feature, cls in ((self.seat, self.seat_fit), (self.hub_seat, self.hub_fit), (self.run, self.run_fit)):
            if cls:
                self.fit(feature, cls)


class Hub(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(20 * mm, 20 * mm)
        self.bore = Holes(15 * mm).through(self.body.top)
        self.fit(self.bore, "H7")


class Spacer(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(10 * mm, 10 * mm)
        self.bore = Holes(hole.bore(15 * mm, fit="slide")).through(self.body.top)


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 11 * mm)
        self.seat = Holes(hole.bore(B)).through(self.body.top)


class Rig(Assembly):
    shaft_kind = Shaft
    hub_kind = Hub

    def build(self):
        self.shaft = self.shaft_kind()
        self.bearing = BallBearing("6202").at(0 * mm, 0 * mm, 4 * mm)
        self.block = Block().at(0 * mm, 0 * mm, 4 * mm)
        self.hub = self.hub_kind().at(0 * mm, 0 * mm, 25 * mm)
        self.spacer = Spacer().at(0 * mm, 0 * mm, 45 * mm)

    def checks(self):
        yield mech.fits_ok(self)


class NoSeatFit(Shaft):
    seat_fit = None


class LooseHub(Shaft):
    hub_fit = "g6"


class TightRun(Shaft):
    run_fit = "k6"


class NoSeatRig(Rig):
    shaft_kind = NoSeatFit


class LooseHubRig(Rig):
    shaft_kind = LooseHub


class TightRunRig(Rig):
    shaft_kind = TightRun


def _fits(part):
    r = build(part)
    (c,) = [c for c in r.checks if c.name == "fits_ok"]
    return c


def test_every_pair_is_read_and_each_is_the_kind_it_asks():
    c = _fits(Rig())
    assert c.passed, c.message
    assert "4 fits read (2 clearance, 1 interference, 1 transition)" in c.message
    # the bearing's rotating inner ring on k6: 0.001 to 0.020 tight (ISO 492: the bore 0/-0.008 at Ø15)
    assert "shaft.seat ⌀15 k6 (+0.012/+0.001) in bearing's 6202 bore (ISO 492 normal, 0/-0.008): an interference " \
           "fit, 0.001 to 0.02mm tight" in c.message
    assert "JTEKT gives js5 at ⌀15" in c.message
    assert "shaft.hub_seat ⌀15 k6 (+0.012/+0.001) in hub.bore H7 (+0.018/0): a transition fit" in c.message
    assert "shaft.run ⌀15 g6 (-0.006/-0.017) in spacer.bore H7 (+0.018/0): a clearance fit" in c.message
    # the stationary outer ring in the block's machined H7 bore
    assert "bearing's 6202 outer ring (ISO 492 normal, 0/-0.011) in block.seat H7 (+0.025/0): a clearance fit" \
        in c.message


def test_a_bearing_on_a_diameter_with_no_fit_is_a_finding():
    c = _fits(NoSeatRig())
    assert not c.passed
    assert "bearing's 6202 bore sits on shaft.seat (⌀15) with no fit declared" in c.message
    assert 'self.fit(self.<feature>, "k6")' in c.message


def test_a_keyed_hub_on_a_clearance_seat_fails_naming_the_kind():
    c = _fits(LooseHubRig())
    assert not c.passed
    assert "shaft.hub_seat ⌀15 g6 (-0.006/-0.017) in hub.bore H7 (+0.018/0): a clearance fit, 0.006 to 0.035mm " \
           "clear, not transition; a hub on a keyed seat asks a transition fit" in c.message
    assert "1 of 4 fits" in c.message


def test_a_spacer_on_a_transition_seat_fails():
    c = _fits(TightRunRig())
    assert not c.passed
    assert "shaft.run ⌀15 k6 (+0.012/+0.001) in spacer.bore H7 (+0.018/0): a transition fit, 0.017mm clear to " \
           "0.012mm tight, not clearance; a part that slides on asks a clearance fit" in c.message


def test_fit_is_metadata_the_model_stays_nominal():
    a, b = build(Shaft(), checks=False), build(NoSeatFit(), checks=False)
    from aicad.kernel.measure_expr import measure

    pa, pb = a.built.part.path, b.built.part.path
    assert measure(a, f"bbox({pa}.seat)")["value"] == measure(b, f"bbox({pb}.seat)")["value"]
    assert [(f.target.path, f.cls, f.needs) for f in a.built.part.declared_fits] == [
        ("shaft.seat", "k6", None), ("shaft.hub_seat", "k6", None), ("shaft.run", "g6", None)]


class BadClass(Part):
    def build(self):
        self.seat = Cylinder(5 * mm, 5 * mm)
        self.fit(self.seat, "k66x")


class BadNeeds(Part):
    def build(self):
        self.seat = Cylinder(5 * mm, 5 * mm)
        self.fit(self.seat, "k6", needs="snug")


class Needs(Part):
    def build(self):
        self.seat = Cylinder(5 * mm, 5 * mm)
        self.fit(self.seat, "p6", needs="interference")
        self.fit(self.seat, "r6", needs=("interference",))  # a later declaration replaces


@pytest.mark.parametrize("part, words", [(BadClass, "not an ISO 286 tolerance class"), (BadNeeds, "needs=")])
def test_a_bad_fit_is_refused_at_its_line(part, words):
    r = build(part(), checks=False)
    (d,) = [d for d in r.diagnostics if d.code == "bad-fit"]
    assert words in d.message and "test_fits.py" in (d.source or "")


def test_needs_is_kept_and_a_later_fit_replaces():
    r = build(Needs(), checks=False)
    assert [(f.cls, f.needs) for f in r.built.part.declared_fits] == [("r6", ("interference",))]


def test_fit_outside_build_is_refused():
    with pytest.raises(ModelError, match="inside build"):
        Shaft().fit(None, "k6")


def test_the_drawing_calls_out_fitted_diameters_and_the_keyseat():
    r = build(Shaft(), checks=False)
    sheet = part_drawing(r, "shaft", r.profile)[0]
    texts = {rec["sized"][0]: rec["text"] for rec in sheet.auto if rec.get("what") == "diameter"}
    assert texts["shaft.seat"] == "⌀15 k6 (+0.012/+0.001)"
    assert texts["shaft.run"] == "⌀15 g6 (-0.006/-0.017)"
    (ks,) = [rec for rec in sheet.auto if rec.get("keyseat")]
    assert ks["text"] == "keyseat 5 P9 (-0.012/-0.042), 12 0/-0.1 (⌀15 - t1)"
    assert ks.get("placed") == "drawn"
    fitted = [rec for rec in sheet.auto if rec.get("fit") == "k6"]
    assert len(fitted) == 2
    hub = build(Hub(), checks=False)
    (call,) = [rec for rec in part_drawing(hub, "hub", hub.profile)[0].auto if rec["kind"] == "callout"]
    assert call["text"] == "⌀15 H7 (+0.018/0) THRU"


def test_keyseat_makes_the_seat_port_and_its_allowance():
    r = build(Shaft(), checks=False)
    part = r.built.part
    assert "key_seat" in part.ports
    (ks,) = F.keyseats_of(part)
    assert (ks.key.name, ks.width_fit, ks.depth, ks.depth_tol) == ("5x5", "P9", 12.0, -0.1)
    assert not [d for d in r.diagnostics if d.code == "turn-off-axis" and d.suppressed_reason is None]


class Short(Part):
    def build(self):
        self.seat = Cylinder(10 * mm, 30 * mm)
        mech.keyseat(self, "key", d=20 * mm, z0=5 * mm, z1=9 * mm)


def test_a_keyseat_shorter_than_its_key_is_refused():
    r = build(Short(), checks=False)
    assert any("no longer than the key's width" in d.message for d in r.diagnostics)


def test_the_tables_new_rows():
    # ISO 286-2 Table 7's j rows and ISO 286-1's r (isofits 1.0's tables agree)
    assert limits("j6", 25) == (0.009, -0.004)
    assert limits("j5", 15) == (0.005, -0.003)
    assert limits("j7", 100) == (0.02, -0.015)
    assert limits("r6", 60) == (0.06, 0.041) and limits("r6", 70) == (0.062, 0.043)
    assert limits("P9", 8) == (-0.015, -0.051) and limits("N9", 8) == (0.0, -0.036)
    assert F.bearing_bore(15) == (0.0, -0.008) and F.bearing_bore(25) == (0.0, -0.01)
    assert F.bearing_od(47) == (0.0, -0.011) and F.bearing_od(52) == (0.0, -0.013)
    assert F.seat_class(25) == "k5" and F.seat_class(150) == "m6" and F.seat_class(15, "light") == "h5"
    assert tab.ISO_492_NORMAL.kind == "standard" and tab.BEARING_SEATS.kind == "maker"


# --- review fixes: a tube's two classes, sub-assemblies, an unclassed housing, a dowel pin's own class ------------


class Bush(Part):
    """A turned bush, one Revolve: pressed into its housing on its p6 outside, a shaft running in its H7 bore."""

    process = "turn"
    material = "brass"

    def build(self):
        from aicad import Datum, Revolve, Sketch

        self.axial = Datum.frame(normal="-y")
        self.body = Revolve(Sketch.rect(2.5 * mm, 20 * mm).on(self.axial), offset=-8.75 * mm)
        self.fit(self.body, "p6", needs="interference")
        self.fit(self.body, "H7")


class Housing(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(40 * mm, 40 * mm, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.bore = Holes(20 * mm).through(self.body.top)
        self.fit(self.bore, "H7")


class Pin(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(7.5 * mm, 30 * mm).at(0 * mm, 0 * mm, -15 * mm)
        self.fit(self.body, "g6")


class Bushed(Assembly):
    def build(self):
        self.housing = Housing()
        self.bush = Bush().at(8.75 * mm, 0 * mm, 0 * mm)  # its Revolve turns about x = -8.75
        self.pin = Pin()

    def checks(self):
        yield mech.fits_ok(self)


def test_one_revolve_carries_a_shaft_class_outside_and_a_hole_class_inside():
    r = build(Bush(), checks=False)
    assert [f.cls for f in r.built.part.declared_fits] == ["p6", "H7"]
    c = _fits(Bushed())
    assert c.passed, c.message
    assert "bush.body ⌀20 p6 (+0.035/+0.022) in housing.bore H7 (+0.021/0): an interference fit" in c.message
    assert "pin.body ⌀15 g6 (-0.006/-0.017) in bush.body H7 (+0.018/0): a clearance fit" in c.message


class Inner(Assembly):
    def build(self):
        self.shaft = Shaft()
        self.hub = Hub().at(0 * mm, 0 * mm, 25 * mm)


class InnerOwn(Inner):
    def checks(self):
        yield mech.fits_ok(self)


class Outer(Assembly):
    inner_kind = Inner

    def build(self):
        self.inner = self.inner_kind()
        self.frame = Spacer().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield mech.fits_ok(self)


class OuterOwn(Outer):
    inner_kind = InnerOwn


def test_a_sub_assemblys_pairs_are_read_once():
    c = _fits(Outer())
    assert c.passed and "1 fits read (1 transition)" in c.message, c.message
    assert "inner.shaft.hub_seat ⌀15 k6 (+0.012/+0.001) in inner.hub.bore H7" in c.message
    r = build(OuterOwn())  # the sub-assembly's own fits_ok reads them: the top one does not again
    own = [c for c in r.checks if c.name == "fits_ok"]
    assert len(own) == 2 and sum("hub_seat" in c.message for c in own) == 1, [c.message for c in own]
    (top,) = [c for c in own if c.path == "outer_own"]
    assert top.passed and "inner reads its own (fits_ok)" in top.message, top.message


class PlainBlock(Block):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 11 * mm)
        self.seat = Holes(35 * mm).through(self.body.top)


class PrintedBlock(PlainBlock):
    process = "fdm"
    material = "pla"


class PlainBlockRig(Rig):
    block_kind = PlainBlock

    def build(self):
        self.shaft = Shaft()
        self.bearing = BallBearing("6202").at(0 * mm, 0 * mm, 4 * mm)
        self.block = self.block_kind().at(0 * mm, 0 * mm, 4 * mm)


class PrintedBlockRig(PlainBlockRig):
    block_kind = PrintedBlock


def test_an_outer_ring_in_a_machined_bore_with_no_class_is_a_finding():
    c = _fits(PlainBlockRig())
    assert not c.passed
    assert "bearing's 6202 outer ring (⌀35) sits in block.seat, with no fit declared on the bore" in c.message
    c = _fits(PrintedBlockRig())  # a printed housing's bore takes no class: not read
    assert c.passed and "outer ring" not in c.message, c.message


class PinPlate(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.hole = Holes(6 * mm).through(self.body.top)
        self.fit(self.hole, "H7")


class Pinned(Assembly):
    def build(self):
        from aicad.parts import DowelPin

        self.plate = PinPlate()
        self.dowel = DowelPin("ISO 8734 6", length=20 * mm).at(0 * mm, 0 * mm, -5 * mm)

    def checks(self):
        yield mech.fits_ok(self)


def test_a_dowel_pin_reads_its_own_class_in_a_declared_bore():
    c = _fits(Pinned())
    assert c.passed, c.message
    assert "dowel's ISO 8734 6 pin ⌀6 m6 (+0.012/+0.004) in plate.hole H7 (+0.012/0): a transition fit" in c.message
    assert "a dowel pin locates" in c.message


# --- in use, at the parts' temperatures (#288) ----------------------------------------------------------------------


class AluHub(Hub):
    material = "aluminium_6061"


def _hot(temp, hub=AluHub):
    """`Rig` with its hub a `hub`, every part at `temp` °C."""
    return type("HotRig", (Rig,), {"service_temp": temp, "hub_kind": hub})()


def _pair_line(check, words):
    [line] = [x for x in check.message.split("fits_ok: ", 1)[1].split("shaft.") if words in x]
    return line


def test_an_aluminium_hub_that_grows_off_its_steel_seat_when_hot_fails():
    """At 150°C the bore gains 15 x (23.1 - 12)e-6 x 130 = 0.022mm on the shaft, 0.026 at the ends of the two α's
    bands: 0.017 clear to 0.012 tight as made is then 0.014 to 0.043 clear."""
    c = _fits(_hot(150))
    assert not c.passed
    line = _pair_line(c, "hub.bore")
    assert "a transition fit, 0.017mm clear to 0.012mm tight; at 150°C, the bore +0.025mm on the shaft: a clearance " \
           "fit, 0.013 to 0.042mm clear, not transition" in line, line
    assert "1 of 4 fits" in c.message


def test_a_warm_hub_that_still_holds_passes_and_says_what_it_read():
    c = _fits(_hot(40))
    assert c.passed, c.message
    assert "at 40°C, the bore +0.004mm on the shaft: a transition fit" in _pair_line(c, "hub.bore")


def test_a_hub_of_the_shafts_own_steel_keeps_its_fit_at_any_temperature():
    c = _fits(_hot(250, Hub))
    line = _pair_line(c, "hub.bore")
    assert "0.017mm clear to 0.012mm tight;" in line and "°C" not in line, line


def test_a_part_nobody_gave_a_temperature_is_read_as_made():
    c = _fits(type("Cool", (Rig,), {"hub_kind": AluHub})())
    assert c.passed and "°C" not in c.message, c.message


def test_a_material_with_no_expansion_says_its_fit_is_read_cold():
    import dataclasses

    from aicad.materials import dense
    from aicad.profile import Profile

    profile = dataclasses.replace(Profile(), materials={"unobtainium": dense("unobtainium", "project", 8)})
    r = build(_hot(150, type("OddHub", (Hub,), {"material": "unobtainium"})), profile)
    (c,) = [c for c in r.checks if c.name == "fits_ok"]
    assert "read at 20°C only" in c.message and "has no thermal expansion" in c.message, c.message


def test_a_network_s_temperatures_are_the_ones_a_fit_is_read_at():
    from aicad import W
    from aicad.kits import thermal

    class Driven(Rig):
        hub_kind = AluHub

        def checks(self):
            yield thermal.source(self.hub, 0 * W)
            yield thermal.network(ambient=150)
            yield mech.fits_ok(self)

    r = build(Driven(), only=["thermal", "fits_ok"])
    (c,) = [c for c in r.checks if c.name == "fits_ok"]
    assert not c.passed and "at 150°C, the bore +0.025mm on the shaft" in c.message, c.message
    assert any(i.name == "convection h" for i in c.inputs)  # the network's assumptions are on its record
