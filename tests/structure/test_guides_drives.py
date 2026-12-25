"""R2 Task 2 (spec §1, §5, §11.1): the catalogue's guides and drives as springs with bands (an MGN12H's roll and the
2 x 2 pitch, the SFU1204's series against the research's, the coupler reflected through its lead, Hiwin's worked
example and fixed–fixed), and `holds` through them on one router stage: a load across the rails and normal to them
is no longer a mechanism, a load along them runs through the drive into the BK10 and is rated, every block is rated
against its C0; a load whose drive is off the path is `load-not-carried`, never a 0mm pass; `carry` keeps a split
load's moment; `Carriage(preload=)`."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import build_file
from aicad.kits.mech import Carriage
from aicad.kits.mech.catalogue.data import MGN12H
from aicad.kits.mech.catalogue.screw_data import BK10, SFU1204
from aicad.strength import springs as sp
from aicad.strength.frame import BeamFrame, Spring, Tie
from aicad.strength.frame_linear import Linear

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SLIT_25 = SimpleNamespace(stiffness=SimpleNamespace(value=380.0))  # Misumi's 25mm slit, N·m/rad
JAW_BLUE = SimpleNamespace(stiffness=SimpleNamespace(value=16.0))


def test_an_mgn12hs_roll_is_k_r2():
    """The research's estimate: 63 N/µm x (M0X/C0)², 2.66 x 10³ N·m/rad at the stiff end; 188µm at 50N 100mm off a
    single rail. R2 fix B (T2 I2): its radial rows push and pull, so the radial row and roll take the mean of radial
    and reverse-radial, ½(1 + 0.5 to 1.0) of Hiwin's k: 0.75 at the soft end, 0.85 the centre, 1.0 the stiff end."""
    band = sp.guide(MGN12H)
    k_r2 = 63e3 * (38.2e3 / 5880) ** 2
    assert (band.soft[3], band.centre[3], band.stiff[3]) == pytest.approx((0.75 * k_r2, 0.85 * k_r2, k_r2), rel=1e-9)
    assert band.stiff[3] / 1e6 == pytest.approx(2.66, abs=0.005)
    assert 50 * 100 / band.stiff[3] * 100 == pytest.approx(0.188, abs=0.001)
    assert (band.soft[1], band.centre[1], band.stiff[1]) == pytest.approx((0.75 * 63e3, 0.85 * 63e3, 63e3))
    assert (band.soft[2], band.centre[2], band.stiff[2]) == pytest.approx((0.5 * 63e3, 0.7 * 63e3, 63e3))
    assert band.centre[0] == 0.0  # along the rail: free, the drive's
    assert band.kind == "unverified" and "other makers: unverified" in band.model
    assert "reverse-radial 0.7x (0.5 to 1)" in band.model and "the mean of radial and reverse-radial" in band.model


def _pitch(moments: bool, end: str = "centre") -> float:
    """2 x 2 MGN12H Z0 blocks 50mm apart along their rails, 92mm across, under a rigid plate, the tip 145mm out from
    the blocks along z (normal to the plate), 50N along the rails: the tip's motion (mm), each block at its band's
    `end`."""
    f = BeamFrame()
    plate = f.node((0, 0, 0))
    ground = f.node((0, 0, 0))
    tip = f.node((0, 0, 145.0))
    f.ties.append(Tie(plate, tip, arm=True))
    band = sp.guide(MGN12H)
    rows = ((1.0, 0, 0), (0, 0, 1.0), (0, -1.0, 0))  # along x, radial z, lateral
    for x in (-25.0, 25.0):
        for y in (-46.0, 46.0):
            a, b = f.node((x, y, 0)), f.node((x, y, 0))
            f.ties += [Tie(ground, a, arm=True), Tie(plate, b, arm=True)]
            k = list(band.at(end))
            if not moments:
                k[3] = k[4] = k[5] = 0.0
            f.springs.append(Spring(a, b, tuple(k), rows))
    # the drive holds it along x at the plate (a stiff spring there, so the pitch is the blocks' alone)
    f.springs.append(Spring(ground, plate, (1e12, 0, 0, 0, 0, 0)))
    got = Linear(f, {ground: range(6)}).solve([{tip: np.array([50.0, 0, 0, 0, 0, 0])}])
    return float(got.u[0][tip][0]) - 50.0 / 1e12


