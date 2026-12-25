"""R2 Task 4 (spec §2, §11.1 "Joints", "Brackets"): joints that bend. A face-to-face joint is rigid below its
decompression moment (four M5 at 5kN across 60mm: about 200N·m), above it Σk·z² about its compression edge (not its
centroid), with a closure break-even when no torque is stated and a slip capacity μ·n·F_p when one is; the T-slot
rows (a 2020 bracket under 12.5N·m turns about 18mrad, 4.5mm at 250mm; two 2x; a single one in its member's torsion
pinned at its soft end; a joining plate, a brace); an unclassified joint bounded rigid to EC3's nominally pinned
limit (0.5·E·I/L of the member it joins), pinned only in the outer bound; `screw_fits(torque=)`
and its preload in the record; holds says a spread pattern's stiffness is tip_ok's, and "the path's own give"."""
import math

import pytest

from aicad import M5, Assembly, Box, Datum, Holes, N, Part, build, hole, m, mm, screw_fits, xyz
from aicad.kits.structure import Load, Support, holds_ok
from aicad.kits.structure import joint_springs as js


def test_four_m5_at_5kn_across_60mm_decompress_at_about_200nm():
    """The research's example: F_p 5kN each (7.5N·m at K 0.3 on an M5), n·F_p·b/6 = 200N·m about each row."""
    joint = js.face_to_face([(-20.0, -20.0), (20.0, -20.0), (20.0, 20.0), (-20.0, 20.0)], (-30.0, 30.0, -30.0, 30.0),
                            5.0, torque_nm=7.5)
    assert joint.preload == pytest.approx(5000.0)
    assert joint.m_dec[0] / 1000 == pytest.approx(200.0) and joint.m_dec[1] / 1000 == pytest.approx(200.0)
    assert joint.slip == pytest.approx(0.2 * 4 * 5000.0)  # μ·n·F_p, μ a placeholder
    assert all(k == math.inf for k in joint.band.stiff) and all(k == math.inf for k in joint.band.soft)
    assert "rigid below decompression" in joint.model


def test_with_no_torque_the_band_runs_from_closed_to_zero_preload_about_the_compression_edge():
    """Two M5 20mm either side of the centroid in a 60mm contact: about its edge Σz² is 10² + 50² (2600mm²) a
    screw-squared; about its centroid 2 x 20² (800): the edge reading is 3.25x stiffer (the study: X's joints 6.85µm
    about the edge, 29.7 about the centroid)."""
    joint = js.face_to_face([(-20.0, 0.0), (20.0, 0.0)], (-30.0, 30.0, -10.0, 10.0), 5.0)
    assert joint.band.stiff[5] == math.inf  # closed: rigid
    assert joint.band.soft[5] == pytest.approx(10e3 * 2600)  # about v (levering along u), k at 10kN/mm
    assert joint.band.soft[5] / (10e3 * 800) == pytest.approx(3.25)
    assert joint.band.centre[5] == pytest.approx(2 * joint.band.soft[5])  # the middle of its compliance
    assert joint.band.soft[0] == joint.band.soft[1] == joint.band.soft[3] == math.inf  # along and about its screws
    assert joint.m_dec is None and joint.slip is None and joint.band.kind == "unverified"
    # the preload a screw needs to stay closed under 12.5N·m levering along u: 6M/(n·b)
    assert joint.closure(0.0, 12.5e3) == pytest.approx(6 * 12.5e3 / (2 * 60))


def test_a_2020_bracket_under_12_5nm_turns_18mrad_and_moves_4_5mm_at_250mm():
    band = js.bracket(20.0)
    turn = 12.5e3 / band.centre[4]
    assert turn * 1000 == pytest.approx(17.86, abs=0.01) and turn * 250 == pytest.approx(4.46, abs=0.01)
    assert (band.soft[4], band.stiff[4]) == pytest.approx((0.4e6, 1.8e6))
    assert band.centre[5] == pytest.approx(0.25 * 0.7e6) and band.soft[5] == 0.0  # out of plane: placeholder
    assert band.kind == "placeholder"


def test_two_brackets_and_the_45_series_and_a_single_bracket_in_torsion():
    two = js.bracket(20.0, 2)
    assert (two.soft[4], two.centre[4], two.stiff[4]) == pytest.approx((0.6e6, 1.4e6, 4.5e6))
    assert js.bracket(45.0).centre[4] == pytest.approx(8e6)
    assert js.series_of(40.0) == 40 and js.series_of(30.0) == 30
    pivot = js.bracket(40.0, in_torsion=True)
    assert pivot.soft[3] == 0.0 and "friction pivot" in pivot.model


