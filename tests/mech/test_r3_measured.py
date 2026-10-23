"""R3 Task 8 (spec §5): `tip_ok(..., measured=)`. A dial test of the built machine fits the joint terms' stiffness by
one factor s (`kernel.tip_calibrate`), every other term at its centre, and the check then reads the joints on s's
interval (from the dial's resolution), the rest on their bands.

- A small loop (a two-2040 corner on one bracket, its legs in T-nuts) whose joints are scaled by a known s, its dial
  read off the kernel's own solve of that loop, recovers s, within the resolution's interval, and the interval's
  ends read the dial's reading less and more one division.
- Built with the dial: the direction's accuracy line becomes the calibration's ("calibrated: joints ×s (s₀ to s₁)
  ..."), its joint term reads kind `calibrated` on the interval (its soft end no longer a mechanism), and the other
  directions keep the accuracy line.
- 0.25x and 4x are refused `calibration-out-of-range`, "the model misses a term", naming the factor, the omitted
  terms and what a dial reads that the model doesn't (play, the bench).
- `bad-check-args`: a resolution over half the reading, a direction the check doesn't load, two dials along one, a
  pose that is none of the check's, a loop with no joint term to scale (its one bracket given, `Bracket(stiffness=)`).
- The check cache keys the dial by value: a changed reading re-measures, the same replays."""
import pytest

from aicad import M5, Assembly, N, build, deg, joint, mm, screw_fits
from aicad.core.graph import ModelError
from aicad.kernel import tip
from aicad.kernel import tip_calibrate as tc
from aicad.kits import mech
from aicad.parts import Bracket, Extrusion, TNut
from aicad.parts import frame_data as fd
from tests.mech.test_r3_tnut_corner import _Beam

FORCE = 10.0  # N: the check's load and the dial's push


class Corner(Assembly):
    """A two-2040 corner on `len(stiffness)` BRACKET_2028s, each leg in a T-nut, each bracket's `Bracket(stiffness=)`
    (N·m/rad, None the table's row); its tip_ok along x, y and z at 10N, `measured=` as given (`corner`). At module
    level, so the check cache keys it (a class defined in a function is never cached)."""

    measured = None
    stiffness = (None,)
    tall = 200.0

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
        yield mech.tip_ok(self.beam.end, self.post, load=FORCE * N, within=1 * mm, measured=self.measured)


def corner(measured=None, stiffness=(None,), tall=200.0) -> Corner:
    """A `Corner` with its dial, its brackets' stiffnesses and its post's height (its own state, keyed by value)."""
    part = Corner()
    part.measured, part.stiffness, part.tall = measured, tuple(stiffness), tall
    return part


def tip_of(result):
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    return c


def blocks(c) -> dict:
    """Each direction's block of the message, by its axis."""
    import re

    parts = re.split(r"\n(?=(?:straddles|passes even at the soft end|fails even at the stiff end): along )", c.message)
    return {re.search(r": along (\w) at ", p)[1]: p for p in parts if re.search(r": along (\w) at ", p)}


@pytest.fixture(scope="module")
def captured():
    """The corner's loop as the kernel built it, uncalibrated: (node, loop, decl)."""
    got = []
    real = tip.solve_loop
    mp = pytest.MonkeyPatch()
    mp.setattr(tip, "solve_loop", lambda node, loop, decl: got.append((node, loop, decl)) or real(node, loop, decl))
    try:
        build(corner(), only=["tip_ok"])
    finally:
        mp.undo()
    return got[0]


def model(captured, axis: str, s: float) -> float:
    """The tip's motion (mm) along `axis` at the check's load with the loop's joints scaled by `s`, every other term at
    its centre, the kernel's own solve: the machine whose dial is read."""
    from aicad.kernel.tip_report import _dir

    node, loop, decl = captured
    c = "xyz".index(axis)
    sol = tip.solve_pose(node, tc.scaled(loop, tc.joint_keys(loop), s), decl, 0, own=True)
    u = sol.u[c][loop.tip][:3] - sol.u[c][loop.work_nodes[0]][:3]
    return float(u @ _dir(node, decl, c))