def test_two_by_two_blocks_pitch_as_the_research_says():
    """The research (carriage_and_screw_stiffness.md §2): k̄ ≈ 0.85 x 63 ≈ 54 N/µm, 6.7µm at the 145mm tip with block
    pitch included. R2 fix B (T2 I2): the band brackets it, 5.23µm (k, pitch over the block) to 7.81µm (0.75k, over
    the body), centre 6.53µm; on radial springs only the centre is 6.67µm / 0.85."""
    assert _pitch(False) * 1000 == pytest.approx(50 * 145 ** 2 / (4 * 0.85 * 63e3 * 25 ** 2) * 1000, rel=1e-6)
    assert _pitch(False, "stiff") * 1000 == pytest.approx(6.67, abs=0.01)
    stiff, centre, soft = (_pitch(True, end) * 1000 for end in ("stiff", "centre", "soft"))
    assert stiff == pytest.approx(5.23, abs=0.01) and centre == pytest.approx(6.53, abs=0.01)
    assert soft == pytest.approx(7.81, abs=0.01)
    assert stiff < 6.7 < soft  # the research's own centre inside the band


def test_the_nut_by_hiwins_m39_each_makers_k_at_its_own_c():
    """R2 fix B (T2 I1): TBI's K 255 N/µm at TBI's own C 8.85kN (not the Phidgets 5.8kN), Hiwin's 182 at its 570kgf:
    39.05 to 46.84 N/µm at 30N, 31.0 to 37.2 at 15N, 46.3 to 55.5 at 50N."""
    stiff, soft, words = sp.nut(SFU1204, 30.0)
    assert soft / 1000 == pytest.approx(0.8 * 182.4 * (30 / (0.28 * 5590)) ** (1 / 3), rel=2e-3)  # Hiwin's 12-4B1
    assert stiff / 1000 == pytest.approx(0.8 * 255 * (30 / (0.28 * 8850)) ** (1 / 3), rel=1e-9)  # TBI's at 8.85kN
    assert soft / 1000 == pytest.approx(39.05, abs=0.01) and stiff / 1000 == pytest.approx(46.84, abs=0.01)
    assert "Hiwin M39" in words and "255N/µm at C 8.85kN (TBI" in words and "5.8kN" not in words, words
    for fa, lo, hi in ((15.0, 31.0, 37.2), (50.0, 46.3, 55.5)):
        stiff, soft, _ = sp.nut(SFU1204, fa)
        assert (soft / 1000, stiff / 1000) == pytest.approx((lo, hi), abs=0.05)


def test_a_nuts_k_is_read_only_at_the_rating_that_shares_its_source():
    """The SFU1605's `ca` is Hiwin's rolled 860kgf, its K TBI's 314 N/µm: K pairs with TBI's own 13.53kN; a spec of
    your own whose K shares no rating's source takes the larger C (the softer reading), labelled assumed."""
    from dataclasses import replace

    from aicad.cards._core import Source, sourced
    from aicad.core.units import Quantity
    from aicad.kits.mech.catalogue.screw_data import SFU1605

    stiff, _, words = sp.nut(SFU1605, 30.0)
    assert stiff / 1000 == pytest.approx(max(0.8 * 314 * (30 / (0.28 * 13530)) ** (1 / 3),
                                             0.8 * 236.3 * (30 / (0.28 * 950 * 9.80665)) ** (1 / 3)), rel=2e-3)
    mine = Source("my nut's datasheet", "K 255N/µm", "maker")
    own = replace(SFU1204, nut_k=sourced(Quantity(255e3, "stiffness"), mine))
    stiff, soft, words = sp.nut(own, 30.0)
    assert stiff / 1000 == pytest.approx(max(46.84, 39.05), abs=0.01)
    assert "assumed: its K's own C unknown, read at the larger rating" in words, words


