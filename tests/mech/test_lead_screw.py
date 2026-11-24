"""Lead screws and slides proved over their stroke (D1 Task 7, spec §4, §9.2): a lead-screw slide passes turns
over its stroke and fails when the stroke is too long, naming the position; a collision between two samples is still
found (the continuous refinement); the load-path note; LeadScrewPair's relation and refusals; Rack.for_stroke."""
import math

import pytest

from aicad import Assembly, Box, Datum, Holes, Part, Pose, build, deg, hole, joint, mm, xyz
from aicad.kits import mech
from aicad.kits.mech import LM8UU, FlangeNut, LeadScrew, LinearBearing, Rod, lead_screw
from aicad.core.graph import ModelError
from aicad.kits.mech.catalogue.data import FlangeNutSpec

ROD_X = 25 * mm


class Base(Part):
    """The stand's base, z 0..8, the rods' slide bores through it; the top plate is another, at z 120."""

    process = "fdm"

    def build(self):
        self.slab = Box(80 * mm, 30 * mm, 8 * mm)
        self.seats = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=-ROD_X, y=0 * mm), xyz(x=ROD_X, y=0 * mm)]).through(
            self.slab.top)


class Carriage(Part):
    """A 70 x 24 x 24mm block on two LM8UU, the T8 nut's body up through it; `nut` its underside (the flange under
    the carriage, so its weight bears on it), `nut_top` its top (the flange on top: the carriage hangs)."""

    process = "fdm"

    def build(self):
        self.block = Box(70 * mm, 24 * mm, 24 * mm)
        self.pockets = Holes(hole.bore(LM8UU, fit="press"), at=[xyz(x=-ROD_X, y=0 * mm), xyz(x=ROD_X, y=0 * mm)]).through(
            self.block.top)
        self.nut_bore = Holes(hole.bore(10 * mm, fit="slide"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
        self.under = Datum.frame(normal="-z")
        self.over = Datum.frame(at=(0 * mm, 0 * mm, 24 * mm), normal="+z")
        self.port("nut", self.under)
        self.port("nut_top", self.over)


class Tab(Part):
    """A 6 x 6 x 2mm tab at z 46..48, in the carriage's way between the 0 and 30mm samples."""

    def build(self):
        self.box = Box(6 * mm, 6 * mm, 2 * mm)


class Stand(Assembly):
    """A lead-screw stage: base, top plate at z 120, two rods, a Tr8x2 screw (z 12..112), the carriage on four
    LM8UU (two per rod: one here), its T8 nut under it; the carriage built at z 20."""

    flip = False
    tab = False
    near = False

    def build(self):
        self.base = Base()
        self.top = Base().at(0 * mm, 0 * mm, 120 * mm)
        self.rods = Rod(8 * mm, length=124 * mm).at_each([Pose(sx * ROD_X, 0 * mm, 2 * mm) for sx in (-1, 1)])
        self.screw = LeadScrew("Tr8x2", 100 * mm).at(0 * mm, 0 * mm, 12 * mm)
        self.carriage = Carriage().at(0 * mm, 0 * mm, 20 * mm)
        self.bearings = LinearBearing("LM8UU").at_each([Pose(sx * ROD_X, 0 * mm, 20 * mm) for sx in (-1, 1)])
        self.nut = FlangeNut("T8")
        joint(self.carriage.nut_top if self.flip else self.carriage.nut, self.nut.flange)
        if self.tab:
            self.stop = Tab().at(30 * mm, -8 * mm, 46 * mm)
        if self.near:  # 2mm beside the carriage's path (x 37..43): its boxes never within 1mm, but close enough
            self.beside = Tab().at(40 * mm, -8 * mm, 46 * mm)

    def train(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        return mech.Train([(lead, self.screw, self.nut)], carried=[(self.carriage, self.nut), (self.bearings, self.nut)],
                          rides=[self.rods])

    over = 60 * mm
    steps = None

    def checks(self):
        yield mech.turns_ok(self, self.train(), over=self.over, steps=self.steps)


def stroke(**attrs):
    [check] = build(type("S", (Stand,), attrs)()).checks
    return check


def test_a_lead_screw_slide_passes_over_its_stroke():
    """Spec §9.2: a lead-screw slide passes turns over its stroke."""
    check = stroke()
    assert check.status == "pass", check.message
    assert "11 steps" in check.message and "(nut +60mm)" in check.message, check.message


def test_a_stroke_too_long_fails_naming_the_position():
    """Spec §9.2: ... and fails when its stroke is too long: the carriage meets the top plate at 76mm."""
    check = stroke(over=100 * mm)
    assert check.status == "fail" and check.code is None, check.message
    assert "carriage" in check.message and "top" in check.message and "(nut +" in check.message, check.message
    # fix round 1 (review Minor 1): the first contact, bisected from the last clear step to 0.1mm, not the 80mm step
    assert "(nut +76" in check.message, check.message


def test_the_first_contact_is_named_not_the_first_touching_step():
    """The tab meets the carriage's top at 2mm: the 6mm step touches, the position named is the first contact."""
    check = stroke(tab=True)
    assert check.status == "fail" and "(nut +2" in check.message, check.message


def test_a_part_beside_the_stroke_is_measured_between_the_steps():
    """Fix round 1 (review Minor 6): a pair whose boxes are never within 1mm at a step but close enough to meet
    between two is bisected and proved apart, and the pass says so rather than counting it skipped."""
    check = stroke(near=True)
    assert check.status == "pass", check.message
    assert "1 measured only between the steps" in check.message, check.message


def test_a_collision_between_two_samples_is_found():
    """Spec §4: a collision anywhere along the stroke fails: the tab lies between the 0 and 30mm samples."""
    check = stroke(tab=True, steps=2)
    assert check.status == "fail" and "stop" in check.message, check.message


def test_the_screw_turns_minus_lead_per_turn():
    lead = mech.LeadScrewPair(LeadScrew("Tr8x2", 100 * mm), FlangeNut("T8"))
    assert lead.lead == 2 * mm and lead.travel(360 * deg) == -2 * mm
    assert mech.LeadScrewPair(lead_screw("Tr8x8(P2)")).travel(-90 * deg) == 2 * mm


def test_lead_screw_refusals():
    from aicad.kits.mech import GearError

    with pytest.raises(GearError) as exc:
        mech.LeadScrewPair(Rod(8 * mm, 100 * mm))
    assert "a LeadScrew part or a lead screw spec" in exc.value.message
    ten = FlangeNutSpec("T10", *(v * mm for v in (10, 22, 3.5, 15, 10, 3.5, 16)))
    with pytest.raises(GearError) as exc:
        mech.LeadScrewPair(lead_screw("Tr8x2"), ten)
    assert "for a 10mm screw" in exc.value.message


def test_the_flange_on_top_raises_the_load_path_note():
    hanging = build(type("H", (Stand,), {"flip": True, "checks": lambda self: iter(())})())
    notes = [d for d in hanging.diagnostics if d.code == "load-path"]
    assert len(notes) == 1 and notes[0].level == "info", [(d.code, d.message) for d in hanging.diagnostics]
    assert "put the flange under the carriage so the load bears on it" in notes[0].message
    standing = build(type("U", (Stand,), {"checks": lambda self: iter(())})())
    assert not [d for d in standing.diagnostics if d.code == "load-path"]


def test_rack_for_stroke_keeps_the_pinion_engaged():
    pinion = mech.GearSpec(24, 1.5 * mm)
    p = math.pi * 1.5
    length = mech.Rack.for_stroke(mech.RackSpec.of(pinion), 100 * mm, pinion)
    assert length.value == pytest.approx(math.ceil((100 + 39 + 2 * p) / p) * p)
    assert mech.Rack.for_stroke(pinion, 100 * mm, pinion, margin=0 * mm).value == pytest.approx(
        math.ceil(139 / p) * p)


G20 = mech.GearSpec(20, 1 * mm)


class Geared(Stand):
    """The stand's screw driven through a 1:1 spur pair on its shaft (a gear link before the lift link)."""

    def build(self):
        super().build()
        self.drive = mech.SpurGear(G20, 6 * mm).at(0 * mm, -40 * mm, 114 * mm)
        p = mech.Mesh(G20, G20).pose_b(angle_a=0 * deg, at=90 * deg)
        self.driven = mech.SpurGear(G20, 6 * mm).at(Pose(p.u, p.v - 40 * mm, 114 * mm, p.turn))

    def train(self):
        lead = mech.LeadScrewPair(self.screw, self.nut)
        return mech.Train([(mech.Mesh(G20, G20), self.drive, self.driven), (lead, self.screw, self.nut)],
                          same_shaft=[(self.driven, self.screw)],
                          carried=[(self.carriage, self.nut), (self.bearings, self.nut)], rides=[self.rods])


def test_a_geared_lead_screw_train_sweeps_its_gears_and_its_stroke():
    """A gear link before the lift link: its pair measured at each sample (with its slack), the stroke swept."""
    [check] = build(Geared()).checks
    assert check.status == "pass", check.message
    assert "drive +10800deg (nut +60mm)" in check.message and "geared.drive and geared.driven" in check.message


def test_the_train_and_its_poses_read_the_lift():
    s = Stand().record()
    train = s.train()
    assert train.kind(s.nut) == "lift" and train.driver(s.nut) is s.screw and train.along(s.nut) is None
    assert train.input_for(s.nut, 60 * mm).value == pytest.approx(-10800)
    assert train.poses(-720 * deg)[s.nut].n.value == pytest.approx(4)
    assert train.input_at(s.nut, 4 * mm).value == pytest.approx(-720)
    assert s.bearings[0] in dict(train.carried) and train.rides == tuple(s.rods.instances)


def test_lead_screw_turns_refusals():
    s = Stand().record()
    lead = mech.LeadScrewPair(s.screw, s.nut)
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(s, s.train())
    assert exc.value.code == "bad-check-args" and "needs over=" in exc.value.message
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(s.screw, s.nut, lead)
    assert "its nut's stroke is a train's" in exc.value.message
    from aicad.kits.mech import GearError

    slide = mech.Slide(s.carriage, along="+z", range=(0 * mm, 60 * mm))
    with pytest.raises(GearError) as exc:
        mech.Train([(mech.Mesh(G20, G20), s.screw, slide)])
    assert "b is a Slide only for a lead screw" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(lead, s.nut, s.screw)])
    assert "the screw first" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(lead, s.screw, s.nut), (mech.Mesh(G20, G20), s.nut, s.carriage)])
    assert "a lead screw's nut drives nothing" in exc.value.message


def test_a_carriage_run_into_the_gear_that_drives_the_screw_fails():
    """Fix round 1 (review Important 1): the stroke is swept against the train's own turning members, all but the
    screw and the rides: at 73mm the carriage's top (117mm) meets the driven gear (from 114mm), first at 70mm."""
    check = build(type("G", (Geared,), {"over": 73 * mm})()).checks[0]
    assert check.status == "fail" and check.code is None, check.message
    assert "g.carriage and g.driven" in check.message and "(nut +70" in check.message, check.message


# check levels: these tests mean the certified sweep (the exact pose a part first meets). Rebound here, at the end, so
# no line above moves: the e4 members golden records this module's lines (its rigs' sources); `build` is read when a
# test calls it.
from tests.helpers import swept_in_full  # noqa: E402

build = swept_in_full(build)
