"""R3 Task 8 (spec §5): `tip_ok(..., measured=)`. A dial test of the built machine fits the joint terms' stiffness by
one factor s (`kits.cnc.kernel.tip_calibrate`), less what is given, every other term at its centre, and the check then reads
the rows the dial loads on s's interval (from the dial's resolution), the rest on their bands.

- A small loop (a two-2040 corner on one bracket, its legs in T-nuts) whose joints are scaled by a known s, its dial
  read off the kernel's own solve of that loop, recovers s, within the resolution's interval, and the interval's
  ends read the dial's reading less and more one division; a reading that sits within a division of the bracket's
  edge reads s there; one that leaves the rest of the loop alone stiffer than the dial reads its stiff end unbounded.
- Built with the dial: the direction's accuracy line becomes the calibration's ("calibrated: joints ×s (s₀ to s₁)
  ..."), naming the joints it read; the joint term reads its centre at s, its exercised rows on the interval and its
  placeholder rows (out of plane, torsion) on their own ends, so it keeps its kind (placeholder) and says so; the
  other directions keep the accuracy line. Under a `Cut` the centre is the dial's compliance times the cut's force.
- A mixed corner (one bracket given, `Bracket(stiffness=)`) keeps the given share and scales the rest; a rigid joint
  is no key; an all-given corner is calibrated on its placeholder rows, its words saying only they carry the dial.
- 0.25x and 4x are refused `calibration-out-of-range`, "the model misses a term", naming the factor, the omitted
  terms and what a dial reads that the model doesn't (play, the bench).
- `bad-check-args`: a resolution over half the reading, a direction the check doesn't load, two dials along one, a
  pose that is none of the check's (a label or a slide's `to()` tuple), a loop with no joint term to scale (a
  stage's), a dial that can't see the joints (their whole swing across 0.3 to 3x under two of its divisions, or no
  share of the tip's motion). R3's after-probe: that refusal still sets the reading against the model's band, past
  its soft end naming the gap and what the model omits (as `calibration-out-of-range`), inside it agreeing.
- A tip at the spindle's nut (a dial at the collet) still reads the nose: omitted with its break-even, or a term.
- The check cache keys the dial by value: a changed reading re-measures, the same replays."""
import math

import pytest

from aicad import M5, Assembly, N, build, deg, joint, mm, screw_fits
from aicad.core.graph import ModelError
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.cnc.kernel import tip_calibrate as tc
from aicad.kits import cnc
from aicad.kits.cnc import Bracket, Extrusion, TNut
from aicad.kits.cnc import frame_data as fd
from aicad.strength import springs
from tests.mech.test_tnut_corner import _Beam

FORCE = 10.0  # N: the check's load and the dial's push


class Corner(Assembly):
    """A two-2040 corner on `len(stiffness)` BRACKET_2028s, each leg in a T-nut, each bracket's `Bracket(stiffness=)`
    (N·m/rad, None the table's row); its tip_ok along x, y and z at 10N, `measured=` as given (`corner`). At module
    level, so the check cache keys it (a class defined in a function is never cached)."""

    measured = None
    stiffness = (None,)
    tall = 200.0
    load = None  # the check's load: None 10N along x, y and z; a `Cut`

    def build(self):
        tall = self.tall
        self.post = Extrusion("HFS5-2040", length=tall * mm)
        self.beam = _Beam("HFS5-2040", length=300 * mm).at(10 * mm, 0 * mm, (tall - 10) * mm, axis="+x",
                                                            turn=90 * deg)
        self.legs = []
        for k, (slot, post_slot) in enumerate([("slot_nx0", "slot_x1"), ("slot_nx1", "slot_x0")][:len(self.stiffness)]):
            given = self.stiffness[k]
            br = Bracket(spec=fd.BRACKET_2028, stiffness=None if given is None else given * N * mm * 1000)
            setattr(self, f"bra{k}", br)
            joint(getattr(self.beam, slot), br.face_a, offset=(0 * mm, -140 * mm, 0 * mm), turn=90 * deg)
            na = TNut("HNTT5-5").on(getattr(self.beam, slot), offset=(0 * mm, -140 * mm))
            nb = TNut("HNTT5-5").on(getattr(self.post, post_slot), offset=(0 * mm, (tall / 2 - 30) * mm))
            setattr(self, f"na{k}", na)
            setattr(self, f"nb{k}", nb)
            self.legs.append((br, na, nb))

    def checks(self):
        for br, na, nb in self.legs:
            yield screw_fits(M5, 10 * mm, through=br.holes_a, into=na.thread)
            yield screw_fits(M5, 10 * mm, through=br.holes_b, into=nb.thread)
        yield cnc.tip_ok(self.beam.end, self.post, load=FORCE * N if self.load is None else self.load, within=1 * mm,
                          measured=self.measured)