def test_a_bracket_in_its_members_torsion_takes_the_out_of_plane_placeholder():
    """T4 I1 (spec §2's row "out of plane, or in the member's torsion: 0.25 x in-plane, pinned to 1 x"; the research:
    "use the out-of-plane value as a placeholder"): flagging the friction pivot never stiffens the joint, and a
    second bracket never halves its twist (it read 0.7e6 for one, 0.35e6 for two)."""
    one, plain, two = js.bracket(20.0, in_torsion=True), js.bracket(20.0), js.bracket(20.0, 2, in_torsion=True)
    assert (one.stiff[3], one.centre[3], one.soft[3]) == pytest.approx((1.8e6, 0.25 * 0.7e6, 0.0))
    assert (one.stiff[3], one.centre[3], one.soft[3]) == (plain.stiff[3], plain.centre[3], plain.soft[3])
    assert (two.stiff[3], two.centre[3], two.soft[3]) == pytest.approx((4.5e6, 0.25 * 1.4e6, 0.0))
    assert two.centre[3] >= one.centre[3]


def test_closure_sums_the_two_rows_at_the_corner_and_opening_is_their_interaction():
    """T4 I2 (Navier: a b_u x b_v contact opens first at a corner, n·F_p = 6|M_u|/b_v + 6|M_v|/b_u): the preload to
    stay closed under two equal moments is the sum of the uniaxial ones, never their max; `opening` is a torqued
    joint's M_u/M_dec,u + M_v/M_dec,v (over 1: it decompresses), what `decompresses` reads."""
    loose = js.face_to_face([(-20.0, -10.0), (20.0, -10.0), (20.0, 10.0), (-20.0, 10.0)], (-30.0, 30.0, -15.0, 15.0),
                            5.0)
    m = 12.5e3
    assert loose.closure(m, m) == pytest.approx(6 * m / (4 * 30.0) + 6 * m / (4 * 60.0))
    assert loose.closure(m, m) == pytest.approx(loose.closure(m, 0.0) + loose.closure(0.0, m))
    assert loose.opening(m, m) is None  # no preload: its closure break-even says what it needs
    tight = js.face_to_face([(-20.0, -10.0), (20.0, -10.0), (20.0, 10.0), (-20.0, 10.0)], (-30.0, 30.0, -15.0, 15.0),
                            5.0, torque_nm=1.0)
    mu, mv = 0.6 * tight.m_dec[0], 0.6 * tight.m_dec[1]  # each row 60% of its own M_dec: together 1.2, open
    assert tight.opening(mu, mv) == pytest.approx(1.2)
    assert tight.opening(mu, 0.0) == pytest.approx(0.6) and tight.opening(-mu, -mv) == pytest.approx(1.2)
    assert tight.closure(mu, mv) == pytest.approx(1.2 * tight.preload)  # the preload that just closes it


def test_a_joining_plate_and_a_brace():
    """The research's brace: two T-nut connections at 30kN/mm each in series (k_b 15kN/mm) at a 100mm: 75 kN·m/rad,
    about 10x a 45-series bracket."""
    assert js.brace(15e3, 100.0) / 1e6 == pytest.approx(75.0)
    assert js.brace(15e3, 100.0) / js.bracket(45.0).centre[4] == pytest.approx(9.375)
    assert js.joining_plate([15.0, 15.0]) == pytest.approx(20e3 * 450)


