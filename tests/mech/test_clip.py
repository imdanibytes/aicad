"""`Clip` (W2 spec §2 to §4): a bought clip declared in one line on its host's face. It sits on the face under `at`, is
drawn as its row's envelope, cuts its mount in its host by the host's process (a tapped hole in machined aluminium, a
hole and a back pocket in a printed plate, nothing for an adhesive base), and gives the cable its height: the cable
passes straight across its width at its axis (H + D/2 on a tie base), the way that turns less. It moves with its host,
joins nothing in holds and is never paired with its cables. Its refusals are `bad-clip`, at its line.

The rig: a 12mm 6061 base (its top at z 0), a 6mm printed PETG plate beside it, an upright on the base; a CF9_4X05
(5.5mm) from a junction on the upright down to an HT_MB4A screwed to the base and along the base to a ferrule's
terminal; an HT_157_04130 on the printed plate."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, joint, mm, no_interference, xyz
from aicad.kits.wiring.kernel.solve import solve_cable
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.kits.wiring import FERRULE_05, JST_VH, Cable, Clip, ClipError, cables_ok
from aicad.kits.wiring import clip_rules as clr

R = 2.75  # the CF9_4X05's radius
AXIS = 4.7 + R  # its axis over the base on an HT_MB4A: H + D/2


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("t", self.t_frame, hardware=FERRULE_05)


class Plate(Part):
    process = "fdm"
    material = "petg"
    t: Length = 6 * mm

    def build(self):
        self.body = Box(60 * mm, 40 * mm, self.t).at(0 * mm, 0 * mm, -self.t)


class Upright(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 100 * mm, 150 * mm).at(105 * mm, 0 * mm, 0 * mm)
        self.j_frame = Datum.frame(at=(95 * mm, 0 * mm, 100 * mm), normal="-x")
        self.port("j", self.j_frame, hardware=JST_VH)


class Rig(Assembly):
    def build(self):
        self.base = Base()
        self.plate = Plate().at(0 * mm, 160 * mm, 0 * mm)
        self.upright = Upright()
        self.c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.c2 = Clip("HT_157_04130", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        self.c3 = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=100 * mm, y=-60 * mm), along="y")
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.c1])

    def checks(self):
        yield from cables_ok(self, by=[])
        yield no_interference(self.cable, self.c1)


@pytest.fixture(scope="module")
def rig():
    result = build(Rig())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return result


def _box(built, name):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib

    box = Bnd_Box()
    BRepBndLib.Add_s(built.children[name].body.shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())


def test_a_clip_sits_on_its_hosts_face_drawn_as_its_envelope(rig):
    lo, hi = _box(rig.built, "c1")
    assert lo == pytest.approx((-14, -14, 0), abs=1e-6) and hi == pytest.approx((14, 14, 4.7), abs=1e-6)
    lo, hi = _box(rig.built, "c2")  # its head on the plate's top, its envelope behind the panel 18.5mm down
    assert hi[2] == pytest.approx(6.0, abs=1e-6) and lo[2] == pytest.approx(-(3.5 + 15), abs=1e-6)
    assert (lo[1] + hi[1]) / 2 == pytest.approx(160, abs=1e-6)


def test_its_mount_is_cut_by_the_hosts_process(rig):
    """W2 spec §3, §13: tapped M3 in 6061 (a 2.5mm drill, 6mm of thread: 2·d, drilled 0.5·D past it: 7.5mm); in
    the 6mm printed plate a 6.7mm hole (6.5, the window's middle, + 0.2mm [fits] hole) and a 10.9mm pocket from the back leaving a 3.5mm web; the
    adhesive MB3A cuts nothing (no c3_mount)."""
    base = volume(rig.built.children["base"].local_body.shape)
    assert 400 * 200 * 12 - base == pytest.approx(math.pi * 1.25 ** 2 * 7.5, rel=1e-6)
    plate = volume(rig.built.children["plate"].local_body.shape)
    assert 60 * 40 * 6 - plate == pytest.approx(math.pi * 3.35 ** 2 * 3.5 + math.pi * 5.45 ** 2 * 2.5, rel=1e-6)
    root = rig.built.part
    assert {"c1_mount", "c2_mount"} <= {f.name for f in root.cuts} and "c3_mount" not in vars(root)
    assert root.c1_mount.target is root.base and root.c1_mount.tools == (root.c1,)


def test_the_cable_runs_straight_through_the_clip_at_its_axis(rig):
    """It comes from the upright (+x) and goes on to the terminal (−x): it passes the clip along −x, straight across its
    28mm at H + D/2 over the base, the free spans' arcs outside it."""
    root = rig.built.part
    solved = solve_cable(rig.built, root.cable)
    [held] = solved.held
    assert held.length == pytest.approx(28) and held.way_in.direction == pytest.approx((-1, 0, 0))
    assert held.way_in.point == pytest.approx((14, 0, AXIS)) and held.way_out.point == pytest.approx((-14, 0, AXIS))
    assert [f.b for f in solved.free][0] == "c1.cable" and solved.free[1].way_a.point == pytest.approx((-14, 0, AXIS))


def test_cables_ok_passes_and_the_length_counts_the_straight(rig):
    rules = {c.name: c for c in rig.checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    seated = rules["cables_ok(cable): seated"].message
    assert "c1.cable in HT_MB4A on base (a catalogue clip: on its face by construction" in seated, seated
    length = rules["cables_ok(cable): length"].message
    assert "+ clips 28mm (straight through 1 clip)" in length, length
    near = rules["no_interference(cable, c1)"].message
    assert "c1 holds" in near and "fits rule" in near, near


class OnAPlate(Assembly):
    """One push mount on a printed plate `t` thick."""

    row = "HT_157_04130"
    t = 6.0

    def build(self):
        self.plate = Plate(t=self.t * mm)
        self.c = Clip(self.row, on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")


PUSH = ("HT_157_04130", "HT_150_15493", "HT_156_00235", "HT_151_00229", "PANDUIT_PBMS_H25")


@pytest.mark.parametrize("row", PUSH)
@pytest.mark.parametrize("t", [3.0, 6.0, 25.0])
def test_a_push_mount_never_overlaps_its_host(row, t):
    """Task 3 review m2 (controller decision): its stem is drawn at its hole's diameter (the window's middle, never
    over the hole cut) through the panel, down to its panel's maximum, and the envelope behind only below that: on a
    3mm plate (a hole through) and on a 6mm one (a hole and a pocket from the back) it shares no volume with its host.
    A fir tree grips the hole's wall, its stem the hole's diameter its whole depth: in a 25mm plate's blind hole too
    (a snap-in row is refused there)."""
    from aicad.kits.wiring import clip

    if t == 25.0 and not clip(row).grips_wall:
        pytest.skip("a snap-in push mount is refused in a blind hole (test_its_refusals_name_the_fix's kind)")
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common

    result = build(type("P", (OnAPlate,), {"row": row, "t": t})())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    plate, clip_ = (result.built.children[n].body.shape for n in ("plate", "c"))
    common = BRepAlgoAPI_Common(plate, clip_)
    common.Build()
    assert volume(common.Shape()) == pytest.approx(0, abs=1e-6)


def test_a_push_mounts_head_is_drawn_from_both_sides_of_its_footprint():
    """Fix batch A's concern: the push button's head is 6.6mm along by 10.7mm across and 10.2mm high (its drawing), drawn
    so, not as a 6.6mm round; its 6.4mm stem through its 3mm panel and its 10.55mm envelope 15mm behind it. A round head
    (equal sides: aicad's typical) is still drawn round, a fir tree's stem the hole's diameter its whole depth."""
    from aicad.kits.wiring import clip

    result = build(type("P", (OnAPlate,), {"row": "HT_151_00229", "t": 3.0})())
    c = result.built.children["c"]
    want = 6.6 * 10.7 * 10.2 + math.pi * 3.2 ** 2 * 3.0 + math.pi * (10.55 / 2) ** 2 * 15
    assert volume(c.body.shape) == pytest.approx(want, rel=1e-6)
    lo, hi = _box(result.built, "c")
    assert (hi[1] - lo[1], hi[2]) == pytest.approx((10.7, 10.2), abs=1e-6)
    fir = clip("HT_157_04130")
    assert fir.footprint[0].value == fir.footprint[1].value
    result = build(type("P", (OnAPlate,), {"row": "HT_157_04130", "t": 3.0})())
    across = fir.footprint[0].value  # a fir tree: its 6.5mm stem its whole 18.5mm depth (it grips the hole's wall)
    want = math.pi * (across / 2) ** 2 * fir.height.value + math.pi * 3.25 ** 2 * (3.5 + 15)
    assert volume(result.built.children["c"].body.shape) == pytest.approx(want, rel=1e-6)


def test_a_mount_is_keyed_by_its_shapes_exact_values():
    """Task 3 review m5: two mounts whose words read alike (a tie slot's bridge printed to 3 figures) but whose shapes
    differ never share a cut key."""
    from types import SimpleNamespace

    from aicad.kits.wiring.kernel.clip_bodies import ClipMount

    clip_ = SimpleNamespace(spec=SimpleNamespace(name="TIE_SLOT"), fix=None, tie=SimpleNamespace(name="HT_T50R"))
    keys = []
    for bridge in (2.0001, 2.0002):
        built = SimpleNamespace(_seats={id(clip_): SimpleNamespace(wall=10.0)}, _mounts={id(clip_): clr.Mount(
            (clr.Block((0.0, 0.0, -1.0), (bridge, 5.0, 1.7)),), "two slots, a 2mm bridge")})
        keys.append(ClipMount(built, clip_).key())
    assert keys[0] != keys[1]


class Carriage(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 10 * mm)


class Moving(Assembly):
    def build(self):
        self.carriage = Carriage()
        self.on_it = Clip("HT_MB3A", on=self.carriage, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        self.slide = mech.Slide(self.carriage, along="+x", range=(-10 * mm, 10 * mm))


def test_it_moves_with_its_host():
    rig = Moving()
    rig.record()
    assert any(p is rig.on_it for p in rig.slide.moving)


class Post(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 20 * mm)
        self.bottom_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("bottom", self.bottom_frame)
        self.p_frame = Datum.frame(at=(30 * mm, 0 * mm, 20 * mm), normal="+z")
        self.port("p", self.p_frame)


class Marked(Base):
    def build(self):
        super().build()
        self.mark_frame = Datum.frame(at=(100 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("mark", self.mark_frame)


class AtAPort(Assembly):
    """A clip at a frame port of a post placed by a joint declared after the clip (Task 3 review I1)."""

    def build(self):
        self.base = Marked()
        self.post = Post()
        self.c1 = Clip("HT_MB3A", on=self.base, face="+z", at=self.post.p, along="x")
        joint(self.base.mark, self.post.bottom)


def test_a_clip_at_a_port_waits_for_that_ports_part():
    """Its `at` port is read where its part lands: the post is jointed to x 100, so its port p (30mm along it) is at
    x 130, and the clip sits there on the base's top, not at the port's unplaced x 30."""
    result = build(AtAPort())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    lo, hi = _box(result.built, "c1")
    assert (lo[0] + hi[0]) / 2 == pytest.approx(130, abs=1e-6) and lo[2] == pytest.approx(0, abs=1e-6)


class Below(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -52 * mm)
        self.t_frame = Datum.frame(at=(-150 * mm, 0 * mm, (-40 + 3.5) * mm), normal="+x")
        self.port("t", self.t_frame)


class Rider(Carriage):
    def build(self):
        super().build()
        self.j_frame = Datum.frame(at=(30 * mm, 0 * mm, (10 + 4.7 + 3.5) * mm), normal="-x")
        self.port("j", self.j_frame)


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(14 * mm, 9 * mm, 9 * mm)


class Carrying(Assembly):
    """A carriage sliding 10mm either way with an HT_MB4A on its top, a CF10_4X05C from a junction on it through the
    clip and down to a terminal on a plate below; a block over the carriage's top beside the cable, 2mm clear of the
    clip's +x side as built (`block_x`, its centre)."""

    block_x = 23.0

    def build(self):
        self.below = Below()
        self.carriage = Rider()
        self.block = Block().at(self.block_x * mm, -9.5 * mm, 11 * mm)
        self.on_it = Clip("HT_MB4A", on=self.carriage, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
        self.slide = mech.Slide(self.carriage, along="+x", range=(-10 * mm, 10 * mm))
        self.cable = Cable("CF10_4X05C", ends=(self.carriage.j, self.below.t), via=[self.on_it])

    def checks(self):
        yield mech.turns_ok(self, self.slide)


def test_a_pose_moves_the_clip_with_its_host():
    """Task 3 review m6: the slide carries the clip, at every step: 10mm along, it meets the block it clears as built
    (its +x side at 14mm, the block from 16mm); with the block 30mm further on, nothing meets."""
    [check] = build(Carrying()).checks
    assert not check.passed and "carrying.on_it and carrying.block touch or overlap" in check.message, check.message
    [check] = build(type("Far", (Carrying,), {"block_x": 53.0})()).checks
    assert check.passed, check.message


def test_turns_never_sweeps_a_cable_against_its_own_clip():
    """Task 3 review m6: the cable rests on its clip (its axis at H + d/2) at every step; turns re-solves it and leaves
    its own clip out of its sweep (their fit is cables_ok's), and still sweeps it against the rest."""
    from aicad.kits.mech.checks import _belt_pairs

    part = type("Far", (Carrying,), {"block_x": 53.0})()
    part.record()
    pairs = {(a.name, b.name) for a, b in _belt_pairs(part, (part.cable,), ())}
    assert ("cable", "on_it") not in pairs and ("cable", "block") in pairs, pairs
    [check] = build(part).checks
    assert check.passed and "re-solved at every step" in check.message, check.message


def test_holds_leaves_the_clips_out(rig):
    """Task 3 review m6: a clip carries no load between parts, and its mount is cut for it: holds' connection graph
    has the base, the plate and the upright, never the clips (nor the cable)."""
    from aicad.kernel.connections import Graph
    from aicad.kernel.units import view

    assert set(Graph(view(rig.built)).kids) == {"base", "plate", "upright"}


def _refused(build_body) -> str:
    """The build's one error: `bad-clip`, at the Clip(...) line (a build reports a refusal, never raises it)."""
    cls = type("R", (Assembly,), {"build": build_body})
    [error] = [d for d in build(cls()).diagnostics if d.level == "error"]
    assert error.code == ClipError.code and error.source and "test_clip.py" in error.source, error
    return error.message


def test_its_refusals_name_the_fix():
    def nested(self):
        self.inner = type("Inner", (Assembly,), {"build": lambda s: setattr(s, "base", Base())})()
        self.c = Clip("HT_MB4A", on=self.inner.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    message = _refused(nested)
    assert "a clip goes on a direct child of the assembly declaring it (its mount is a Cut): inner.base is inside " \
           "inner: declare the clip in Inner's build(), and export it" in message, message

    def out_of_plane(self):
        self.base = Base()
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="z")

    assert 'along=\'z\' is out of the +z face\'s plane: the cable runs along the face, "x" or "y"' in \
        _refused(out_of_plane)

    def wide_tie(self):
        self.base = Base()
        self.c = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", tie="HT_T50R")

    assert "HT_T50R (4.6mm) is wider than HT_MB3A's 4.1mm (HellermannTyton MB series catalogue page): HT_T18R or " \
           "HT_MB4A" in _refused(wide_tie)

    def no_hole(self):
        self.base = Base()
        self.c = Clip("HT_MB5A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")

    assert 'Clip HT_MB5A has no fixing hole for fix="screw": fix="adhesive", or a row with one (HT_MB3A, HT_MB4A)' \
        in _refused(no_hole)

    def off_the_face(self):
        self.base = Base()
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=300 * mm, y=0 * mm), along="x")

    assert "no planar face of" in _refused(off_the_face)

    def thin(self):
        self.plate = Plate(t=0.5 * mm)
        self.c = Clip("HT_157_04130", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    assert "the wall under HT_157_04130 is 0.5mm, under its 0.7mm panel minimum" in _refused(thin)

    def half_a_point(self):  # Task 3 review m3: a missing in-plane coordinate was taken as 0
        self.base = Base()
        self.c = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=100 * mm), along="x")

    assert "at=xyz(x=100mm) leaves out y, which lies in the +z face's plane: give it (at=xyz(x=100*mm, y=...); " \
           "only the coordinate along the face's normal may be left out)" in _refused(half_a_point)


@pytest.mark.parametrize("name, process, wall, words", [
    ("HT_151_00229", "fdm", 6.0, "a 6.6mm hole (6.4, its window's middle, + 0.2mm [fits] hole) and a 10.55mm pocket "
                                 "printed into the back face, 3mm deep, leaving a 3mm web (its panel's maximum)"),
    ("HT_157_04130", "cnc", 12.0, "a 6.5mm hole (6.5, its window's middle) and a 10.9mm pocket counterbored up from "
                                  "the back face, 8.5mm deep, leaving a 3.5mm web (its panel's maximum)"),
    ("HT_157_04130", "cnc", 2.0, "a 6.5mm hole (6.5, its window's middle) through the 2mm wall"),
])
def test_the_push_mounts_hole_and_web(name, process, wall, words):
    """W2 spec §13: the push button on a 6mm printed plate a 6.6mm hole, a 3.0mm web and a 3.0mm pocket; the fir tree
    on 12mm 6061 a 6.5mm hole and a 3.5mm web."""
    from aicad.kits.wiring import clip

    plan = clr.mount_plan(clip(name), None, None, process, wall, allowance=0.2)
    assert plan.words == words and plan.refused is None


def test_the_screw_mounts_by_process():
    """W2 spec §13: an M3 screw base on a 2mm wall (sheet) a clearance hole and a nut behind; on 4mm 6061 tapped, 4mm
    of thread (its short engagement is the mount rule's warning); on FDM an M3 heat-set insert."""
    from aicad.kits.wiring import clip

    mb4a = clip("HT_MB4A")
    sheet = clr.mount_plan(mb4a, "screw", None, "cnc", 2.0)
    assert sheet.words.startswith("a 3.4mm clearance hole for an M3, a nut behind") and ("M3 nut", 1) in sheet.buy
    tapped = clr.mount_plan(mb4a, "screw", None, "cnc", 4.0)
    assert tapped.words == "tapped M3 (a 2.5mm drill, d - P), 4mm of thread" and tapped.engagement == 4.0
    printed = clr.mount_plan(mb4a, "screw", None, "fdm", 10.0)
    assert printed.words.startswith("an M3 heat-set insert's 4.2mm hole") and ("M3_HEATSET", 1) in printed.buy
    assert clr.screw_for(mb4a) == "M3" and clr.screw_for(clip("HT_MB4")) == "M4"  # the maker's where given
    assert clr.screw_for(clip("RICHCO_N6")) == "M4"  # 4.37mm takes an M4's 4.3mm close clearance


def test_sheet_holds_too_few_turns_for_a_tap():
    """W2 spec §13: M3 in 1 to 3mm sheet gets 2 to 6 turns and only 3mm reaches 1·d; M4 1.4 to 4.3. So a CNC wall of
    3mm or under (sheet) takes a clearance hole and a nut behind, never a tap; past it the screw is tapped."""
    from aicad.catalog import data as cat
    from aicad.kits.wiring import clip

    assert [t / cat.M3.pitch.value for t in (1, 3)] == [2, 6] and [t >= cat.M3.d.value for t in (1, 2, 3)] == \
        [False, False, True]
    assert [round(t / cat.M4.pitch.value, 1) for t in (1, 3)] == [1.4, 4.3]
    assert clr.SHEET_MAX.value == 3.0
    for wall in (1.0, 2.0, 3.0):
        assert "a nut behind" in clr.mount_plan(clip("HT_MB4A"), "screw", None, "cnc", wall).words
    assert clr.mount_plan(clip("HT_MB4A"), "screw", None, "cnc", 3.5).words.startswith("tapped M3")


def test_the_tie_slot():
    """W2 spec §3, §13: slots 2.9 x 1.5 for a 2.5mm tie, 5.0 x 1.7 for the T50R; a leg needs 50mm² across layers and
    19.1mm² in plane at 4 x 225N."""
    assert clr.tie_slot(2.5, 1.0) == (2.9, 1.5) and clr.tie_slot(4.6, 1.2) == (5.0, 1.7)
    assert clr.leg_need(225, True) == pytest.approx(50.0) and clr.leg_need(225, False) == pytest.approx(19.15, abs=0.01)
    from aicad.kits.wiring import TIES, clip

    plan = clr.mount_plan(clip("TIE_SLOT"), None, TIES["HT_T50R"], "fdm", 10.0, across_layers=True, bundle=9.0)
    section, need = plan.leg
    assert section >= need - 1e-9 and plan.warn is None  # aicad sizes its bridge to pass
    assert clr.mount_plan(clip("TIE_SLOT"), None, TIES["HT_T50R"], "cnc", 10.0).refused.startswith("a TIE_SLOT is "
                                                                                                    "printed")


class TwoClips(Rig):
    """W2 Task 4: a second HT_MB4A on the base 80mm on along the run: the span between the two clips is still and
    between supports."""

    def build(self):
        self.base = Base()
        self.plate = Plate().at(0 * mm, 160 * mm, 0 * mm)
        self.upright = Upright()
        self.c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
        self.c4 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-80 * mm, y=0 * mm), along="x", fix="screw")
        self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.c1, self.c4])

    def checks(self):
        yield from cables_ok(self, by=[])