def corner(measured=None, stiffness=(None,), tall=200.0, load=None) -> Corner:
    """A `Corner` with its dial, its brackets' stiffnesses, its post's height and its load (its own state, keyed by
    value)."""
    part = Corner()
    part.measured, part.stiffness, part.tall, part.load = measured, tuple(stiffness), tall, load
    return part


def tip_of(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def blocks(c) -> dict:
    """Each direction's block of the message, by its axis."""
    import re

    parts = re.split(r"\n(?=(?:straddles|passes even at the soft end|fails even at the stiff end): along )", c.message)
    return {re.search(r": along (\w) at ", p)[1]: p for p in parts if re.search(r": along (\w) at ", p)}


def capture(part):
    """`part`'s tip_ok loop as the kernel built it, uncalibrated: (node, loop, decl)."""
    got = []
    real = tip.solve_loop
    mp = pytest.MonkeyPatch()
    mp.setattr(tip, "solve_loop", lambda node, loop, decl: got.append((node, loop, decl)) or real(node, loop, decl))
    try:
        build(part, only=["tip_ok"])
    finally:
        mp.undo()
    return got[0]


@pytest.fixture(scope="module")
def captured():
    """The corner's loop (one bracket, the table's row)."""
    return capture(corner())


MIXED = (20000.0, None)  # N·m/rad: a corner of two, one given stiff, the other the table's share


@pytest.fixture(scope="module")
def mixed():
    """A mixed corner's loop: along z its joints' swing is about 3% of the tip's motion (R3 Task 8's
    review: c(0.3) 131.7µm, c(3) 127.9µm at 10N), along x their swing across 0.3 to 3x 0.017µm."""
    return capture(corner(stiffness=MIXED))


@pytest.fixture(scope="module")
def all_given():
    """The corner's loop with its one bracket given (`Bracket(stiffness=)`, the table row's own centre)."""
    return capture(corner(stiffness=(700.0,)))


def model(captured, axis: str, s: float) -> float:
    """The tip's motion (mm) along `axis` at the check's load with the loop's joints scaled by `s`, every other term at
    its centre, the kernel's own solve: the machine whose dial is read."""
    from aicad.kits.structure.kernel.stiffness_report import placed_load

    node, loop, decl = captured
    c = "xyz".index(axis)
    sol = tip.solve_pose(node, tc.scaled(loop, tc.joint_keys(loop), s), decl, 0, own=True)
    u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[0]][:3]
    return float(u @ placed_load(node, decl, c))


def dial(axis, moved, resolution, at=None):
    return cnc.Dial(along=axis, moved=moved * mm, force=FORCE * N, resolution=resolution * mm, at=at)


@pytest.mark.parametrize("axis, s", [("z", 0.5), ("z", 1.7), ("y", 2.6), ("x", 0.35)])
def test_a_loop_whose_joints_are_scaled_by_s_recovers_s(captured, axis, s):
    node, loop, decl = captured
    moved = model(captured, axis, s)
    res = moved / 40
    got = tc.fit(node, loop, decl, _normal(dial(axis, moved, res)))
    assert got.s == pytest.approx(s, rel=1e-5), got
    assert got.lo < s < got.hi, got
    # the interval's ends read the dial less and more one division
    assert model(captured, axis, got.hi) == pytest.approx(moved - res, rel=1e-5)
    assert model(captured, axis, got.lo) == pytest.approx(moved + res, rel=1e-5)
    assert got.keys == ["the brackets bra0–nb0"] and got.solves <= 16, got


