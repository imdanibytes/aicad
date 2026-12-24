"""Bought parts' holes (R1 spec §1, §7.1): a maker's hole of a stated diameter (`hole.clearance(screw, d=, cbore=)`),
read by `screw_fits` (any screw thinner than it) and `reach`; each bought part's holes drawn from its spec's `screw`
(the flange nut's from its own data, not a fixed M3); a spec of your own naming no screw is refused naming the field."""
import dataclasses

import pytest

from aicad import M2, M2_5, M3, M4, M5, M6, Assembly, Box, Datum, Holes, Part, build, hole, mm, reach, screw_fits, xyz
from aicad.catalog import UNC6_32, Bolt
from aicad.hole.screw_fits import screw_field_hint
from aicad.core.graph import ModelError
from aicad.hole import HoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume_props
from aicad.kits.mech import (BallNut, BearingBlock, EndSupport, FlangeNut, Nema, PillowBlock, Rail, ShaftSupport,
                             screw_data)
from aicad.kits.cnc import Board, Bracket, board_data
from aicad.kits.cnc import frame_data
from aicad.kits.mech.catalogue import data
from aicad.parts import Foot, foot_data
from aicad.cards import plain
from aicad.parts.bought import maker_holes, screw_hardware


def test_a_stated_hole_keeps_its_screw_and_says_it_is_the_makers():
    spec = hole.clearance(M4, d=5 * mm)
    assert (spec.purpose, spec.item, spec.fit, spec.bore_d) == ("clearance", M4, "stated", 5 * mm)
    assert str(spec) == "hole.clearance(M4, d=5*mm)" and spec.seat is None and spec.checks == ()
    text = spec.explain(process="cnc")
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


# --- the helpers every bought part draws its holes through (R1 batch) -----------------------------------------------


def test_the_maker_hole_helper_states_the_hole_for_the_specs_screw_or_stays_bare():
    """`maker_holes(screw, d, cbore)`: the stated hole for a spec's screw (its Sourced numbers read plain), a bare
    diameter when the spec names no screw."""
    s = foot_data.KEYSTONE_FEET["720"]
    stated = maker_holes(s.screw, s.hole_d, (s.cb_d, s.cb_depth))
    assert stated.fit == "stated" and stated.item is M3 and stated.bore_d == plain(s.hole_d)
    assert stated.seat == "counterbore" and stated.seat_length == plain(s.cb_depth)
    assert str(maker_holes(M4, 5 * mm)) == "hole.clearance(M4, d=5*mm)"
    bare = maker_holes(None, s.hole_d, (s.cb_d, s.cb_depth))
    assert not hasattr(bare, "fit") and bare.value == pytest.approx(s.hole_d.value)


def test_the_hardware_helper_is_the_port_kwargs_for_a_screw():
    assert screw_hardware(M4) == {"hardware": M4} and screw_hardware(None) == {}


def _no_screw_foot():
    return Foot(spec=dataclasses.replace(foot_data.KEYSTONE_FEET["720"], name="MY_FOOT", screw=None))


def test_a_foot_naming_no_screw_builds_bare_and_the_refusals_name_the_field():
    """R1 review T1-I1: a Foot of your own with no screw (a custom `FootSpec`) builds as it did before R1, its hole and
    counterbore removing what the Keystone's do, and screw_fits / reach name the field to add."""
    from aicad import evaluate
    from aicad.kernel.faces import volume

    mine, stated = _no_screw_foot(), Foot("720")
    assert volume(evaluate(mine).shape) == pytest.approx(volume(evaluate(stated).shape), rel=1e-6)
    record = mine.record()
    holes = record.hole
    assert holes.spec is None and record.screw.hardware is None
    with pytest.raises(ModelError) as exc:
        screw_fits(M3, 8 * mm, through=holes, into=_tapped(M3))
    assert "its spec names no screw: give it one, FootSpec(..., screw=M3)" in exc.value.message, exc.value.message
    with pytest.raises(ModelError) as exc:
        reach(holes)
    assert "FootSpec(..., screw=M3)" in exc.value.message, exc.value.message