def test_the_sfu1204_drive_sums_as_the_research_says():
    """400mm from its BK10 at 50N: about 17 N/µm, about 12 with a blue jaw coupler (the research's 15 to 20)."""
    slit = sp.drive(SFU1204, BK10, SLIT_25, 400.0, 50.0)
    jaw = sp.drive(SFU1204, BK10, JAW_BLUE, 400.0, 50.0)
    assert 15.0 < slit.soft[0] / 1000 < slit.stiff[0] / 1000 < 17.5
    assert 10.5 < jaw.soft[0] / 1000 < jaw.stiff[0] / 1000 < 12.5
    assert slit.kind == "derived" and "BK10 65N/µm (THK)" in slit.model


def test_a_coupler_reflects_through_its_lead():
    """Misumi's 170 N·m/rad slit on a 4mm lead is 420 N/µm; the router's 25mm 380 is 938."""
    assert sp.reflected(170e3, 4.0) / 1000 == pytest.approx(419.6, abs=0.5)
    assert sp.reflected(380e3, 4.0) / 1000 == pytest.approx(937.5, abs=0.5)


def test_hiwins_worked_example_and_fixed_fixed():
    """Hiwin's Ø40 x 10: Ks 20.5, Kn 46, Kb 105 kgf/µm give 12.35 (12.5 by the sum: Hiwin rounds); fixed–fixed's Ks
    82 gives 23, 45% less lost motion. A fixed–fixed screw at mid-span is four times a fixed–supported one at its
    length (THK eq. 39)."""
    assert sp.series(20.5, 46, 105) == pytest.approx(12.35, rel=0.015)
    assert sp.series(82, 46, 105) == pytest.approx(23.0, rel=0.01)
    assert 1 - sp.series(20.5, 46, 105) / sp.series(82, 46, 105) == pytest.approx(0.45, abs=0.02)
    assert sp.screw_shaft(SFU1204, 200.0, length=400.0) == pytest.approx(4 * sp.screw_shaft(SFU1204, 400.0))


def test_a_drive_band_ends_bound_its_centre_and_the_motor_adds_in_series():
    band = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0)
    assert band.soft[0] < band.centre[0] < band.stiff[0]
    held = sp.drive(SFU1204, BK10, SLIT_25, 357.5, 30.0, holding=63e3)  # a 1.26 N·m NEMA 23's 63 N·m/rad
    assert held.stiff[0] < band.stiff[0] and "holding 63N·m/rad (given)" in held.model


def test_preload_exceeded_only_where_a_preload_is_stated():
    assert not sp.preload_exceeded(MGN12H, "Z0", 1e4)
    assert not sp.preload_exceeded(MGN12H, "unbranded", 1e4)
    assert not sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 - 1)
    assert sp.preload_exceeded(MGN12H, "Z1", 2.8 * 0.02 * 3720 + 1)


@pytest.mark.parametrize("cls, share", [("Z0", 0.02), ("ZA", 0.07), ("ZB", 0.10)])
def test_preload_exceeded_per_hg_class(cls, share):
    """R2 fix B (T2 I4): Hiwin's HG classes (2024 Table 3.3): Z0 a slight preload, 0 to 0.02·C (a stated one: its
    2.8·P0 applies); ZA 0.05 to 0.07·C; ZB over 0.1·C. R2 fix B2 (fix-B-rereview m1): every range read at its top, as
    the spec reads Z1's 0 to 0.02·C (ZA 0.07·C, was its lower end 0.05), ZB at its floor, the one figure it gives."""
    from aicad.kits.mech.catalogue.data import HGH15CA

    c = HGH15CA.c.value
    assert not sp.preload_exceeded(HGH15CA, cls, 2.8 * share * c * (1 - 1e-6))
    assert sp.preload_exceeded(HGH15CA, cls, 2.8 * share * c * (1 + 1e-6))
    p0, words = sp.preload_p0(HGH15CA, cls)
    assert p0 == pytest.approx(share * c) and "Hiwin" in words


