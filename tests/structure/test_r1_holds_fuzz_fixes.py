"""The holds bugs the R1 fuzz found (fuzz-triage B2, B6, B9, B10), each as one example: a load's node and a support's
face are read (M·c/I there), the fold is the rotation's size, L/d's depth is not a rounding moment's, a joint() read
as a contact says so. (B7 is in test_sections, B8 in test_frame; the fuzz itself in test_fuzz_holds.)"""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Datum, Load, N, Part, Support, build, deg, holds_ok, joint, mm
from aicad.structure.kernel import structure_measured as kstruct
from aicad.structure.kernel import structure_readings
from aicad.kits.cnc import Extrusion
from aicad.kits.cnc import frame_data as fd
from aicad.profile import Profile
from aicad.structure.sections import make

SOLID = Profile(process="fdm", material="petg", sections={"fdm": {"infill": 1.0}})


def _beam(name, length, port, force, held):
    class Beam(Assembly):
        def build(self):
            self.beam = Extrusion(name, length=length * mm)

        def checks(self):
            supports = ([Support(self.beam.bottom, "fixed")] if held == "cantilever" else
                        [Support(self.beam.bottom, held), Support(self.beam.top, held)])
            yield holds_ok(self.beam, loads=Load(getattr(self.beam, port), tuple(f * N for f in force), kind="short"),
                        supports=supports)

    [c] = build(Beam()).checks
    return c


def _read(c) -> float:
    [value] = [i.value.value for i in c.inputs if i.name.endswith("(the short loads, rigid)")]
    return value


def test_a_cantilevers_root_is_read_at_its_face():
    """B2: a 60mm HFS5-2020 cantilever, 1000N across its top: M·c/I at its foot (von Mises with its shear a little
    over), x1.58 of EN AW-6063's allowable; it passed at x0.972, its root skipped as the support's zone."""
    spec = fd.EXTRUSIONS["HFS5-2020"]
    c = _beam("HFS5-2020", 60, "top", (1000, 0, 0), "cantilever")
    bending = 1000 * 60 * (spec.w.value / 2) / spec.iy.value
    shear = 1.5 * 1000 / spec.area.value
    assert bending <= _read(c) <= math.sqrt(bending ** 2 + 3 * shear ** 2) * (1 + 1e-6)
    # at its foot: 60mm along it, its axis run from its load to its support
    assert not c.passed and "beam at 60mm along it" in c.message, c.message


@pytest.mark.parametrize("held, k", [("pinned", 4), ("fixed", 8)])
def test_the_moment_under_a_mid_span_load_is_read(held, k):
    """B2: a 400mm HFS5-2020 held at both ends, 100N at its mid-span slot: P·L/k·c/I there (it read x0.80 of it
    pinned, x0.67 fixed: the stations within a depth of the load skipped, the next a station's width off)."""
    spec = fd.EXTRUSIONS["HFS5-2020"]
    c = _beam("HFS5-2020", 400, "slot_x0", (-100, 0, 0), held)
    assert _read(c) == pytest.approx(100 * 400 / k * (spec.w.value / 2) / spec.iy.value, rel=0.02)