@pytest.mark.parametrize("d, screw", [(2.4, "M2"), (3.2, "M3"), (3.5, "M3"), (4.8, "M4"), (5.0, "M4"), (5.5, "M5"),
                                      (6.6, "M6")])
def test_the_field_hint_suggests_the_screw_the_hole_takes(d, screw):
    """R1 review T1: the hint's example screw comes from the hole's own diameter (ISO 273's close to loose holes
    bracket it, else the largest thinner screw), not always M4."""
    mine = dataclasses.replace(data.KP08, name="MY_BK", hole_d=d * mm, screw=None)
    holes = PillowBlock(spec=mine).record().holes
    with pytest.raises(ModelError) as exc:
        reach(holes)
    assert f"PillowBlockSpec(..., screw={screw})" in exc.value.message, exc.value.message


def test_a_board_of_your_own_with_a_small_hole_builds_bare_and_names_the_field():
    """R1 review T1: BoardSpec(screw=) defaults to None like the other specs, so a 2.5mm-holed board builds (it did
    before R1) and screw_fits says which field to give."""
    mine = dataclasses.replace(board_data.ARDUINO_UNO, name="my_board", hole_d=2.5 * mm, screw=None)
    holes = Board(spec=mine).record().mounting_holes
    assert holes.spec is None and holes.r == pytest.approx(1.25)
    with pytest.raises(ModelError) as exc:
        screw_fits(M2_5, 8 * mm, through=holes, into=_tapped(M2_5))
    assert "BoardSpec(..., screw=M2)" in exc.value.message, exc.value.message
    assert all(b.screw is M3 for b in board_data.BOARDS.values())  # the four in the tables keep theirs


def test_a_recess_with_only_a_diameter_does_not_mention_a_counterbore():
    with pytest.raises(HoleError) as exc:
        hole.clearance(M4, d=5 * mm, recess=0.2 * mm)
    assert "cbore" not in exc.value.message and "takes no recess=" in exc.value.message, exc.value.message
    with pytest.raises(HoleError) as exc:
        hole.clearance(M6, d=6.6 * mm, cbore=(10.8 * mm, 5 * mm), recess=1 * mm)
    assert "cbore= states the counterbore's own depth" in exc.value.message, exc.value.message


@pytest.mark.parametrize("part, holes, screw, words", [
    # batch 8 (carry-over 1): the fix names screws whose heads are at least 1mm wider than the hole (was "wider than")
    (lambda: EndSupport("BK10"), "holes", M3, "M3's head (5.5mm) passes through end_support.holes, the maker's 6.6mm "
                                              "hole for M6: use M6, or a screw whose head is at least 7.6mm across "
                                              "(M5 or M6)"),
    (lambda: Nema(23), "screw_holes", M2, "M2's head (3.8mm) passes through nema.screw_holes, the maker's 5mm hole for "
                                          "M4: use M4, or a screw whose head is at least 6mm across (M4)"),
    (lambda: BallNut("SFU2005"), "holes", M3, "the maker's 6.6mm hole for M6: use M6, or a screw whose head is at "
                                              "least 7.6mm across (M5 or M6)"),
    (lambda: Rail("HGR20", 200 * mm), "holes", M3, "M3's head (5.5mm) passes through rail.holes, the maker's 6mm hole "
                                                   "for M5: use M5, or a screw whose head is at least 7mm across (M4 "
                                                   "or M5)"),
])
def test_a_screw_whose_head_passes_through_a_stated_hole_is_refused(part, holes, screw, words):
    """Audit I12: a screw thinner than the maker's hole passed whatever its head: an M3 (head 5.5) in a BK10's 6.6 hole
    engaged and was rated, its head pulling straight through. Its head must be wider than the hole; the fix names the
    screws whose heads bear on it and that pass through it."""
    with pytest.raises(ModelError) as exc:
        screw_fits(screw, 30 * mm, through=getattr(part().record(), holes), into=_tapped(screw))
    assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message
    made = getattr(part().record(), holes)  # batch 8: the hole's own screw passes (an M4's head no longer bears on 6.6)
    assert screw_fits(made.spec.item, 30 * mm, through=made, into=_tapped(made.spec.item)) is not None


