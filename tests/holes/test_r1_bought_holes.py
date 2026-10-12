"""Bought parts' holes (R1 spec §1, §7.1): a maker's hole of a stated diameter (`hole.clearance(screw, d=, cbore=)`),
read by `screw_fits` (any screw thinner than it) and `reach`; each bought part's holes drawn from its spec's `screw`
(the flange nut's from its own data, not a fixed M3); a spec of your own naming no screw is refused naming the field."""
import dataclasses

import pytest

from aicad import M2_5, M3, M4, M5, M6, Assembly, Box, Datum, Holes, Part, build, hole, joint, mm, reach, screw_fits, xyz
from aicad.catalog import UNC6_32
from aicad.core.graph import ModelError
from aicad.hole import HoleError
from aicad.parts import (Board, BearingBlock, FlangeNut, Foot, Nema, PillowBlock, Rail, ShaftSupport, data,
                         drive_data)


def test_a_stated_hole_keeps_its_screw_and_says_it_is_the_makers():
    spec = hole.clearance(M4, d=5 * mm)
    assert (spec.purpose, spec.item, spec.fit, spec.bore_d) == ("clearance", M4, "stated", 5 * mm)
    assert str(spec) == "hole.clearance(M4, d=5*mm)" and spec.seat is None and spec.checks == ()
    text = spec.explain("cnc")
    assert "bore (M4, the maker's): the maker's drawing = 5mm" in text and "screw_fits passes any screw thinner" \
        in text


def test_a_stated_counterbore_is_its_own_size():
    """The BK10's Ø6.6 under Ø10.8 x 5 for M6 (THK A15-332): an M6 head (10mm across, 6 tall) stands 1mm proud."""
    spec = hole.clearance(M6, d=6.6 * mm, cbore=(10.8 * mm, 5 * mm))
    assert spec.seat == "counterbore" and spec.seat_length == 5 * mm and spec.bore_d == 6.6 * mm
    assert [s.d for s in spec.segments] == [10.8 * mm, 6.6 * mm] and spec.recess.value == pytest.approx(-1.0)
    assert str(spec) == "hole.clearance(M6, d=6.6*mm, cbore=(10.8*mm, 5*mm))"
    assert [c.kind for c in spec.checks] == ["under seat"]