def _normal(d):
    """A Dial as `tip_ok` keeps it (its quantities checked, its pose read)."""
    from aicad.kits.cnc.tip import _measured

    return _measured(d, (("x", (1.0, 0, 0), FORCE), ("y", (0, 1.0, 0), FORCE), ("z", (0, 0, 1.0), FORCE)), None)[0]


@pytest.fixture(scope="module")
def calibrated_z(captured):
    moved = model(captured, "z", 0.5)
    return tip_of(build(corner(measured=dial("z", moved, moved / 40)), only=["tip_ok"])), moved


def test_the_report_reads_the_calibration_in_the_accuracy_lines_place(calibrated_z):
    c, moved = calibrated_z
    by = blocks(c)
    z = by["z"]
    line = next(line for line in z.splitlines() if line.startswith("  calibrated:"))
    assert line.startswith("  calibrated: joints ×0.5 (0.4"), line
    assert (f"their centres' stiffness less what is given, from a dial of {moved * 1000:.3g}µm at 10N along z at as "
            f"built (±{moved * 1000 / 40:.3g}µm, its resolution): the brackets bra0–nb0 read calibrated on the rows "
            f"the dial loads; rows it barely loads (under 1% of the joints' work) and placeholder rows keep their own "
            f"bands' ends; every other term on its own band; the dial's reading includes play and the bench, which "
            f"the joints now carry") in line, line
    assert "the cutter" not in line, line  # no cutter on this loop
    assert "uncalibrated:" not in z, z
    # the term: its centre at s, its placeholder rows (torsion, out of plane) on their own ends: its kind kept
    term = next(ln for ln in z.splitlines() if ln.startswith("  1. the brackets"))
    assert ("calibrated ×0.5 (0.4" in term and "from the dial along z on the rows it loads; the rows it barely loads "
            "and the placeholder rows keep their own bands' ends (placeholder)" in term), term
    for axis in "xy":
        assert "uncalibrated: lumped models like this" in by[axis] and "calibrated:" not in \
            by[axis].replace("uncalibrated:", ""), by[axis]
    [row] = [i for i in c.inputs if i.name == "along z: calibration"]
    assert row.value.startswith("joints ×0.5 ("), row.value


def _bracket(loop):
    """The loop's one bracket spring (shared between its poses)."""
    [spring] = {id(sp): sp for pose in loop.springs for sp in pose if sp.joint and sp.band is not None}.values()
    return spring


def test_the_calibrated_band_is_the_fits_interval(captured, calibrated_z):
    """The z head's centre is the dial's reading (the joints at s, the beam at its centre; the cutter-free loop's
    static push is the check's load); its stiff end under it; its soft end still a mechanism: the bracket's torsion
    row, a placeholder pinned at its soft end, keeps it (R3 Task 8's review). The row the dial loads (in plane) reads
    the interval at its ends."""
    import re

    c, moved = calibrated_z
    head = blocks(c)["z"].splitlines()[0]
    centre = float(re.search(r"centre ([\d.e+]+)µm", head)[1])
    assert centre == pytest.approx(moved * 1000, rel=2e-3), head
    stiff = float(re.search(r"\(([\d.e+]+)µm–a mechanism", head)[1])
    assert stiff < centre, head
    node, loop, decl = captured
    spring = _bracket(loop)
    got = tc.fit(node, loop, decl, _normal(dial("z", moved, moved / 40)))
    assert got.rows == {id(spring): {4}}, got.rows
    band = _bracket(tc.calibrated(loop, got)).band
    k = spring.band.centre[4]
    assert band.centre[4] == pytest.approx(k * got.s) and band.stiff[4] == pytest.approx(k * got.hi)
    assert band.soft[4] == pytest.approx(k * got.lo)
    for d in (3, 5):  # its placeholders: their own ends where wider, their centres scaled
        assert band.soft[d] == spring.band.soft[d] == 0.0 and band.stiff[d] >= spring.band.stiff[d], d
        assert band.centre[d] == pytest.approx(spring.band.centre[d] * got.s)
    assert band.kind == "placeholder", band