def test_a_preloads_fix_names_a_heavier_class_only_where_there_is_one():
    from aicad.kits.mech.catalogue.data import HGH15CA

    assert "a heavier preload class (ZA, ZB)" in sp.preload_fix(HGH15CA, "Z0")
    assert "heavier preload class" not in sp.preload_fix(HGH15CA, "ZB")
    assert "a larger block or more blocks" in sp.preload_fix(HGH15CA, "ZB")
    assert "Z1" not in sp.preload_fix(MGN12H, "Z1").split("heavier")[-1]


def test_a_carriage_takes_its_preload_class_or_unbranded():
    assert Carriage("MGN12H").preload == "Z0"
    assert Carriage("MGN12H", preload="Z1").preload == "Z1"
    assert Carriage("MGN12H", preload="unbranded").preload == "unbranded"
    with pytest.raises(Exception, match="one of Z0, Z1, unbranded"):
        Carriage("MGN12H", preload="ZA")
    assert "unbranded: no measured data" in sp.guide(MGN12H, "unbranded").model


def test_a_carriages_preload_survives_patterns_and_copies():
    """R2 fix B (T2 I3): `Carriage(preload=)` kept by `.at_each`, `_copy_of` and a fresh copy, and in its cache key."""
    from aicad import Part, mm, xyz
    from aicad._build import _fresh_copy
    from aicad.core.part import _copy_of

    class A(Part):
        def build(self):
            self.cs = Carriage("MGN12H", preload="Z1").at_each([xyz(x=0 * mm), xyz(x=50 * mm)])
            self.us = Carriage("MGN12H", preload="unbranded").at_each([xyz(y=0 * mm), xyz(y=50 * mm)])

    a = A()
    a.record()
    assert [c.preload for c in a.cs] == ["Z1", "Z1"] and [c.preload for c in a.us] == ["unbranded"] * 2
    one = Carriage("MGN12H", preload="Z1")
    assert _copy_of(one).preload == "Z1" and _fresh_copy(one).preload == "Z1"
    assert one._inputs() != Carriage("MGN12H")._inputs()  # the build cache keys it
    assert "unbranded: no measured data" in sp.guide(a.us[0].spec, a.us[0].preload).model


def test_split_weighs_moments_at_a_tenth_of_the_holders_spread():
    """R2 fix B (T2 I5): Σ|f|² + Σ|m|²/(L/10)², scale-free: 30N at 143.5mm across two holders L apart along y leaves
    each 4305/52 = 82.8N·mm about x whether they are 100mm or 2mm apart."""
    from aicad.kernel.loads import split

    for spread in (100.0, 2.0):
        at = [np.array([0.0, -spread / 2, 0.0]), np.array([0.0, spread / 2, 0.0])]
        shares = split(np.array([0.0, 0.0, -143.5]), np.array([0.0, 30.0, 0.0]), np.zeros(3), at)
        for _, m in shares:
            assert m[0] == pytest.approx(4305 / 52, rel=1e-6), (spread, m)


def test_carry_keeps_a_split_loads_moment():
    """A load reaching two holders keeps, at each share, the moment of its force about where it enters."""
    from aicad.kernel.loads import carry
    from aicad.strength.loading import PointLoad

    link = lambda p: SimpleNamespace(screws=[SimpleNamespace(point=np.array(p, float))], contacts=[], touch=None,  # noqa: E731
                                     slides=[], jointed=None)
    links = {frozenset(("tool", "a")): link((0, -50, 0)), frozenset(("tool", "b")): link((0, 50, 0))}
    part = SimpleNamespace()
    g = SimpleNamespace(kids={n: SimpleNamespace(part=part) for n in ("tool", "a", "b")},
                        neighbours=lambda n: {"tool": ["a", "b"], "a": ["tool"], "b": ["tool"]}[n],
                        link=lambda x, y: links[frozenset((x, y))], __dict__={})
    force = PointLoad("tool", np.array([0, 0, -143.5]), np.array([0.0, 30.0, 0.0]), np.zeros(3), "short", "cut", "cut")
    got = carry(g, force, {"a", "b"})
    total_f = sum(c.force for c in got)
    total_m = sum(c.moment + np.cross(c.point, c.force) for c in got)
    assert np.allclose(total_f, force.force)
    assert np.allclose(total_m, np.cross(force.point, force.force))  # 4.3 N·m about x, kept
    assert np.linalg.norm(total_m) / 1000 == pytest.approx(4.305, abs=1e-3)


