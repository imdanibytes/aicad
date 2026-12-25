"""A half-lap seam and contact patches in holds_ok() (E1 Fix B, the Task 7 review's I1-I4): a patch bears at its corners;
the seam's moment is the one its members carry, its couple that moment over its plies' mid-planes, shared by its
screws; the rigid bound's plies act as one section; a lap's moment pries its screws where the tie carries it."""
import pytest

from aicad import M3, M3_FLAT, M3_HEATSET, Assembly, Box, Datum, Holes, N, Part, build, hole, mm, xyz
from aicad.kernel.connections import Graph, corners
from aicad.profile import Profile
from aicad.kits.structure import Load, Support, holds_ok

SOLID = Profile(process="fdm", material="petg", sections={"fdm": {"infill": 1.0}})
SCREWS = (-13.0, 0.0, 13.0)  # the seam's three screws across it, at x -12
F = 10.0  # N, down at the right plate's tip, 88mm from the seam's screws


class Plate(Part):
    """A 58mm-wide, 10mm PETG plate along x with a 5mm tongue over x -24..0: the left's below (nut traps from under),
    the right's above (countersunk clearance holes from the top); printed flat."""

    process = "fdm"
    material = "petg"
    upper = False

    def build(self):
        x0, x1 = (0, 76) if self.upper else (-100, -24)
        self.main = Box((x1 - x0) * mm, 58 * mm, 10 * mm).at((x0 + x1) / 2 * mm, 0 * mm, -10 * mm)
        self.tongue = Box(24 * mm, 58 * mm, 5 * mm).at(-12 * mm, 0 * mm, (-5 if self.upper else -10) * mm)
        at = [xyz(x=-12 * mm, y=y * mm) for y in SCREWS]
        if self.upper:
            self.seam = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=at).through(self.main.top)
        else:
            self.trap = Holes(hole.nut_trap(M3), at=at).through(self.main.bottom)
        end = x1 if self.upper else x0
        self.end_frame = Datum.frame(at=(end * mm, 0 * mm, -5 * mm), normal="+x" if self.upper else "-x")
        self.port("end", self.end_frame)
        self.middle_frame = Datum.frame(at=((x0 + x1) / 2 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("middle", self.middle_frame)


class Seam(Assembly):
    """The left plate held at its far end, the right one pushed down at its tip: the seam carries F x 88mm."""

    def build(self):
        self.left = Plate()
        self.right = type("Upper", (Plate,), {"upper": True})()

    def checks(self):
        yield holds_ok(self.left, self.right, loads=Load(self.right.end, (0 * N, 0 * N, -F * N), kind="short"),
                    supports=Support(self.left.end, "fixed"))


@pytest.fixture(scope="module")
def seam():
    import aicad.kits.structure.kernel.structure_measured as ks

    readings = []
    real = ks.verdict

    def kept(node, decl, model, path, rs, profile):
        readings.extend(rs)
        return real(node, decl, model, path, rs, profile)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(ks, "verdict", kept)
        result = build(Seam(), SOLID)
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return result, c, {r.bound: r for r in readings}


def _inputs(c, what):
    return {i.name.rsplit("(", 1)[1].rstrip(")").split(", ")[1]: i.value.value for i in c.inputs if what in i.name}


def test_a_patch_bears_at_its_corners(seam):
    result, _, _ = seam
    g = Graph(result.built)
    [lap] = [c for c in g.link("left", "right").contacts if abs(c.normal[2]) > 0.9]
    got = sorted((round(x), round(y)) for x, y, _ in corners(lap))
    assert got == [(-24, -29), (-24, 29), (0, -29), (0, 29)]  # the 24 x 58 lap face's corners, and no more


def test_the_seam_carries_the_moment_its_members_do(seam):
    _, c, _ = seam
    moment = _inputs(c, "seam moment")
    expected = F * 88 / 1000  # N·m at the screws' line
    assert moment["pinned"] == pytest.approx(expected, rel=0.02) and moment["rigid"] == pytest.approx(expected, rel=0.02)


def test_its_couple_is_that_moment_over_its_plies_mid_planes_shared_by_its_screws(seam):
    _, c, _ = seam
    couple, per = _inputs(c, "seam couple"), _inputs(c, "seam screw")
    hand = F * 88 / 5  # the research's reading: the moment over the plies' mid-planes, 5mm apart
    assert couple["pinned"] == pytest.approx(hand, rel=0.2)
    assert per["pinned"] == pytest.approx(couple["pinned"] / 3)


class Idle(Seam):
    """The left plate held at its far end and pushed down at its middle, a hanging plate past the seam: nothing
    crosses the seam."""

    def checks(self):
        yield holds_ok(self.left, self.right, loads=Load(self.left.middle, (0 * N, 0 * N, -F * N), kind="short"),
                       supports=Support(self.left.end, "fixed"))


def test_a_seam_that_carries_nothing_reads_no_couple():
    # what the solve leaves of the ties' forces that cancel there is rounding, which differs between machines
    [c] = [c for c in build(Idle(), SOLID).checks if c.name.startswith("holds")]
    assert set(_inputs(c, "seam couple").values()) == {0.0} == set(_inputs(c, "seam screw").values())


def test_the_rigid_bounds_plies_act_as_one_section(seam):
    # a plate 176mm long, 58 x 10: its tip under F within 25% of the solid plate's in the rigid bound, its plies no
    # longer two separate 5mm beams (which alone would give about 3x); pinned, the seam hinges and it gives more
    _, c, _ = seam
    E, I = 1500.0, 58 * 10 ** 3 / 12
    solid = F * 176 ** 3 / (3 * E * I)
    assert c.measured.value == pytest.approx(solid, rel=0.25)
    assert "the path's own give" in c.message


def test_a_rigid_laps_moment_pries_its_screws(seam):
    # where the tie carries the lap's moment about its row (the rigid bound) its screws are pulled; where the frame
    # frees it (pinned, a row of screws) it is all the couple across the plies
    _, _, readings = seam
    [rigid], [pinned] = readings["rigid"].joints, readings["pinned"].joints
    assert abs(rigid.moment[1]) > 100 and any(line.startswith("pull-out") for line in rigid.rating.lines)
    assert abs(pinned.moment[1]) < 1e-6


# --- a bolt's clamp (E1 Fix A's handoff): every ply it passes is held by its shank, not only its two ends


def _ply(name, z, spec, thick=5.0):
    class P(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.p = Box(40 * mm, 40 * mm, thick * mm).at(0 * mm, 0 * mm, z * mm)
            self.h = Holes(spec, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.p.top)
            self.side_frame = Datum.frame(at=(20 * mm, 0 * mm, (z + thick / 2) * mm), normal="+x")
            self.port("side", self.side_frame)

    P.__name__ = name
    return P


class Stack(Assembly):
    """An M3 through two clearance plates into an insert in a third; the middle plate pushed sideways."""

    def build(self):
        self.top = _ply("TopC", 5, hole.clearance(M3))()
        self.mid = _ply("MidC", 0, hole.clearance(M3))()
        self.bot = _ply("BotI", -10, hole.insert(M3_HEATSET), thick=10.0)()

    def checks(self):
        yield holds_ok(self.top, self.mid, self.bot, loads=Load(self.mid.side, (-5 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.bot.side, "fixed"))


def test_a_ply_a_screw_clamps_is_held_by_its_shank():
    result = build(Stack(), SOLID)
    [s] = Graph(result.built).link("top", "bot").screws
    assert [name for name, _ in s.clamped] == ["mid"] and s.clamped[0][1] == pytest.approx((0, 0, 2.5))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert c.passed, c.message  # not "mid is free to move along x": the bolt's shank holds it


class U(Part):
    """A U: two 5mm arms 10mm apart, a clearance hole through the upper and, in the lower, a clearance hole (a nut
    beyond) or an insert (`far`)."""

    process = "fdm"
    material = "petg"
    far = "clearance"

    def build(self):
        self.upper = Box(40 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, 5 * mm)
        self.back = Box(5 * mm, 40 * mm, 20 * mm).at(-22.5 * mm, 0 * mm, -10 * mm)
        self.lower = Box(40 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.h = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.upper.top)
        spec = hole.clearance(M3) if self.far == "clearance" else hole.insert(M3_HEATSET)
        self.h2 = Holes(spec, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.lower.top)


class Clamped(Assembly):
    far = "clearance"

    def build(self):
        self.u = type("U2", (U,), {"far": self.far})()
        self.part = _ply("Middle", -5, hole.clearance(M3), thick=10.0)()


@pytest.mark.parametrize("far", ["clearance", "insert"])
def test_a_u_bolted_round_a_part_joins_the_part(far):
    # both arms drilled: a bolt through the U and the part with a nut beyond, or into an insert in the U's far arm
    # (E1 Fix C1: the lower arm was left solid, so neither U branch was reached)
    g = Graph(build(type("C", (Clamped,), {"far": far})()).built)
    [s] = g.link("u", "part").screws
    assert s.kind == "clearance" and (s.a, s.b) == ("u", "part")


def test_contacts_that_did_not_settle_are_said(monkeypatch):
    # out of passes, the frame solver reports the state reached (Solution.converged False): holds says so
    from aicad.kits.structure.kernel import structure_readings as ks  # where the frame is solved

    real = ks.solve
    monkeypatch.setattr(ks, "solve", lambda frame, fixed, loads, **kw: real(frame, fixed, loads, passes=0))
    # not the fixture's: measured afresh
    result = build(Seam(), Profile(process="fdm", material="petg", sections={"fdm": {"infill": 0.99}}))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    assert "its contacts did not settle under the short loads (rigid joints)" in c.message