def test_a_reading_within_a_division_of_the_brackets_edge_reads_s_there(captured):
    node, loop, decl = captured
    for s, over in ((0.3, 1.01), (3.0, 0.99)):
        moved = model(captured, "z", s) * over
        got = tc.fit(node, loop, decl, _normal(dial("z", moved, moved / 40)))
        assert got.s == s and got.edge and got.lo < s < got.hi, got
        assert "(at the bracket's edge: the reading's division overlaps it)" in got.line(loop), got.line(loop)


def test_a_dial_the_rest_of_the_loop_alone_outreads_has_an_unbounded_stiff_end(all_given):
    """The all-given corner along x: its joints (out of plane, the placeholder) move the tip 7.76µm at 3x and the rest
    of the loop alone (the joints rigid) 5.85µm, so a dial reading 3x's to ±1.5 times the difference reads it
    whatever the joints' stiffness above s: s₁ unbounded (sought to `WIDE`), the dial still seeing them (their swing
    across 0.3 to 3x, 17µm, over two divisions)."""
    node, loop, decl = all_given
    moved = model(all_given, "x", 3.0)
    res = 1.5 * (moved - model(all_given, "x", tc.WIDE[1]))
    got = tc.fit(node, loop, decl, _normal(dial("x", moved, res)))
    assert got.hi == math.inf and 0 < got.lo < got.s, got
    assert got.s == pytest.approx(3.0, rel=1e-4), got
    assert " to unbounded)" in got.line(loop), got.line(loop)


def test_a_mixed_corner_keeps_its_given_share_and_scales_the_rest(mixed):
    node, loop, decl = mixed
    keys = tc.joint_keys(loop)
    assert keys == ["the brackets bra0, bra1"], keys
    springs_ = {id(sp): sp for pose in loop.springs for sp in pose if sp.joint and sp.term in keys}
    half = tc.scaled(loop, keys, 0.5)
    halved = {id(sp): sp for pose in half.springs for sp in pose if sp.joint and sp.term in keys}
    given = MIXED[0] * 1000 / 2  # N·mm/rad: the given bracket's figure over the corner's two springs
    assert len(springs_) == len(halved) == 2, springs_
    for spring, scaled in zip(springs_.values(), halved.values()):
        assert tc._fixed(spring)[4] == pytest.approx(given) and tc._at(spring, 4, 0.0) == pytest.approx(given)
        assert tc._rows(spring) == [3, 4, 5], spring
        assert scaled.band.centre[4] == pytest.approx(given + 0.5 * (spring.band.centre[4] - given))
        assert scaled.band.centre[5] == pytest.approx(0.5 * spring.band.centre[5])  # its placeholder: all of it
    moved = model(mixed, "z", 1.7)
    got = tc.fit(node, loop, decl, _normal(dial("z", moved, moved / 1000)))
    assert got.s == pytest.approx(1.7, rel=1e-3) and got.lo < 1.7 < got.hi, got
    assert got.read == keys, got


def _blind(loop_of, axis, moved, res) -> str:
    node, loop, decl = loop_of
    with pytest.raises(tc.CalibrationError) as exc:
        tc.fit(node, loop, decl, _normal(dial(axis, moved, res)))
    assert exc.value.code == "bad-check-args", exc.value.message
    return exc.value.message