@pytest.mark.parametrize("part, holes, screw, words", [
    (lambda: EndSupport("BK10"), "holes", M4, "M4's head (7mm) is only 0.4mm wider than end_support.holes, the "
                                              "maker's 6.6mm hole for M6"),
    (lambda: Bracket("HBLFSN5"), "holes_a", M3, "M3's head (5.5mm) is only 0.2mm wider than bracket.holes_a"),
])
def test_a_head_that_barely_overlaps_the_hole_is_refused(part, holes, screw, words):
    """Carry-over 1: M4 through a BK10's 6.6 bore bore on 0.2mm a side, M3 through an HBLFSN5's 5.3 on 0.1mm: a head
    at least 1mm wider than the hole (assumed), else refused naming the screws whose heads are."""
    with pytest.raises(ModelError) as exc:
        screw_fits(screw, 30 * mm, through=getattr(part().record(), holes), into=_tapped(screw))
    message = exc.value.message
    assert exc.value.code == "bad-check-args" and words in message and "1mm" in message, message
    assert "M5" in message.split(": use ")[1], message


def test_a_head_wider_than_a_stated_counterbore_is_refused_naming_the_screws_that_seat():
    """Batch 10 (fuzz B5): a 6-32's 7.09mm head does not enter a Keystone 728 foot's 6.7mm counterbore; it passed and
    was read as engaging 7.3mm from the counterbore's floor (its head rests on the face: 0.9mm). Refused, naming the
    foot's own screw and the screws whose heads seat. The fasteners spec: the 6-32 is the oval head it is sold as,
    refused a counterbore as a head of another kind; a socket head of M3 7.1mm across is the head too wide."""
    foot = Foot("728").record()
    with pytest.raises(ModelError) as exc:
        screw_fits(UNC6_32, 12 * mm, through=foot.hole, into=_tapped(UNC6_32))
    assert "UNC6_32 is an oval head but foot.hole is counterbored for M3" in exc.value.message
    wide = Bolt(name="M3_WIDE", d=3 * mm, head_d=7.1 * mm, head_h=3 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm, pitch=0.5 * mm)
    with pytest.raises(ModelError) as exc:
        screw_fits(wide, 12 * mm, through=foot.hole, into=_tapped(wide))
    message = exc.value.message
    assert exc.value.code == "bad-check-args", message
    assert ("M3_WIDE's head (7.1mm) does not enter foot.hole's 6.7mm counterbore (the maker's, for M3): it would rest "
            "on the face, not the counterbore's floor: use M3, or a screw whose head is narrower than 6.7mm") in message
    assert "(M3)" in message, message
    assert screw_fits(M3, 12 * mm, through=foot.hole, into=_tapped(M3)) is not None  # its own screw still seats


def test_a_bf_units_holes_say_their_place_along_it_is_assumed():
    """Audit m8: THK does not dimension a BF's two holes along its length; they are centred, and say so."""
    for name in ("BF10", "BF12", "BF15"):
        assert screw_data.END_SUPPORTS[name].extra()["holes_along"].startswith("assumed: centred along"), name
    assert "holes_along" not in screw_data.BK10.extra() and "holes_along" not in screw_data.FF10.extra()
    assert "assumed: centred along its length" in " ".join(EndSupport.__doc__.split())


def test_the_maker_hole_says_its_screws_head_must_bear():
    assert "its head wider than it" in hole.clearance(M4, d=5 * mm).explain(process="cnc")


def test_the_stated_refusal_in_screw_fits_names_what_to_do():
    with pytest.raises(ModelError) as exc:
        screw_fits(M5, 12 * mm, through=Nema(23).record().screw_holes, into=Plate().record().taps)
    assert "use M4, or another screw thinner than 5mm" in exc.value.message, exc.value.message