STAGE = '''
from aicad import *
from aicad.kits.structure import Load, Support, holds_ok
from lib.stage import Stage


class OneStage(Stage):
    """One axis held at its motor plate, loaded at its nut's seat on the plate."""

    def checks(self):
        for f in ((30 * N, 0 * N, 0 * N), (0 * N, 30 * N, 0 * N), (0 * N, 0 * N, 30 * N)):
            yield holds_ok(self.plate, self.carriages, self.rails, self.bed, supports=[Support(self.mplate)],
                        loads=[Load(self.plate.flange_seat, force=f, kind="short")])
        # its bed off the path: nothing on it holds the plate along its rails
        yield holds_ok(self.plate, self.carriages, self.rails, supports=[Support(self.bed)],
                    loads=[Load(self.plate.flange_seat, force=(30 * N, 0 * N, 0 * N), kind="short")])


__main_part__ = OneStage
'''


@pytest.fixture(scope="module")
def stage(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("s") / "router", ignore=IGNORE))
    (root / "parts" / "one.py").write_text(STAGE)
    return build_file("parts/one.py", root=root)


def _holds(stage):
    return [c for c in stage.checks if c.name.startswith("holds")]


def test_a_stage_is_no_longer_a_mechanism_in_any_direction(stage):
    along, across, normal, _ = _holds(stage)
    for c in (along, across, normal):
        assert c.passed, c.message
        assert "4 guides, 1 drives" in c.message, c.message
        assert c.measured.value > 1e-4, c.message  # a number, not a vacuous 0mm
    assert "free to" not in along.message + across.message + normal.message


def test_a_load_along_the_rails_runs_through_the_drive_into_the_bk10_and_is_rated(stage):
    along = _holds(stage)[0]
    [rigid] = [i for i in along.inputs if "'s drive (SFU1204" in i.name and "rigid" in i.name]
    assert "30N along it into its BK10, against its permissible axial load 3100N (THK)" in rigid.value, rigid.value
    # the drive's give: about 2µm (15 N/µm), the frame's beside it
    assert 0.0015 < along.measured.value < 0.006, along.measured


def test_every_block_is_rated_against_its_c0(stage):
    across = _holds(stage)[1]
    rated = [i for i in across.inputs if " on rails[" in i.name and "rigid" in i.name]
    assert len(rated) == 4
    assert all("against C0 5880N" in i.value and "f_s 3 (Hiwin)" in i.value for i in rated)


def test_a_load_whose_drive_is_off_the_path_is_not_carried(stage):
    off = _holds(stage)[3]
    assert off.passed and off.warns == "load-not-carried", off.message
    assert "slide along x on their rails, and no drive on the path holds them along it" in off.message, off.message


def test_a_screw_fixed_at_both_ends_is_one_whole_shared_by_the_two():
    """THK's fixed-fixed screw, A·E·L/(a·b): each support takes its share by the screw to it, wherever the nut stands,
    and a support alone takes the whole of its own (#198)."""
    from aicad.strength.springs import fixed_share

    length = 400.0
    for a in (50.0, 200.0, 350.0):
        near, far = fixed_share(a, length), fixed_share(length - a, length)
        assert near + far == pytest.approx(1.0) and near == pytest.approx((length - a) / length)
        whole = sp.drive(SFU1204, BK10, None, a, 100.0, length=length)
        assert whole.times(near).stiff[0] + whole.times(far).stiff[0] == pytest.approx(whole.stiff[0])
    assert fixed_share(50.0, None) == 1.0