def test_a_still_span_between_two_clips_is_cut_taut():
    """W2 spec §6: the 52mm between the clips (their straights 28mm each) takes no slack; the terminal spans take the
    5%, the slack line says where it stows and that the span between the clips sags 0 of FAA's 12.7mm."""
    rules = {c.name: c for c in build(TwoClips()).checks}
    assert all(c.passed for c in rules.values()), {k: c.message for k, c in rules.items() if not c.passed}
    length = rules["cables_ok(cable): length"]
    got = {i.name: i.value for i in length.inputs}
    assert got["taut"].value == pytest.approx(52) and got["clips"].value == pytest.approx(56)
    free = got["free"].value
    assert got["cut"].value == 10 * math.ceil(((free - 52) * 1.05 + 52 + 56 + 10 + 11) / 10 - 1e-9)
    slack = rules["cables_ok(cable): slack"].message
    assert "slack 5% on its terminal and moving spans: " in slack and "at upright.j" in slack and "at base.t" in slack
    assert "1 still span between supports taut, its sag 0 of 12.7mm (FAA AC 43.13-1B)" in slack, slack
    assert "; 52mm taut between supports" in length.message, length.message


def _fix_rows(refused: str) -> list:
    """The catalogue rows a refusal offers (after its reason's last ": ")."""
    import re

    from aicad.kits.wiring import CLIPS

    return [n for n in CLIPS if re.search(rf"(?<![A-Z0-9_]){n}(?![A-Z0-9_])", refused.rpartition(": ")[2])]