def dial(axis, moved, resolution, at=None):
    return mech.Dial(along=axis, moved=moved * mm, force=FORCE * N, resolution=resolution * mm, at=at)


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
    from aicad.kits.mech.tip import _measured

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
    assert (f"their centres' stiffness, from a dial of {moved * 1000:.3g}µm at 10N along z at as built "
            f"(±{moved * 1000 / 40:.3g}µm, its resolution): the brackets bra0–nb0 read calibrated, every other term on "
            f"its own band; the dial's reading includes play and the bench, which the joints now carry") in line, line
    assert "uncalibrated:" not in z, z
    assert "(calibrated)" in z and "1 calibrated" in z, z
    # its soft end no longer a mechanism: the joint reads its centre times s's interval
    assert "a mechanism" not in z.splitlines()[0], z
    for axis in "xy":
        assert "uncalibrated: lumped models like this" in by[axis] and "calibrated:" not in \
            by[axis].replace("uncalibrated:", ""), by[axis]
    [row] = [i for i in c.inputs if i.name == "along z: calibration"]
    assert row.value.startswith("joints ×0.5 ("), row.value


def test_the_calibrated_band_is_the_fits_interval(captured, calibrated_z):
    """The z head's centre is the dial's reading (the joints at s, the beam at its centre; the cutter-free loop's
    static push is the check's load)."""
    import re

    c, moved = calibrated_z
    head = blocks(c)["z"].splitlines()[0]
    centre = float(re.search(r"centre ([\d.e+]+)µm", head)[1])
    assert centre == pytest.approx(moved * 1000, rel=2e-3), head
    stiff, soft = (float(x) for x in re.search(r"\(([\d.e+]+)µm–([\d.e+]+)µm", head).groups())
    assert stiff < centre < soft, head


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
    from aicad.parts import Carriage

    block = Carriage("MGN12H")

    def refused(measured):
        with pytest.raises(ModelError) as exc:
            mech.tip_ok(block.rail, block, load=30 * N, within=0.1 * mm, measured=measured)
        assert exc.value.code == "bad-check-args"
        return exc.value.message

    m = refused(dial("x", 0.02, 0.011))
    assert "(its resolution is over half its reading): a finer dial (0.001*mm), or a larger force" in m, m
    assert "one of the directions this check loads (x, y, z)" in refused(dial("w", 0.06, 0.01))
    assert "two dials along x" in refused([dial("x", 0.06, 0.01), dial("x", 0.05, 0.01)])
    assert "a mech.Dial or a list of them" in refused(0.06 * mm)
    assert "moved= is over 0" in refused(dial("y", 0.0, 0.01))


def test_a_pose_that_is_none_of_the_checks_is_bad_check_args(captured):
    c = tip_of(build(corner(measured=dial("z", 0.5, 0.01, at="somewhere")), only=["tip_ok"]))
    assert c.status == "fail" and c.code == "bad-check-args", c.message
    assert "the dial's pose (somewhere) is none of the check's poses (as built)" in c.message, c.message
    named = tip_of(build(corner(measured=dial("z", model(captured, "z", 1.2), 0.01, at="as built")),
                         only=["tip_ok"]))
    assert "calibrated: joints ×1.2 (" in named.message, named.message


def test_a_loop_with_no_joint_term_to_scale_is_bad_check_args():
    """Its one bracket given (`Bracket(stiffness=)`, a coupon's): a measurement already, never scaled."""
    c = tip_of(build(corner(measured=dial("z", 0.5, 0.01), stiffness=(700.0,)), only=["tip_ok"]))
    assert c.status == "fail" and c.code == "bad-check-args", c.message
    assert "the loop has no joint term to calibrate" in c.message, c.message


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