def test_a_dial_that_cant_see_the_joints_is_bad_check_args(mixed):
    """The mixed corner along x: its joints move the tip 0.017µm across 0.3 to 3x at 10N, under two divisions of a
    0.01µm dial: no reading it gives calibrates them (not `calibration-out-of-range`). Its reading is still set
    against the model's band there (0.314µm to 0.332µm, every term at its stiff end, then its soft end; R3's
    after-probe): inside it, the dial agrees but can't narrow it; past its soft end, the model misses a term, the gap
    and what it omits said as `calibration-out-of-range` says them; under its stiff end, a term read too soft."""
    inside = _blind(mixed, "x", model(mixed, "x", 1.0), 1e-5)
    assert "this dial can't read the joints along x: they move the tip only 0.0" in inside and \
        "across 0.3× to 3× at 10N, under 2 divisions of its 0.01µm resolution, so it can't calibrate them" in inside, \
        inside
    assert inside.endswith("Its reading lies within the model's band (0.314µm–0.332µm at 10N along x at as built): "
                           "the dial agrees with the model there, but can't narrow its band"), inside
    soft = _blind(mixed, "x", 0.0005, 1e-5)
    assert ("Its reading lies outside the model's band (0.314µm–0.332µm at 10N along x at as built), 0.168µm beyond "
            "its soft end: the model misses a term. The dial moved 0.5µm at 10N, where the model moves at most "
            "0.332µm at its band's soft end (every term there); what it omits, each with the stiffness that alone "
            "would make up, from its centre, the 0.172µm: post: the work: rigid, not priced; and what a dial reads "
            "that the model doesn't: play, the bench") in soft, soft
    stiff = _blind(mixed, "x", 0.0002, 1e-5)
    assert ("Its reading lies outside the model's band (0.314µm–0.332µm at 10N along x at as built), 0.114µm under "
            "its stiff end. The dial moved 0.2µm at 10N, where the model moves at least 0.314µm at its band's stiff "
            "end (every term there): it reads a term too soft") in stiff, stiff


def test_a_rigid_joint_is_no_key(captured):
    _, loop, _ = captured
    inf = (math.inf,) * 6
    rigid = tc._rebanded(loop, tc.joint_keys(loop),
                         lambda sp: springs.Band(inf, inf, inf, sp.band.kind, sp.band.model, sp.band.sources))
    assert tc.joint_keys(loop) and tc.joint_keys(rigid) == []


def test_an_all_given_corner_is_calibrated_on_its_placeholder_rows(all_given):
    """Its one bracket given (`Bracket(stiffness=)`): its in-plane row a measurement already, never scaled; along x the
    dial loads its out-of-plane placeholder, which it calibrates (its centre; its ends kept), the words saying so."""
    node, loop, decl = all_given
    [key] = tc.joint_keys(loop)
    assert loop.terms[key].kind == "placeholder", loop.terms[key]
    assert tc._rows(_bracket(loop)) == [3, 5]  # its in-plane row all given
    moved = model(all_given, "x", 2.0)
    got = tc.fit(node, loop, decl, _normal(dial("x", moved, moved / 40)))
    assert got.s == pytest.approx(2.0, rel=1e-4) and got.read == [], got
    assert "only the joints' placeholder rows carry the dial (their centres scaled, their ends kept)" in \
        got.line(loop), got.line(loop)


def test_a_cut_reads_the_dials_compliance_at_the_cuts_force(captured):
    """Under a `Cut` the loop carries the cut's mean force along z (its axial), not the dial's: the calibrated centre
    is the dial's compliance (moved/force) times it; with no cutter on the loop the line says nothing of one."""
    import re

    from aicad.kits.cnc import C3D_201
    from aicad.kits.cnc import cutting_force

    cut = cutting_force("hardwood", C3D_201, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0 * mm)
    moved = model(captured, "z", 0.5)
    c = tip_of(build(corner(measured=dial("z", moved, moved / 40), load=cut), only=["tip_ok"]))
    z = blocks(c)["z"]
    centre = float(re.search(r"centre ([\d.e+]+)µm", z.splitlines()[0])[1])
    assert centre == pytest.approx(moved * 1000 * cut.axial.value / FORCE, rel=2e-3), z
    line = next(ln for ln in z.splitlines() if ln.startswith("  calibrated:"))
    assert line.startswith("  calibrated: joints ×0.5 (") and "the cutter" not in line, line