def test_a_refusals_rows_pass_where_the_refused_one_does_not():
    """W2 fix (T3 I3, T3 m1): the rows a refusal names are chosen from the catalogue by the case itself (the slot, the
    wall, the process, the bundle): each passes it, the refused row is never one of them, and "a"/"an" read right."""
    from aicad.kits.wiring import CLIPS

    def passing(name, plan_args):
        return any(clr.passes(CLIPS[name], clr.ClipCase(**plan_args), fix=f) for f in (None, "adhesive", "screw"))

    # an M3 base on a slot-8 extrusion: no catalogue T-nut takes an M3 there; HT_MB2 (the maker's M4) has none either,
    # and the slot-6 HFCN5 does not fit: neither is offered
    slot8 = clr.mount_plan(CLIPS["HT_MB4A"], "screw", None, "cnc", 10.0, slot=8.0, bundle=9.0)
    assert slot8.refused.startswith("no catalogue T-nut takes an M3 in an 8mm slot"), slot8.refused
    rows = _fix_rows(slot8.refused)
    assert rows and "HT_MB2" not in rows and "MISUMI_HFCN5" not in rows and "HT_MB4A" not in rows, slot8.refused
    assert all(passing(n, {"process": "cnc", "wall": 10.0, "slot": 8.0, "bundle": 9.0}) for n in rows), rows
    assert "an 8mm slot" in slot8.refused
    # a fir tree on a 0.5mm wall is never offered itself; a push mount on a slot is offered the slot's own T-slot clip
    thin = clr.mount_plan(CLIPS["HT_157_04130"], None, None, "cnc", 0.5)
    assert "HT_157_04130" not in _fix_rows(thin.refused) and "a thicker boss there" in thin.refused, thin.refused
    for slot, right, wrong in ((6.0, "MISUMI_HFCN5", "MISUMI_HFCN6"), (8.0, "MISUMI_HFCN6", "MISUMI_HFCN5")):
        refused = clr.mount_plan(CLIPS["HT_157_04130"], None, None, "cnc", 10.0, slot=slot).refused
        assert wrong not in refused and "an MISUMI" not in refused and "HFCN6 (" not in refused, refused
        assert all(CLIPS[n].family != "t_slot" or CLIPS[n].slot.value == slot for n in _fix_rows(refused))
        edge = clr.mount_plan(CLIPS["HT_EC1640"], None, None, "cnc", 10.0, slot=slot).refused
        assert wrong not in edge and any(CLIPS[n].family == "t_slot" for n in _fix_rows(edge)), edge