def _arm():
    class Bar(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(150 * mm, 10 * mm, 6 * mm)
            self.root_frame = Datum.frame(at=(-75 * mm, 0 * mm, 3 * mm), normal="-x")
            self.tip_frame = Datum.frame(at=(75 * mm, 0 * mm, 3 * mm), normal="+x")
            self.port("root", self.root_frame)
            self.port("tip", self.tip_frame)

    class Arm(Assembly):
        def build(self):
            self.bar = Bar()

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2.9 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    return Arm


def test_a_fold_is_the_rotations_size_whatever_the_frames_turn():
    """B6: a 150 x 10 x 6 PETG arm, 2.9N down at its tip, turns 0.12 rad: in a room turned 45° about z too (each
    world component read 0.085 rad there, under 0.1, and it passed)."""
    Arm = _arm()

    def message(spin):
        class Room(Assembly):
            def build(self):
                self.arm = Arm().at(0 * mm, 0 * mm, 0 * mm, spin * deg)

        [c] = build(Room(), SOLID).checks
        fix, _, rest = c.message.partition("; ")  # probe FINDINGS quick fix 4: its fix first
        assert not c.passed and fix.startswith("fix: ") and rest.startswith("folds"), c.message
        return c.message.split("turns it ")[1].split(" rad")[0]

    assert message(0) == message(45) == "0.12"


def _square():
    corners = [(x, y, 0.0) for x, y in ((-10, -40), (10, -40), (10, 40), (-10, 40), (0, -40), (0, 40))]
    S = np.diag([80 * 20 ** 3 / 12, 20 * 80 ** 3 / 12, 0.0])
    return make(1600.0, (0, 0, 0), (0, 0, 1), S, "solid", 1e5, 1600.0, S, corners, 0)


def test_l_over_ds_depth_is_not_a_rounding_moments():
    """B9: a station whose moment is rounding next to what else it carries takes its larger extent as L/d's depth,
    not the extent along that rounding's direction (a 66mm HFS5-2080's needs-fea came and went with its pose)."""
    sec = _square()
    axes = ((0, 0, 1), (1, 0, 0), (0, 1, 0))
    _, depth, _ = structure_readings._stress(sec, axes, (0.0, 500.0, 0.0, 0.0, 1e-9, 0.0))
    assert depth == pytest.approx(80.0)
    _, depth, _ = structure_readings._stress(sec, axes, (0.0, 500.0, 0.0, 0.0, 0.0, 1e-9))
    assert depth == pytest.approx(80.0)
    _, bent, _ = structure_readings._stress(sec, axes, (0.0, 500.0, 0.0, 0.0, 2e4, 0.0))  # a real moment: along its gradient
    assert bent in (pytest.approx(20.0), pytest.approx(80.0))


def test_a_joint_read_as_a_contact_says_so():
    """B10: a joint() between parts whose faces touch is read as their contact, which only bears; a load across it
    is a mechanism, whose fix named "or a joint()", already there."""
    class Bar(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(80 * mm, 10 * mm, 6 * mm)
            self.root_frame = Datum.frame(at=(-40 * mm, 0 * mm, 3 * mm), normal="-x")
            self.tip_frame = Datum.frame(at=(40 * mm, 0 * mm, 3 * mm), normal="+x")
            self.port("root", self.root_frame)
            self.port("tip", self.tip_frame)

    class Rig(Assembly):
        def build(self):
            self.beam = Extrusion("HFS5-2020", length=100 * mm)
            self.bar = Bar()
            joint(self.beam.top, self.bar.root)

        def checks(self):
            yield holds_ok(self.beam, self.bar, loads=Load(self.bar.tip, (0 * N, 1 * N, 0 * N), kind="short"),
                        supports=Support(self.beam.bottom, "fixed"))

    [c] = build(Rig(), SOLID).checks
    assert c.code == "structure-unsolved", c.message
    assert "Fix: the joint() between bar and beam is read as their contact (its faces touch)" in c.message
    assert "or a joint()" not in c.message


def test_a_square_stubs_l_over_d_does_not_depend_on_its_pose():
    """B9 (the fuzz profile's): a 60mm HFS6-3030 pushed 1N along its axis carries no moment, so L/d takes its depth
    for any bending, its diagonal (L/d 1.4: needs-fea), whether built flat or turned 0.75° in a parent; its
    principal axes are any, and read along them it warned in one pose only."""
    class Post(Assembly):
        def build(self):
            self.beam = Extrusion("HFS6-3030", length=60 * mm).at(0 * mm, 0 * mm, 0 * mm, axis="+x")

        def checks(self):
            yield holds_ok(self.beam, loads=Load(self.beam.top, (1 * N, 0 * N, 0 * N), kind="short"),
                        supports=Support(self.beam.bottom, "fixed"))

    class Room(Assembly):
        def build(self):
            self.post = Post().at(0 * mm, 0 * mm, 0 * mm, 0.75 * deg, axis="+x")

    [flat] = build(Post()).checks
    [turned] = build(Room()).checks
    assert flat.warns == turned.warns == "needs-fea", (flat.message, turned.message)
    assert "L/d 1.4, under 2" in flat.message, flat.message