def test_the_line_names_the_cutters_peak_on_a_tool_loop():
    """On a tool's loop under a cut's peak the band reads the cutter at the peak and the fit at its own stiffness: its
    centre is the dial's reading scaled to the load, the cutter's peak over it (the words say so)."""
    from types import SimpleNamespace

    fit = tc.Fit(0, 0, _normal(dial("x", 0.05, 0.001)), 1.2, 1.1, 1.3, 1.2, ["k"], read=["k"])
    tool = SimpleNamespace(is_tool=True, poses=[("as built", {})])
    line = fit.line(tool, SimpleNamespace(peak=(1.6, 1.6, 1.0)))
    assert ("; the band reads the cutter at its cut's peak, the fit at its own stiffness (a dial's push is static), "
            "so the band's centre sits over the dial's reading scaled to this load") in line, line
    assert "the cutter" not in fit.line(SimpleNamespace(is_tool=False, poses=[("as built", {})]),
                                        SimpleNamespace(peak=(1.6,)))


@pytest.mark.parametrize("s, side", [(0.25, "most"), (4.0, "least")])
def test_a_factor_outside_0_3_to_3_is_refused(captured, s, side):
    moved = model(captured, "z", s)
    c = tip_of(build(corner(measured=dial("z", moved, moved / 40)), only=["tip_ok"]))
    assert c.status == "fail" and c.code == "calibration-out-of-range", c.message
    m = c.message
    assert f"needs the joints ×{s:.2g}" in m and "outside 0.3 to 3: the model misses a term" in m, m
    assert f"where the model moves at {side}" in m, m
    assert "post: the work: rigid, not priced" in m, m  # the omitted terms, named
    assert "play" in m and "the bench" in m, m


def test_a_coarse_dial_or_a_stray_direction_is_bad_check_args():
    from aicad.kits.mech import Carriage

    block = Carriage("MGN12H")

    def refused(measured):
        with pytest.raises(ModelError) as exc:
            cnc.tip_ok(block.rail, block, load=30 * N, within=0.1 * mm, measured=measured)
        assert exc.value.code == "bad-check-args"
        return exc.value.message

    m = refused(dial("x", 0.02, 0.011))
    assert "(its resolution is over half its reading): a finer dial (0.001*mm), or a larger force" in m, m
    assert "one of the directions this check loads (x, y, z)" in refused(dial("w", 0.06, 0.01))
    assert "two dials along x" in refused([dial("x", 0.06, 0.01), dial("x", 0.05, 0.01)])
    assert "a cnc.Dial or a list of them" in refused(0.06 * mm)
    assert "moved= is over 0" in refused(dial("y", 0.0, 0.01))


def test_a_pose_that_is_none_of_the_checks_is_bad_check_args(captured):
    c = tip_of(build(corner(measured=dial("z", 0.5, 0.01, at="somewhere")), only=["tip_ok"]))
    assert c.status == "fail" and c.code == "bad-check-args", c.message
    assert "the dial's pose (somewhere) is none of the check's poses (as built)" in c.message, c.message
    named = tip_of(build(corner(measured=dial("z", model(captured, "z", 1.2), 0.01, at="as built")),
                         only=["tip_ok"]))
    assert "calibrated: joints ×1.2 (" in named.message, named.message


DIAL_STAGE = '''
from aicad import *
from aicad.kits import cnc, mech
from lib.stage import Stage


class DialStage(Stage):
    """One axis, its dial at the slide's to() (a tuple of them, as at= takes a pose)."""

    def checks(self):
        yield cnc.tip_ok(self.plate.flange_seat, self.bed, load=30 * N, within=0.01 * mm, by=[self.slide],
                          measured=cnc.Dial(along="x", moved=0.01 * mm, force=30 * N, resolution=0.001 * mm,
                                             at=(self.slide.to(AT * mm),)))


__main_part__ = DialStage
'''