def test_the_nema_23s_assumed_screw_says_so():
    """R1 review T1: the M4 is assumed (no drawing names it): its sources' notes begin "assumed:" and the catalog line
    says so; NEMA 17's tapped M3 is the drawing's own and carries no label."""
    from aicad.cards import nema_motor

    assert nema_motor.M4_TYPICAL.note.startswith("assumed:") and data.NEMA23_SCREW.note.startswith("assumed:")
    assert data.NEMA23.extra()["screw"].startswith("M4 (assumed:") and data.NEMA17.extra()["screw"] == "M3"


def _volume(part) -> float:
    return volume_props(evaluate(part).body.shape).Mass()


@pytest.mark.parametrize("part, spec, kwargs", [
    (Rail, data.MGN12, {"length": 100 * mm}),
    (EndSupport, screw_data.BK10, {}),  # a block
    (EndSupport, screw_data.FK10, {}),  # a flange
])
def test_a_spec_naming_no_screw_keeps_its_counterbore(part, spec, kwargs):
    """R1 batch 2: a bare hole cannot state a counterbore, but the maker's counterbore is still on the drawing: a Rail
    or an EndSupport of your own naming no screw cuts it as its own blind hole (as the Foot does), so it weighs and
    looks what the stated one does."""
    stated = _volume(part(spec=spec, **kwargs))
    bare = _volume(part(spec=dataclasses.replace(spec, screw=None), **kwargs))
    assert bare == pytest.approx(stated, rel=1e-6), (bare, stated)


def test_the_nema_23_label_is_only_the_catalogs_and_a_spec_with_no_screw_does_not_crash():
    """R1 batch 2: "assumed: no maker drawing names the bolt" is the catalog NEMA 23's (its drawing gives the hole);
    a through-bolted spec of your own that names its bolt from its drawing is not labelled assumed, and a spec naming no
    screw says so rather than raising."""
    assert data.NEMA23.extra()["screw"].startswith("M4 (assumed:")
    mine = dataclasses.replace(data.NEMA23, screw=M5, screw_source=None, source="the maker's drawing")
    assert mine.extra()["screw"] == "M5"
    bare = dataclasses.replace(data.NEMA23, screw=None, screw_source=None)
    assert "no screw" in bare.extra()["screw"] and "screw=" in bare.extra()["screw"], bare.extra()
    assert data.NEMA17.extra()["screw"] == "M3"


def test_the_helical_couplers_rating_note_begins_assumed():
    assert data.HELICAL_RATED.note.startswith("assumed:")


@pytest.mark.parametrize("query, kind, needle", [
    ("arduino_uno", "board", "screw=M3"),
    ("keystone 720", "foot", "screw=M3"),
])
def test_the_your_own_lines_for_a_board_and_a_foot_show_the_screw(capsys, query, kind, needle):
    """R1 batch 2: a custom board or foot builds bare without `screw=`; its example says where to give one."""
    from aicad.cli import main
    from aicad.replies import own_lines

    assert any(needle in line for line in own_lines(kind)), own_lines(kind)
    assert main(["catalog", query]) == 0
    own = [line for line in capsys.readouterr().out.splitlines() if line.startswith(("your own: ", "  ("))]
    assert any(needle in line for line in own), own


@pytest.mark.parametrize("part, spec, holes, port", [
    (FlangeNut, data.T8, "holes", "screws"),
    (ShaftSupport, data.SK8, "holes", "screws"),
    (BearingBlock, data.SC8UU, "through_holes", "through"),
    (PillowBlock, data.KFL08, "holes", "screws"),
    (Board, board_data.ARDUINO_UNO, "mounting_holes", "mounting"),
    (Nema, data.NEMA23, "screw_holes", "screws"),
    (Rail, data.MGN12, "holes", "screws"),
    (Foot, foot_data.KEYSTONE_FEET["720"], "hole", "screw"),
    (BallNut, screw_data.NUT_1204, "holes", "screws"),
    (EndSupport, screw_data.BK10, "holes", "screws"),
    (EndSupport, screw_data.FK10, "holes", "screws"),
])
def test_a_spec_naming_no_screw_draws_bare_holes_at_every_site(part, spec, holes, port):
    """R1 review T1-I2: every bought part draws its holes through `maker_holes` and its port through
    `screw_hardware`: a spec of your own with no `screw` gets a bare hole and a port with no hardware, whichever
    part it is; screw_fits and reach then name the spec's field (the one test of the helpers' use at each site)."""
    built = part(spec=dataclasses.replace(spec, screw=None)).record()
    made = getattr(built, holes)
    assert made.spec is None and made.r > 0, (part, made.spec)
    assert getattr(built, port).hardware is None
    assert "its spec names no screw: give it one" in screw_field_hint(made), (part, screw_field_hint(made))