def test_a_reads_right():
    assert [clr.article(w) for w in ("M3", "HT_MB4A", "adhesive base", "8mm", "11mm", "18mm", "3.4mm", "MISUMI_HFCN6",
                                     "T-slot clip", "TIE_SLOT", "edge", "180mm", "screw base")] == \
        ["an", "an", "an", "an", "an", "an", "a", "a", "a", "a", "an", "a", "a"]


def test_the_rows_a_case_takes():
    """The helper every refusal uses: a heavy load no adhesive base holds is none (never the failing row); the rows
    for a slot are its own; a bundle a row's window does not hold never passes."""
    heavy = clr.ClipCase(process="cnc", wall=10.0, load=300.0)
    assert clr.rows_for(heavy, families=("adhesive_base",), fix="adhesive", not_=("HT_MB5A",)) == []
    assert [c.name for c in clr.rows_for(clr.ClipCase(process="cnc", wall=10.0, load=100.0), families=("adhesive_base",),
                                         fix="adhesive", not_=("HT_MB3A",))][:1] == ["HT_MB4A"]
    assert {c.slot.value for c in clr.rows_for(clr.ClipCase(process="cnc", slot=8.0), families=("t_slot",))} == {8.0}
    assert "HT_RB5" not in [c.name for c in clr.rows_for(clr.ClipCase(process="cnc", bundle=9.0))]
    assert clr.offer(heavy, ("a larger base", {"families": ("adhesive_base",), "fix": "adhesive"})).startswith(
        "a ClipSpec of your own")