@pytest.mark.parametrize("call, words", [
    (lambda: hole.clearance(M5, d=5 * mm), "a 5mm hole does not pass M5 (5mm): name the screw it takes"),
    (lambda: hole.clearance(M4, "loose", d=5 * mm), "takes no fit: drop fit="),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=(10.8 * mm, 5 * mm), recess=1 * mm), "takes no recess="),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=(9 * mm, 5 * mm)), "wider than M6's head (10mm)"),
    (lambda: hole.clearance(M4, d=5 * mm, seat="counterbore"), "cbore=(<its diameter>, <its depth>)"),
    (lambda: hole.clearance(M6, d=6.6 * mm, cbore=10.8 * mm), "(diameter, depth), two lengths"),
])
def test_a_stated_hole_refuses_what_does_not_fit(call, words):
    with pytest.raises(HoleError) as exc:
        call()
    assert exc.value.code == "bad-hole" and words in exc.value.message, exc.value.message


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(80 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        h = data.NEMA23.bolts.value / 2
        self.taps = Holes(hole.tapped(M4), 10 * mm, at=[xyz(x=x * mm, y=y * mm) for x, y in
                                                        ((-h, -h), (h, -h), (h, h), (-h, h))]).through(self.slab.top)
        self.seat = Datum.frame(normal="+z")
        self.port("seat", self.seat)


class Motor(Assembly):
    """A NEMA 23 face down on a plate: its M4 bolts through its Ø5.0 flange holes into the plate's taps."""

    screw = M4

    def build(self):
        self.plate = Plate()
        self.motor = Nema(23).at(0 * mm, 0 * mm, 5 * mm, axis="-z")

    def checks(self):
        yield screw_fits(self.screw, 16 * mm, through=self.motor.screw_holes, into=self.plate.taps)  # 5 flange + 5 gap
        yield reach(self.motor.screw_holes)


def test_the_nema_23s_holes_take_an_m4_through_and_are_reached():
    """R1 §7.1: Novanta's Ø5.0 for M4: screw_fits passes it and reach reads it (the probe's 12 unchecked screws)."""
    result = build(Motor())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    assert data.NEMA23.screw is M4 and "M4" in str(data.NEMA23.extra())


def test_an_m5_does_not_pass_the_nema_23s_hole():
    with pytest.raises(ModelError) as exc:
        screw_fits(M5, 12 * mm, through=Nema(23).record().screw_holes, into=Plate().record().taps)
    assert exc.value.code == "bad-check-args"
    assert "M5 (5mm) does not pass through" in exc.value.message and "the maker's 5mm hole for M4" in \
        exc.value.message, exc.value.message


@pytest.mark.parametrize("part, holes, screw", [
    (lambda: Nema(23), "screw_holes", M4),
    (lambda: FlangeNut("T8"), "holes", M3),
    (lambda: PillowBlock("KFL08"), "holes", M4),
    (lambda: PillowBlock("KP08"), "holes", M4),
    (lambda: BearingBlock("SC8UU"), "through_holes", M3),
    (lambda: BearingBlock("SC10UU"), "through_holes", M4),
    (lambda: ShaftSupport("SK8"), "holes", M5),
    (lambda: Board("arduino_uno"), "mounting_holes", M3),
    (lambda: Foot("720"), "hole", M3),
    (lambda: Rail("MGN12", 100 * mm), "holes", M3),
])
def test_every_bought_parts_holes_name_their_screw(part, holes, screw):
    """R1 §1: each spec's holes from its own `screw`; screw_fits and reach take them."""
    p = part().record()
    h = getattr(p, holes)
    assert h.spec is not None and h.spec.purpose == "clearance" and h.spec.item is screw, h.spec
    assert screw_fits(screw, 30 * mm, through=h, into=Plate().record().taps if screw is M4 else
                      _tapped(screw)) is not None
    assert reach(h) is not None


def _tapped(screw):
    class Taps(Part):
        def build(self):
            self.slab = Box(20 * mm, 20 * mm, 10 * mm)
            self.taps = Holes(hole.tapped(screw), 8 * mm).through(self.slab.top)

    return Taps().record().taps


def test_the_flange_nut_draws_its_own_holes():
    """R1 §1: the T8's Ø3.5 for M3 from its data (the probe's SFU nut was drawn M3 whatever hole_d said)."""
    t8 = FlangeNut("T8").record()
    assert t8.holes.spec.bore_d == 3.5 * mm and t8.holes.spec.item is M3
    mine = dataclasses.replace(data.T8, name="MY_NUT", hole_d=4.5 * mm, pcd=32 * mm, holes=6, screw=M4)
    own = FlangeNut(spec=mine).record()
    assert own.holes.spec.bore_d == 4.5 * mm and own.holes.spec.item is M4 and len(own.holes.at) == 6
    assert own.screws.hardware is M4


def test_a_spec_naming_no_screw_is_refused_naming_the_field():
    """R1 §1: a custom spec (the user's own BK block) declares its screw; a refusal names the field to add."""
    mine = dataclasses.replace(data.KP08, name="MY_BK", screw=None)
    holes = PillowBlock(spec=mine).record().holes
    with pytest.raises(ModelError) as exc:
        screw_fits(M5, 20 * mm, through=holes, into=_tapped(M5))
    assert "its spec names no screw: give it one, PillowBlockSpec(..., screw=M4)" in exc.value.message, \
        exc.value.message
    with pytest.raises(ModelError) as exc:
        reach(holes)
    assert "PillowBlockSpec(..., screw=M4)" in exc.value.message, exc.value.message


def test_any_screw_thinner_than_a_stated_hole_passes_and_a_thicker_one_is_named():
    """R1 §1: screw_fits takes any screw whose major diameter passes a stated hole: an M2.5 in the MGN12 rail's Ø3.5;
    a #6-32 (3.505mm) is 5µm too thick."""
    rail = Rail("MGN12", 100 * mm).record().holes
    assert screw_fits(M2_5, 10 * mm, through=rail, into=_tapped(M2_5)) is not None
    with pytest.raises(ModelError) as exc:
        screw_fits(UNC6_32, 10 * mm, through=rail, into=_tapped(UNC6_32))
    assert "6-32 (3.5052mm) does not pass through rail.holes, the maker's 3.5mm hole for M3" in exc.value.message