# --- batch 8 (M2): a bought part's holes are drilled from the side its screw heads sit ------------------------------


def _tapped_plate(screw, pitch):
    class TappedPlate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.slab = Box(80 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
            self.taps = Holes(hole.tapped(screw), 10 * mm, at=[xyz(x=-pitch / 2, y=0 * mm), xyz(x=pitch / 2, y=0 * mm)]
                              ).through(self.slab.top)

    return TappedPlate()


@pytest.mark.parametrize("make, pitch, screw, length", [
    (lambda: PillowBlock("KFL08"), data.KFL08.hole_pitch, M4, 20 * mm),  # 11 of flange, 9 into the plate
    (lambda: PillowBlock("KP08"), data.KP08.hole_pitch, M4, 35 * mm),  # 29 of block, 6 into the plate
    (lambda: ShaftSupport("SK8"), data.SK8.hole_pitch, M5, 12 * mm),  # 6 of base, 6 into the plate
])
def test_a_housed_bearing_and_a_shaft_support_screw_down_onto_a_tapped_plate(make, pitch, screw, length):
    """M2: the KFL08, KP08 and SK8 holes were drilled from their mounting face, so screw_fits into a plate's taps said
    they "face opposite ways" and reach brought the key from under the plate: drilled from the top (the flange's, the
    foot's, the base plate's), both pass."""
    class Mounted(Assembly):
        def build(self):
            self.plate = _tapped_plate(screw, plain(pitch))
            self.block = make()

        def checks(self):
            yield screw_fits(screw, length, through=self.block.holes, into=self.plate.taps)
            yield reach(self.block.holes)

    result = build(Mounted())
    assert result.ok and len(result.checks) == 2 and all(c.passed for c in result.checks), \
        [(c.passed, c.message) for c in result.checks] + [d.message for d in result.diagnostics]


@pytest.mark.parametrize("length", [35, 50])
def test_a_kp08s_screw_length_is_said_to_run_its_envelope_not_its_foot(length):
    """Batch 9 (review of M2): a KP08's holes are drilled from the top of its 29mm envelope, its foot not drawn (no
    source gives its thickness), so screw_fits fits it with M4x35, not the short screw a real one's foot ears take.
    Its pass and its failure's stock length say the length is the envelope's; a KFL08 (its flange drawn) says not."""
    class Mounted(Assembly):
        def build(self):
            self.plate = _tapped_plate(M4, plain(data.KP08.hole_pitch))
            self.block = PillowBlock("KP08")

        def checks(self):
            yield screw_fits(M4, length * mm, through=self.block.holes, into=self.plate.taps)

    [c] = build(Mounted()).checks
    assert "its foot not drawn: the screw runs the block's 29mm height" in c.message, c.message
    assert "M4x35" in c.message and c.passed == (length == 35), c.message

    class Flanged(Mounted):
        def build(self):
            self.plate = _tapped_plate(M4, plain(data.KFL08.hole_pitch))
            self.block = PillowBlock("KFL08")

    [c] = build(Flanged()).checks
    assert "foot not drawn" not in c.message, c.message


# --- batch 8 (carry-over 21): every new bought part's holes, screwed down and reached ---------------------------------


PLATE_T = 25  # mm: deep enough for an M6's 3·d of thread


def _plate_for(points, axis: str, screw):
    """A steel plate tapped for `screw` under each hole `point` (the hole's mouth, the part's own axes), its face on
    the part's mounting plane (z = 0, or x = 0 for a bracket's leg b), drilled along `axis` as the part's holes are."""
    t, d = PLATE_T * mm, 3 * screw.d.value * mm
    us = [p[1 if axis == "-x" else 0] for p in points]
    vs = [p[2 if axis == "-x" else 1] for p in points]
    cu, cv = (min(us) + max(us)) / 2 * mm, (min(vs) + max(vs)) / 2 * mm
    span = (max(max(us) - min(us), max(vs) - min(vs)) + 60) * mm

    class TappedPlate(Part):
        process = "cnc"
        material = "steel"

        def build(self):
            if axis == "-z":
                self.slab = Box(span, span, t).at(cu, cv, -t)
                at = [xyz(x=p[0] * mm, y=p[1] * mm) for p in points]
                self.face = Datum.frame(normal="+z")
            elif axis == "+z":
                self.slab = Box(span, span, t).at(cu, cv, 0 * mm)
                at = [xyz(x=p[0] * mm, y=p[1] * mm) for p in points]
                self.face = Datum.frame(normal="-z")
            else:
                self.slab = Box(t, span, span).at(-t / 2, cu, cv - span / 2)
                at = [xyz(y=p[1] * mm, z=p[2] * mm) for p in points]
                self.face = Datum.frame(normal="+x")
            self.taps = Holes(hole.tapped(screw), d, at=at).through(self.face)

    return TappedPlate()


def _mounted(make, holes_name: str, axis: str):
    """`make()`'s `holes_name` screwed into a tapped plate on its mounting plane with the shortest stock screw that
    engages 1·d to 3·d (`fitting_length`, its grip from the hole's mouth less its counterbore to the plane), and
    reached."""
    from aicad.hole.checks import bearing_depth, fitting_length
    from aicad.hole.kernel.hole_checks import hole_axes

    built = evaluate(make())
    holes = getattr(built.part, holes_name)
    screw, points = holes.spec.item, [a.point for a in hole_axes(built, holes)]
    k = {"-z": 2, "+z": 2, "-x": 0}[axis]
    grip = max(abs(p[k]) for p in points) - bearing_depth(holes.spec)
    length = fitting_length(screw, grip, screw.d.value, 3 * screw.d.value)
    assert length is not None, (holes.path, grip)

    class Mount(Assembly):
        def build(self):
            self.plate = _plate_for(points, axis, screw)
            self.part = make()

        def checks(self):
            yield screw_fits(screw, length * mm, through=getattr(self.part, holes_name), into=self.plate.taps)
            yield reach(getattr(self.part, holes_name))

    return Mount()


NEW_HOLES = ([(f"EndSupport {n}", (lambda n=n: EndSupport(n)), "holes", "-z") for n in screw_data.END_SUPPORTS]
             + [(f"BallNut {n}", (lambda n=n: BallNut(n)), "holes", "+z") for n in screw_data.BALL_NUTS]
             + [(f"Rail {n}", (lambda n=n: Rail(n, 200 * mm)), "holes", "-z") for n in data.RAILS]
             + [(f"Bracket {n} {h}", (lambda n=n: Bracket(n)), h, axis) for n in frame_data.BRACKETS
                for h, axis in (("holes_a", "-z"), ("holes_b", "-x"))])


@pytest.mark.parametrize("what, make, holes_name, axis", NEW_HOLES, ids=[w for w, *_ in NEW_HOLES])
def test_every_new_bought_parts_holes_screw_down_and_are_reached(what, make, holes_name, axis):
    """Carry-over 21 (spec §7.1): every END_SUPPORTS, BALL_NUTS, RAILS and BRACKETS entry's holes pass screw_fits with
    their named screw into a plate tapped under them, and reach reads them (the R1 test only built the check objects
    of the older parts)."""
    result = build(_mounted(make, holes_name, axis))
    ours = [c for c in result.checks if c.name.startswith(("screw_fits", "reach"))]
    assert result.ok and len(ours) == 2 and all(c.passed for c in result.checks), \
        [(c.name, c.passed, c.message) for c in result.checks] + [d.message for d in result.diagnostics]
