"""`parts-overlap` reads a related pair less what its kind explains (W1, relations spec §5.1, `kernel.overlaps`): a
screw found in its tapped hole overlaps it only within its thread's zone; a head sunk into the tapped part, a nub on
the shank past the major diameter or a third part in the head's way still warn, naming the relation and the feature
past it; a press relation's band takes a modelled H7/p6 interference and not a pin 0.5mm oversize; a `threads_mate`
pair is read again less its thread's zone after the checks, not dropped whole; the kits' kinds (a cutter in its
collet, a drawbore peg, a wedge) explain the whole pair."""
from aicad import Assembly, Box, Cylinder, Holes, Part, Thread, build, hole, joint, mm, relate, thread, threads_mate, xyz
from aicad.core.units import Length
from aicad.kernel.evaluate import evaluate
from aicad.kernel.overlaps import _interference
from aicad.kernel.related import of_kind
from aicad.kits.cnc import EndMill, Spindle, collet
from aicad.parts.fastener_parts import Screw
from aicad.profile import Profile

M6 = thread.metric("M6")
NONE = Profile(process="none")


class Block(Part):
    """A 12mm block, one M6 hole tapped 10mm deep at its top's centre (z = 12)."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(40 * mm, 20 * mm, 12 * mm)
        self.taps = Holes(hole.tapped(M6), 10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class NubScrew(Screw):
    """An M6 socket screw with a 0.4 x 1mm nub on its shank, from its axis out to `nub_x`, `nub_z` under its head."""

    nub_x: Length = 2 * mm
    nub_z: Length = 5 * mm

    def build(self):
        super().build()
        self.nub = Box(self.nub_x - 1 * mm, 0.4 * mm, 1 * mm).at(self.nub_x / 2 + 0.5 * mm, 0 * mm, self.nub_z)


class Stub(Part):
    """A plug: a 10mm head and an M6 `Thread` along its +z, `length` long."""

    process = "none"
    material = "steel"
    length: Length = 8 * mm

    def build(self):
        self.head = Cylinder(5 * mm, 3 * mm).at(0 * mm, 0 * mm, -3 * mm)
        self.thread = Thread(M6, self.length)


def found(result) -> list:
    return [d for d in result.diagnostics if d.code == "parts-overlap"]


def _screwed(z: float = 12.0, screw=None, extra=None, checks=None):
    attrs = {}

    def build(self):
        self.block = Block()
        self.screw = (screw or Screw("ISO 4762 M6", 10 * mm)).at(0 * mm, 0 * mm, z * mm, axis="-z")
        if extra is not None:
            self.extra = extra()

    attrs["build"] = build
    if checks is not None:
        attrs["checks"] = checks
    return type("Screwed", (Assembly,), attrs)()


def test_a_screw_in_its_tapped_hole_overlaps_it_only_where_its_thread_explains():
    built = evaluate(_screwed())
    assert len(of_kind(built, "thread")) == 1  # found: no declaration
    assert found(build(_screwed(), profile=NONE)) == []


def test_a_third_part_in_the_heads_way_still_warns():
    class Belt(Part):
        process = "none"

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 2 * mm)

    [d] = found(build(_screwed(extra=lambda: Belt().at(0 * mm, 0 * mm, 13 * mm)), profile=NONE))
    assert {p.name for p in d.flags} == {"screw", "extra"} and d.measured.value > 1.0
    assert "past what" not in d.message  # no relation between them


def test_a_head_sunk_1mm_into_the_tapped_part_warns_naming_the_thread():
    [d] = found(build(_screwed(z=11.0), profile=NONE))
    assert {p.name for p in d.flags} == {"screw", "block"}
    assert "past what M6x1 in its tapped hole screwed.block.taps explains" in d.message, d.message
    assert "past it: screwed.block.body, screwed.screw.body" in d.message, d.message
    head = 3.14159 * (10.0 ** 2 - 6.1 ** 2) / 4  # the head's ring past the zone (r 3.05..5), 1mm deep
    assert abs(d.measured.value - head) < 2.0, d.measured


def test_a_nub_past_the_major_diameter_warns_naming_it():
    [d] = found(build(_screwed(screw=NubScrew("ISO 4762 M6", 10 * mm, nub_x=3.3 * mm)), profile=NONE))
    assert "past it: screwed.screw.nub" in d.message, d.message
    assert abs(d.measured.value - 0.25 * 0.4 * 1.0) < 0.01, d.measured  # 3.05..3.3 of the nub's 0.4 x 1mm
    assert found(build(_screwed(screw=NubScrew("ISO 4762 M6", 10 * mm, nub_x=2.9 * mm)), profile=NONE)) == []


class Plate(Part):
    """A 10mm plate with a 10mm bore through it at its centre."""

    process = "none"

    def build(self):
        self.body = Box(30 * mm, 30 * mm, 10 * mm)
        self.bore = Holes(10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Pin(Part):
    process = "none"
    d: Length = 10 * mm

    def build(self):
        self.body = Cylinder(self.d / 2, 16 * mm)


def _pressed(d: float, fit=None):
    class Pressed(Assembly):
        def build(self):
            self.plate = Plate()
            self.pin = Pin(d=d * mm).at(0 * mm, 0 * mm, -3 * mm)
            relate(self.pin, self.plate, "press", **({} if fit is None else {"fit": fit}))

    return Pressed()


def test_a_press_fit_pin_modelled_at_its_interference_is_explained():
    assert _interference("H7/p6", 10.0) == 0.024
    assert found(build(_pressed(10.024, "H7/p6"), profile=NONE)) == []
    assert found(build(_pressed(10.2), profile=NONE)) == []  # no fit: 0.1mm on the diameter, 0.05mm a side, plus 0.05mm


def test_a_pin_0_5mm_oversize_warns_past_the_press_fit():
    [d] = found(build(_pressed(10.5, "H7/p6"), profile=NONE))
    assert "past what the press fit H7/p6 of pressed.pin and pressed.plate explains" in d.message, d.message
    assert "past it: pressed.plate.body, pressed.pin.body" in d.message, d.message
    # the ring r 5.062..5.25 over the plate's 10mm: H7/p6's 0.024mm on the diameter, 0.012mm a side, plus 0.05mm
    assert abs(d.measured.value - 3.14159 * (5.25 ** 2 - 5.062 ** 2) * 10) < 1.0, d.measured


def test_a_press_fits_band_is_half_its_diameters_interference_a_side():
    """A 0.3mm interference on the diameter is 0.15mm a side: a pin 0.5mm oversize (0.25mm a side) still warns, one
    0.3mm over is explained."""
    assert len(found(build(_pressed(10.5, 0.3 * mm), profile=NONE))) == 1
    assert found(build(_pressed(10.3, 0.3 * mm), profile=NONE)) == []


def test_a_press_fit_given_as_a_length_widens_the_band():
    assert found(build(_pressed(10.5, 0.5 * mm), profile=NONE)) == []


def _stub(engaged: float, mate: bool = False):
    """A Stub's thread `engaged` mm into the block's tapped hole, the pair related `bonded` (a declared relation of a
    kind that explains nothing, so no thread of the pair is found), with its `threads_mate` where `mate`."""

    def checks(self):
        yield threads_mate(self.stub.thread, self.block.taps)

    class Stubbed(Assembly):
        def build(self):
            self.block = Block()
            self.stub = Stub().at(0 * mm, 0 * mm, (12 + 8 - engaged) * mm, axis="-z")
            relate(self.stub, self.block, "bonded")

    if mate:
        Stubbed.checks = checks
    return Stubbed()


def test_a_threads_mate_pair_is_read_again_less_its_threads_zone():
    # engaged 0.5mm, its pair bonded: no thread found, so the lint alone warns; the threads_mate's relation explains it
    assert of_kind(evaluate(_stub(0.5)), "thread") == []
    [d] = found(build(_stub(0.5), profile=NONE))
    assert "past what" not in d.message
    assert found(build(_stub(0.5, mate=True), profile=NONE)) == []


def test_a_threads_mate_pair_clashing_past_its_thread_still_warns():
    class Sunk(Assembly):
        def build(self):
            self.block = Block()
            self.stub = Stub().at(0 * mm, 0 * mm, 11 * mm, axis="-z")  # the thread 8mm in, the head 1mm into the top

        def checks(self):
            yield threads_mate(self.stub.thread, self.block.taps)

    [d] = found(build(Sunk(), profile=NONE))
    assert "past what M6x1 in its tapped hole sunk.block.taps explains" in d.message, d.message
    assert "past it: sunk.block.body, sunk.stub.head" in d.message, d.message


def test_a_cutter_in_its_spindles_collet_is_a_found_collet_relation():
    class Head(Assembly):
        def build(self):
            self.spindle = Spindle("DC52_500W", nose=45 * mm)
            self.cutter = EndMill("C3D_201", collet=collet("ERM11"))
            joint(self.spindle.nut, self.cutter.nut)

    [r] = of_kind(evaluate(Head()), "collet")
    assert r.found and r.a.name == "cutter" and r.b.name == "spindle"
    assert found(build(Head(), profile=NONE)) == []


class Gasket(Part):
    """A 2mm ring, 20mm across, its bore 8mm."""

    process = "none"

    def build(self):
        self.body = Cylinder(10 * mm, 2 * mm)
        self.bore = Holes(8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


def test_a_seal_between_two_assemblies_explains_only_its_own_parts():
    """A kind with no zone (a seal) explains the whole overlap of its own two parts; related through their
    assemblies, it explains none of the parts below them."""
    class Side(Assembly):
        def build(self):
            self.plate = Box_part()
            self.gasket = Gasket().at(0 * mm, 0 * mm, 10 * mm)  # z 10..12, on its plate

    class Other(Assembly):
        def build(self):
            self.plate = Box_part().at(0 * mm, 0 * mm, 11.5 * mm)

    class Leaves(Assembly):
        def build(self):
            self.a = Side()
            self.b = Other()
            relate(self.a.gasket, self.b.plate, "seal")

    class Wholes(Assembly):
        def build(self):
            self.a = Side()
            self.b = Other()
            relate(self.a, self.b, "seal")

    assert found(build(Leaves(), profile=NONE)) == []  # the gasket 0.5mm into the plate above: its seal
    [d] = found(build(Wholes(), profile=NONE))
    assert "wholes.a.gasket and wholes.b.plate overlap" in d.message, d.message


class Box_part(Part):
    """A 20 x 20 x 10mm block."""

    process = "none"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


def test_a_threads_mate_finding_with_no_two_bodies_to_read_again_is_kept():
    """`measured_by_checks` keeps the lint's finding where its two parts are not two bodies of the tree (it cannot
    read them again), never drops it."""
    from aicad.diagnostics import WARNING, Diagnostic
    from aicad.kernel.overlaps import CODE, measured_by_checks

    built = evaluate(_stub(0.5, mate=True))
    mate = threads_mate(built.part.stub.thread, built.part.block.taps)
    d = Diagnostic(WARNING, CODE, "stubbed", "an overlap", flags=frozenset({built.part, built.part.stub}))
    assert measured_by_checks(built, [d], [mate]) == [d]