@pytest.mark.parametrize("at, words", [
    ("150", "the loop has no joint term to calibrate"),  # the pose matched by its slide: then no joint to scale
    ("37", "the dial's pose (plate at 37mm) is none of the check's poses (plate -150mm; plate 0mm; plate 150mm)")])
def test_a_stages_dial_at_a_slides_to_names_its_pose(tmp_path_factory, at, words):
    """A stage's loop (its guides and its drive, no joint term): a dial `at` a slide's `to()` tuple is matched to the
    check's pose by its slide (its label differs), and then refused, as it has nothing to calibrate."""
    import shutil
    from pathlib import Path

    from aicad import build_file

    router = Path(__file__).parents[2] / "examples" / "router"
    root = Path(shutil.copytree(router, tmp_path_factory.mktemp("t") / "router",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    (root / "parts" / "dialstage.py").write_text(DIAL_STAGE.replace("AT", at))
    c = tip_of(build_file("parts/dialstage.py", root=root, only=["tip_ok"]))
    assert c.status == "fail" and c.code == "bad-check-args", c.message
    assert words in c.message, c.message


NUT_Z = '''
from aicad import *
from aicad.kits import cnc, mech
from dataclasses import replace
from aicad.kits.cnc import C3D_201, EndMill, EndMillSpec, Spindle, spindle
from parts.router import COLLET, NOSE, ZStage


class NutZ(ZStage):
    """Z alone, its spindle in its clamp, the tip at the spindle's nut (a dial at the collet). Its spindle's shaft
    unknown (fab gaps 2026-11-08: the DC52's shaft and bearings would read its nose): the nose omitted."""

    end_mill: EndMillSpec = C3D_201
    stiff = None
    shaft = False

    def tool_extras(self, lay):
        spec = spindle("DC52_500W") if self.shaft else replace(spindle("DC52_500W"), shaft=None)
        self.spindle = Spindle(spec=spec, nose=NOSE, stiffness=self.stiff)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET)
        joint(self.spindle.nut, self.cutter.nut)
        from lib.router_parts import BORE_Z, CAP_X, ClampCap, cradle_x

        cx = self.pos + cradle_x(self.end_mill)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def checks(self):
        yield cnc.tip_ok(self.spindle.nut, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide], name="plain")
        yield cnc.tip_ok(self.spindle.nut, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide], name="outside",
                          measured=cnc.Dial(along="y", moved=0.05 * mm, force=30 * N, resolution=0.001 * mm))
        yield cnc.tip_ok(self.spindle.nut, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide], name="inside",
                          measured=cnc.Dial(along="y", moved=0.0012 * mm, force=30 * N, resolution=0.0001 * mm))


class StiffNutZ(NutZ):
    """Its nose stated."""

    stiff = 2 * N / um

    def checks(self):
        yield cnc.tip_ok(self.spindle.nut, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide], name="plain")


class ShaftNutZ(StiffNutZ):
    """Its nose read from the DC52's shaft and bearings (fab gaps 2026-11-08)."""

    stiff = None
    shaft = True
'''


@pytest.fixture(scope="module")
def nut_z(tmp_path_factory):
    """A Z stage's checks with the tip at its spindle's nut (the router's copied, its ZStage): each by its name."""
    import shutil
    from pathlib import Path

    from aicad import build_file

    router = Path(__file__).parents[2] / "examples" / "router"
    root = Path(shutil.copytree(router, tmp_path_factory.mktemp("z") / "router",
                                ignore=shutil.ignore_patterns("out", ".aicad", "__pycache__")))
    (root / "parts" / "nutz.py").write_text(NUT_Z)
    plain = build_file("parts/nutz.py:NutZ", root=root, only=["plain", "outside", "inside"])
    stiff = build_file("parts/nutz.py:StiffNutZ", root=root, only=["plain"])
    shaft = build_file("parts/nutz.py:ShaftNutZ", root=root, only=["plain"])
    return {**{c.name: c for c in plain.checks}, "stiff": next(c for c in stiff.checks if c.name == "plain"),
            "shaft": next(c for c in shaft.checks if c.name == "plain")}


def test_a_tip_at_the_spindles_nut_still_reads_its_nose(nut_z):
    """A dial at the collet (tip=<head>.nut) reads the nose between the spindle's body and the nut: omitted, with its
    break-even, where no stiffness is stated (across the tool; along it, it moves nothing); a term where it is."""
    c = nut_z["plain"]
    [omitted] = [i.value for i in c.inputs if i.name == "omitted"]
    assert "spindle's nose: no stiffness given: Spindle(..., stiffness=)" in omitted, omitted
    by = blocks(c)
    assert "spindle's nose (passes only if it is over " in by["y"] and "Spindle(..., stiffness=))" in by["y"], by["y"]
    assert "spindle's nose (radial: it does not move the tip along the tool)" in by["x"], by["x"]
    stiff = nut_z["stiff"]
    assert "its nose 2N/µm (given, Spindle(..., stiffness=)), at its nut: its tilt under the cutter's moment not in " \
        "it (given)" in blocks(stiff)["y"], stiff.message
    assert "spindle's nose" not in next(i.value for i in stiff.inputs if i.name == "omitted")
    # fab gaps 2026-11-08: a spindle whose spec carries its shaft and bearings reads its nose from them, a band
    # (typical), and names its collet apart with its break-even
    shaft = nut_z["shaft"]
    y = blocks(shaft)["y"]
    assert "its nose from its shaft: Ø8, its last 40mm a Ø16 chuck on 2 x 608" in y and "(typical)" in y, y
    assert "spindle's collet (" in y and "Spindle(..., stiffness=))" in y, y
    assert "decides: spindle's nose" in y and "a stiffer spindle" in y, y
    assert "spindle's nose" not in next(i.value for i in shaft.inputs if i.name == "omitted")


def test_a_dial_that_cant_calibrate_a_nut_tips_joints_still_reads_against_its_band(nut_z):
    """The Z stage's only joints (its clamp caps', bounded) carry none of the tip's motion along y, so no dial
    calibrates them (`bad-check-args`); a reading past the band's soft end names the nose with the stiffness that
    alone would close the gap from the centre (50µm at 30N, the centre 1.2µm: about 0.61 N/µm), one inside agrees."""
    out = nut_z["outside"]
    assert out.status == "fail" and out.code == "bad-check-args", out.message
    m = out.message
    assert "the loop's joints (the ClampCap–ZPlate joints) don't move the tip along y" in m, m
    assert "Its reading lies outside the model's band (0.835µm–1.64µm at 30N along y at plate -40mm), 48.4µm beyond " \
        "its soft end: the model misses a term" in m, m
    assert "spindle's nose (no stiffness given: Spindle(..., stiffness=); it alone would close the gap at about " \
        "0.61 N/µm)" in m and "play (plate on bed's rails ≤ 3µm" in m and "the bench" in m, m
    inside = nut_z["inside"]
    assert inside.code == "bad-check-args" and inside.message.endswith(
        "the dial agrees with the model there, but can't narrow its band"), inside.message


def test_the_check_cache_keys_the_dial_by_value(tmp_path, captured):
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path / "cache")
    moved = model(captured, "z", 0.8)

    def run(reading):
        return build(corner(measured=dial("z", reading, 0.005)), only=["tip_ok"], cache=cache)

    first = run(moved)
    assert any("tip_ok" in m for m in first.check_cache["misses"]), first.check_cache
    again = run(moved)
    assert any("tip_ok" in h for h in again.check_cache["hits"]), again.check_cache
    changed = run(moved * 1.1)
    assert any("tip_ok" in m for m in changed.check_cache["misses"]), changed.check_cache
    assert tip_of(changed).message != tip_of(again).message
