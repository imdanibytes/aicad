"""examples/router after R1's after-probes (batch 9): Z's spindle cradle follows the chosen cutter's stickout, so a
#102 (20.1mm out of the ERM11) reaches the spoilboard as the #201 (45.5mm) does (all three probes moved the cradle
22 to 25.4mm down the plate by hand); the stage bed's floor takes a stock M5 into a 6mm T-nut (a and b deepened the
counterbore by hand: under the old 5.2mm one, an M5x12 engaged 3.2mm and an M5x16 bottomed out in the slot). Each is
built from a copy of the example with a small part file of its own (a full router build is about a minute)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file, mm
from aicad.kernel.faces import bounds

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

PROBES = '''
from aicad import *
from aicad.parts import C3D_102, C3D_201, Extrusion, TNut

from lib.stage import Bed
from parts.router import ZStage


class Z201(Assembly):
    def build(self):
        self.z = ZStage(end_mill=C3D_201).at(0 * mm, 0 * mm, 0 * mm, axis="-y", turn=90 * deg)  # upright, as in X


class Z102(Assembly):
    def build(self):
        self.z = ZStage(end_mill=C3D_102).at(0 * mm, 0 * mm, 0 * mm, axis="-y", turn=90 * deg)


class Z201Short(Assembly):  # R2 H2: the #201 gripped 15mm deep (EndMill(insert=)), 48.5mm out
    def build(self):
        self.z = ZStage(end_mill=C3D_201, insert=15 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="-y", turn=90 * deg)


class OnTNuts(Assembly):
    """Y's bed (as the router makes it) on two 4040 cross members, a T-nut in a top slot under each floor hole."""

    def build(self):
        self.bed = Bed(x0=-250 * mm, x1=254 * mm, rail_y=110 * mm, bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                       bolt_zb=-46 * mm, mount_x=120 * mm, mount_y=60 * mm)
        self.beam = Extrusion("HFS5-4040", length=300 * mm).at(-110 * mm, -150 * mm, -73 * mm, axis="+y")
        self.beam2 = Extrusion("HFS5-4040", length=300 * mm).at(110 * mm, -150 * mm, -73 * mm, axis="+y")
        self.nuts = TNut("HNTT5-5").at_each([Pose(sx * 120 * mm, sy * 60 * mm, -53 * mm)
                                             for sx in (-1, 1) for sy in (-1, 1)])

    def checks(self):
        yield screw_fits(M5, 12 * mm, through=self.bed.mount_taps, into=self.nuts)
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    (root / "parts" / "probes.py").write_text(PROBES, encoding="utf-8")
    return root


def _tip(result) -> float:
    """The cutter's tip: its lowest point (Z stands upright, its travel along +z)."""
    return bounds(result.built.children["z"].children["cutter"].shape)[2]


def test_the_cradle_follows_the_cutter_so_a_102_ends_where_a_201_does(project):
    tall = build_file("parts/probes.py:Z201", root=project, checks=False)
    short = build_file("parts/probes.py:Z102", root=project)
    assert tall.ok and short.ok, [d.message for d in (*tall.diagnostics, *short.diagnostics) if d.level == "error"]
    assert _tip(short) == pytest.approx(_tip(tall), abs=1e-6)
    assert all(c.passed for c in short.checks), [c.message for c in short.checks if not c.passed]
    # fab gaps round two (2026-11-07): Z's gas strut is over its weight by design, so its drives check warns
    # backdrives, allowed in ZStage with that reason; no other check warns
    allowed = {d.code: d.suppressed_reason for d in short.diagnostics if d.suppressed_reason}
    warned = {c.warns for c in short.checks if c.warns}
    assert warned == {"backdrives"}, [c.message for c in short.checks if c.warns]
    assert "the gas strut's 50N to 65N" in allowed["backdrives"], allowed
    plate = short.built.part.z.plate
    assert plate.cradle_x.value == pytest.approx(20.1 - 45.5, abs=0.05)  # the #102's stickout less the #201's


def test_the_beds_floor_takes_a_stock_m5_into_a_t_nut(project):
    result = build_file("parts/probes.py:OnTNuts", root=project)
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert all(c.passed for c in result.checks), [c.message for c in result.checks]  # the floor under each seat too
    [c] = [c for c in result.checks if c.name == "screw_fits(M5x12)"]
    assert c.message.startswith("M5x12 engages 5.5mm in the 6mm tapped hole (needs 5mm)"), c.message


def test_the_cradle_follows_the_cutters_grip_in_the_collet(project):
    """R2 H2 (the R2 after-probe's stuck point 3): `cradle_x` read the cutter's spec alone, so EndMill(insert=) moved
    the tip and not the cradle. Gripped 15mm deep, not the ERM11's 18 (45.5 to 48.5mm out), the cradle goes 3mm up
    the plate and the tip ends where the #201's does."""
    from aicad.parts import C3D_201

    tall = build_file("parts/probes.py:Z201", root=project, checks=False)
    short = build_file("parts/probes.py:Z201Short", root=project, checks=False)
    assert tall.ok and short.ok, [d.message for d in (*tall.diagnostics, *short.diagnostics) if d.level == "error"]
    assert _tip(short) == pytest.approx(_tip(tall), abs=1e-6)
    plate, cutter = short.built.part.z.plate, short.built.part.z.cutter
    assert cutter.stickout.value == pytest.approx(48.5, abs=1e-9) and cutter.insert.value == 15
    assert plate.cradle_x.value == pytest.approx(3.0, abs=1e-9)
    import sys

    sys.path.insert(0, str(project))
    try:
        from lib.router_parts import cradle_x
    finally:
        sys.path.remove(str(project))
    assert cradle_x(C3D_201, 15 * mm).value == pytest.approx(3.0) and cradle_x(cutter).value == pytest.approx(3.0)