def test_a_clip_with_no_hole_names_rows_with_one():
    """A one-piece clip (no fixing hole in its family) given fix="screw": rows of any family with a hole, from the
    catalogue."""
    def rb5(self):
        self.base = Base()
        self.c = Clip("HT_RB5", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")

    assert 'Clip HT_RB5 has no fixing hole for fix="screw": fix="adhesive", or a row with one (HT_MB3A, HT_MB4A)' \
        in _refused(rb5)


def test_the_refusals_at_a_clip_line_choose_their_rows_by_the_helper(monkeypatch):
    """Fix A's re-review m2: the refusals raised at the Clip line (fix= a row can't take, a tie on a row with its own,
    a tie wider than its G) choose the rows they name by `clip_rules.rows_for`, with the case known there: the host's
    wall is not built yet, so the mount rule checks the row where it sits (Case.wall None)."""
    seen = []
    real = clr.rows_for

    def spy(case, **kw):
        seen.append(case)
        return real(case, **kw)

    monkeypatch.setattr(clr, "rows_for", spy)
    from aicad.kits.wiring import TieSpec

    wide = TieSpec("WIDE", 4.9 * mm, 1.2 * mm, source="my sheet")
    for row, kw, said in (("HT_MB5A", {"fix": "screw"}, "a row with one (HT_MB3A, HT_MB4A)"),
                          ("HT_157_04130", {"tie": wide}, "a mount that takes it (HT_151_00229)"),
                          ("HT_MB3A", {"tie": "HT_T50R"}, "HT_T18R or HT_MB4A")):
        def body(self, row=row, kw=kw):
            self.base = Base()
            self.c = Clip(row, on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", **kw)

        seen.clear()
        assert said in _refused(body)
        assert seen and all(c.wall is None for c in seen), seen


# --- W2 fix batch D: T7 m2, I3 (the kernel fixes Task 7 made, each with its own test) ------------------------------

def _overhangs(result, path: str) -> list:
    return [d for d in result.diagnostics if d.code == "potential-overhang" and d.path == path]


def test_a_mounts_short_roof_is_a_bridge_and_a_wide_one_is_reported():
    """T7 m2 (Decision 12): the lint leaves out a clip mount's roof only up to a short bridge's 10mm (the fdm guide's
    "about 10mm", `kernel.holes.CLIP_BRIDGE_MAX`): a printed tie slot's channel (2.9mm across) prints; a fir tree's
    back pocket in a 12mm printed plate roofs 10.9mm, which is reported, naming the mount."""
    class Slotted(Assembly):
        def build(self):
            self.plate = Plate(t=12 * mm)
            self.c = Clip("TIE_SLOT", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    result = build(Slotted())
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    assert _overhangs(result, "slotted.plate") == [], _overhangs(result, "slotted.plate")
    result = build(type("P", (OnAPlate,), {"row": "HT_157_04130", "t": 12.0})())
    [found] = _overhangs(result, "p.plate")
    assert "c_mount" in found.message, found.message
    # fix batch F (fix D re-review m7): it names the clip, the roof's span, the fixes and the one allow that works
    assert "c's mount's roof, 10.9mm across the print, more than the 10mm a printed bridge spans" in found.message
    # fix batch F2 (F re-review I1): the fir tree takes a blind hole only in a wall over its panel's maximum plus the 15mm
    # behind it, so the message says that wall (from the code), not just "a fir tree"
    assert (f"a fir tree in a wall over {clr.blind_walls()['HT_157_04130']:g}mm (HT_157_04130: its panel's maximum plus "
            "the 15mm behind it; it takes a blind hole, no pocket), a TIE_SLOT") in found.message, found.message
    assert 'allow(\'potential-overhang\', on=self.c_mount, reason="10.9mm bridge")' in found.message
    assert "(on=self.c does not cover it" in found.message, found.message


def test_the_allow_that_silences_a_wide_mount_roof_is_on_its_mount_not_its_clip():
    """Fix D re-review m7: `allow(on=self.c_mount)` covers the pocket's roof; `on=self.c` (the clip) covers nothing, so
    the pocket still warns and the allow is unused."""
    class Allowed(OnAPlate):
        row, t = "HT_157_04130", 12.0

        def build(self):
            super().build()
            self.allow("potential-overhang", on=self.c_mount, reason="10.9mm bridge, printed with the pocket up")

    class OnTheClip(OnAPlate):
        row, t = "HT_157_04130", 12.0

        def build(self):
            super().build()
            self.allow("potential-overhang", on=self.c, reason="10.9mm bridge")

    quiet = build(Allowed())
    assert [d for d in quiet.diagnostics if d.code == "potential-overhang" and not d.suppressed_reason] == []
    assert not [d for d in quiet.diagnostics if d.code == "unused-allow"], [d.message for d in quiet.diagnostics]
    loud = build(OnTheClip())
    assert [d for d in loud.diagnostics if d.code == "potential-overhang" and not d.suppressed_reason]
    assert [d for d in loud.diagnostics if d.code == "unused-allow"]


def test_shared_bundle_is_the_cables_through_both_clips():
    """T7 I3, Decision 18: a span between two catalogue clips is shared by the cables through both (sp and z, 16mm,
    when y joins at b only); one cable through both shares nothing; a span to a bare stop is no bundle's."""
    from aicad.kits.wiring.cables import shared_bundle

    from tests.mech.test_bundle import Joining

    rig = Joining()
    rig.record()

    def held(c):
        return ("held", None, None, c.width, c)

    D, both = shared_bundle(held(rig.a), held(rig.b))
    assert {c.name for c in both} == {"sp", "z"} and D == pytest.approx(16.0)
    assert shared_bundle(held(rig.a), ("port", None)) is None

    class One(Assembly):
        def build(self):
            self.base, self.upright = Base(), Upright()
            self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=60 * mm, y=0 * mm), along="x", fix="screw")
            self.b = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-60 * mm, y=0 * mm), along="x", fix="screw")
            self.cable = Cable("CF9_4X05", ends=(self.upright.j, self.base.t), via=[self.a, self.b])

    one = One()
    one.record()
    assert shared_bundle(held(one.a), held(one.b)) is None


def test_a_sweep_leaves_out_a_tie_slot_and_keeps_a_drawn_clip():
    """T7 I3: `sweep_units` and `leaf_parts` (a sweep's units) drop a printed tie slot (no body: its slots are its host's) and
    keep a clip with one (HT_MB4A); `sits_on` counts a clip's host among the parts its cable stop sits on."""
    from aicad.mechanism.moving import leaf_parts, sweep_units
    from aicad.kits.wiring.cable_checks import sits_on

    class Both(Assembly):
        def build(self):
            self.base = Base()
            self.plate = Plate().at(0 * mm, 160 * mm, 0 * mm)
            self.mb = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")
            self.slot = Clip("TIE_SLOT", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")

    rig = Both()
    rig.record()
    assert {p.name for p in sweep_units(rig)} == {"base", "plate", "mb"}
    assert [p.name for p in leaf_parts((rig.slot, rig.mb))] == ["mb"]
    assert {p.name for p in sits_on(rig.mb.ports["cable"], rig)} >= {"mb", "base"}