def test_an_unclassified_joint_is_bounded_rigid_to_ec3s_nominally_pinned_limit():
    """R2 fix C, T4 I3 (the controller's decision): a bounded joint's soft end is finite, EN 1993-1-8's nominally
    pinned limit S·L/(E·I) = 0.5 over the member it joins, labelled typical; rigid at its stiff end; pinned only in
    the outer bound (E1's: a row free about its line), where it may be a mechanism. The dofs E1 holds even pinned
    stay rigid, so the band stays inside its outer bounds. (It read rigid at every end, so a pass "even at the soft
    end" could rest on a joint only pinning would fail.)"""
    turn = (3e6, 9.07e6, 5e6)  # the member's own rotational stiffness about the joint's rows (N·mm/rad)
    band = js.bounded("left.feet: 2 M5 a leg", (0, 1, 2, 3, 5), turn, "base")  # a row: free about its line (dof 4)
    assert band.kind == "bounded"
    assert all(k == math.inf for k in band.stiff)
    assert band.soft[4] == pytest.approx(0.5 * 9.07e6) and band.centre[4] == pytest.approx(2 * 0.5 * 9.07e6)
    assert all(band.soft[d] == band.centre[d] == math.inf for d in (0, 1, 2, 3, 5))  # held even when pinned
    assert "S·L/(E·I) = 0.5" in band.model and "over base" in band.model and "typical" in band.model
    assert "pinned only in the outer bound" in band.model
    assert any(src.kind == "typical" and "1993-1-8" in src.title for src in band.sources)
    one = js.bounded("cap: 1 M5", (0, 1, 2), turn, "cap")  # one screw: free every way when pinned
    assert one.soft[3:] == pytest.approx(tuple(0.5 * k for k in turn)) and all(k > 0 for k in one.soft)
    spread = js.bounded("a spread", (0, 1, 2, 3, 4, 5), turn, "base")
    assert all(k == math.inf for k in spread.soft)


def test_a_bounded_joint_no_member_can_scale_is_pinned_at_its_soft_end_and_says_why():
    """R2 fix C2 (fix-C-rereview minor 1): with no member on the loop (a turn of 0) the soft end read pinned, under
    words naming the member as if it had one; with a member of no beams (`member_turn`'s inf) it read rigid at its
    soft end. Both are explicit now: pinned at the soft end (E1's pinned bound, the soft side), each saying why."""
    none = js.bounded("2 M5 in a row", (0, 1, 2, 3, 5), (0.0, 0.0, 0.0), "no member")
    assert none.soft[4] == 0.0 and none.centre[4] == 0.0 and all(k == math.inf for k in none.stiff)
    assert "no member on the loop to take EN 1993-1-8's limit over" in none.model
    assert "pinned at its soft end" in none.model
    empty = js.bounded("2 M5 in a row", (0, 1, 2, 3, 5), (math.inf,) * 3, "x.bed")
    assert empty.soft[4] == 0.0 and all(k == math.inf for k in empty.stiff)
    assert "x.bed has no beams to take EN 1993-1-8's limit over" in empty.model
    assert "pinned at its soft end" in empty.model
    assert all(empty.soft[d] == math.inf for d in (0, 1, 2, 3, 5))  # held even when pinned


def test_ec3s_limit_about_a_members_own_axis_is_labelled_aicads_reading():
    """R2 fix C2 (fix-C-rereview minor 3): EN 1993-1-8 classifies a joint in bending only. One screw frees every way,
    so one row is the member's torsion, G·J/L about its own axis: that row's limit is aicad's extension, and says so;
    a row of screws free about its line stays EC3's bending reading."""
    turn = (3e6, 9.07e6, 5e6)
    one = js.bounded("cap: 1 M5", (0, 1, 2), turn, "cap")
    assert "EN 1993-1-8 classifies bending only" in one.model and "aicad's extension" in one.model
    row = js.bounded("left.feet: 2 M5 a leg", (0, 1, 2, 3, 5), turn, "base")
    assert "classifies bending only" not in row.model


def test_a_members_turn_about_a_joints_rows_is_its_beams_in_series():
    """E·I/L about a row square to the member, G·J/L about its own axis, and a row between them by its direction
    cosines' compliance: what EC3's S·L/(E·I) is taken over."""
    from aicad.strength.frame import Beam

    nodes = [(0.0, 0.0, 0.0), (200.0, 0.0, 0.0), (500.0, 0.0, 0.0)]
    e, g, iy, iz, j = 69000.0, 26000.0, 7e4, 3e4, 2e4
    beams = [Beam(0, 1, e, g, 100.0, iy, iz, j, 0.0, 0.0, (0.0, 1.0, 0.0)),
             Beam(1, 2, e, g, 100.0, iy, iz, j, 0.0, 0.0, (0.0, 1.0, 0.0))]
    rows = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    about_x, about_y, about_z = js.member_turn(beams, nodes, rows)
    assert about_x == pytest.approx(g * j / 500) and about_y == pytest.approx(e * iy / 500)
    assert about_z == pytest.approx(e * iz / 500)
    c = math.sqrt(0.5)
    [diag] = js.member_turn(beams, nodes, ((c, c, 0.0),))
    assert 1 / diag == pytest.approx(0.5 * 500 / (g * j) + 0.5 * 500 / (e * iy))
    assert js.member_turn([], nodes, rows) == (math.inf,) * 3


class Plate(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.slab = Box(80 * mm, 60 * mm, 6 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=x, y=y) for x in (-20 * mm, 20 * mm)
                                                   for y in (-20 * mm, 20 * mm)]).through(self.slab.top)
        self.tip_frame = Datum.frame(at=(40 * mm, 0 * mm, 3 * mm), normal="+x")
        self.port("tip", self.tip_frame)


class Block(Part):
    material = "aluminium_6061"
    process = "cnc"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=x, y=y) for x in (-20 * mm, 20 * mm)
                                                        for y in (-20 * mm, 20 * mm)]).through(self.body.top)
        self.end_frame = Datum.frame(at=(-40 * mm, 0 * mm, -10 * mm), normal="-x")
        self.port("end", self.end_frame)


class Pair(Assembly):
    def build(self):
        self.block = Block()
        self.plate = Plate()

    def checks(self):
        yield screw_fits(M5, 16 * mm, through=self.plate.holes, into=self.block.taps, torque=7.5 * N * m)
        yield holds_ok(self.plate, self.block, supports=Support(self.block.end, "fixed"),
                    loads=Load(self.plate.tip, (0 * N, 0 * N, 30 * N), kind="short"))


@pytest.fixture(scope="module")
def pair():
    return build(Pair())


def test_screw_fits_takes_a_torque_and_records_its_preload(pair):
    [fit] = [c for c in pair.checks if c.name.startswith("screw_fits")]
    assert fit.passed, fit.message
    [pre] = [i for i in fit.inputs if i.name == "preload"]
    assert pre.value.startswith("5000N to 7500N a screw at 7.5N·m: T/(K·d), K 0.3 to 0.2"), pre.value


def test_screw_fits_refuses_a_torque_that_is_not_one():
    with pytest.raises(Exception, match="expected a torque"):
        screw_fits(M5, 16 * mm, through=Plate().holes, into=Block().taps, torque=7.5 * mm)


def test_holds_says_a_spread_patterns_stiffness_is_tip_oks_and_names_the_paths_own_give(pair):
    [c] = [c for c in pair.checks if c.name.startswith("holds")]
    assert c.passed, c.message
    assert "1 spread screw pattern rigid in both bounds for strength (their stiffness is in tip_ok)" in c.message
    assert "the short loads: the path's own give " in c.message, c.message


def test_a_bounded_joint_its_member_cannot_scale_takes_the_loops_softest_member():
    """R2 fix C3 (fix-C2-rereview Minor 5): a joined member with no beams (`member_turn`'s inf) or none joined (a turn
    of 0) was pinned at the soft end, inside the band, against the T4 I3 decision ("never pinned inside the band");
    given the loop's members (`loop`, each its `member_turn`), its soft end is EC3's limit over the softest of them
    that can scale each freed row, as R2 fix C's two blocks took (never pinned, said so); a loop none of whose members
    can still reads E1's pinned bound, and says why."""
    loop = {"x.bed": (3e6, 9.07e6, 5e6), "y.rail": (2e6, 4e6, math.inf), "z.plate": (math.inf,) * 3}
    band = js.bounded("2 M5 in a row", (0, 1, 2, 3, 5), (math.inf,) * 3, "x.bed2", loop=loop)
    assert band.soft[4] == pytest.approx(0.5 * 4e6) and 0 < band.soft[4] < math.inf
    assert all(band.soft[d] == math.inf for d in (0, 1, 2, 3, 5))
    assert "over y.rail, the loop's softest member (x.bed2 has no beams)" in band.model and "typical" in band.model
    one = js.bounded("cap: 1 M5", (0, 1, 2), (0.0, 0.0, 0.0), "no member", loop=loop)
    assert one.soft[3:] == pytest.approx((0.5 * 2e6, 0.5 * 4e6, 0.5 * 5e6))
    assert "over x.bed, y.rail, the loop's softest members (no member joined)" in one.model  # each row its own
    none = js.bounded("2 M5 in a row", (0, 1, 2, 3, 5), (math.inf,) * 3, "x.bed2", loop={"z.plate": (math.inf,) * 3})
    assert none.soft[4] == 0.0 and "pinned at its soft end" in none.model
