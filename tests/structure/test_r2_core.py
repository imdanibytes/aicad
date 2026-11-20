"""R2 fix C2 (fix-C-rereview I1, I2): the core under a printed part's walls never comes from a wrong OpenCascade offset.

A holed face is read loop by loop (`_loops_core`: its outline offset in, less each hole offset out), else eroded
by booleans (`_eroded`, R2 fix C3); never by the whole-face offset (`_core`), which C2 kept as the fallback with
guards against OCCT's wrong loops (a pinch, an invalid loop face, crossing loops, "done, no wires"; OCCT-053,
OCCT-057, OCCT-058) and which since R2 fix H1 (the final review's m12/m24) refuses to be asked of a holed face (its
holed-face guards were unreachable from `region` since C3, and asking it walked OCCT-059's crash in pytest's own
process). Each case below is checked against an independent truth: the analytic eroded outline less the analytic
grown holes, by booleans."""
import math
import subprocess
import sys

import numpy as np
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

from aicad.errors import AicadError
from aicad.structure.kernel import sections_solved as sections
from aicad.structure.kernel.sections_solved import _core, _loops_apart, _loops_core, _plausible, props, region

Z = np.array([0.0, 0.0, 1.0])


def circle(r, cx=0.0, cy=0.0, hole=False):
    edge = BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if hole else 1)), r)).Edge()
    return BRepBuilderAPI_MakeWire(edge).Wire()


def slot(cx, cy, length, r, hole=False):
    """An obround along x: its arcs' centres at cx ± length/2."""
    a, b = cx - length / 2, cx + length / 2
    p = [gp_Pnt(a, cy - r, 0), gp_Pnt(b, cy - r, 0), gp_Pnt(b + r, cy, 0), gp_Pnt(b, cy + r, 0), gp_Pnt(a, cy + r, 0),
         gp_Pnt(a - r, cy, 0)]
    w = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(p[0], p[1]).Edge(),
                                BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[1], p[2], p[3]).Value()).Edge(),
                                BRepBuilderAPI_MakeEdge(p[3], p[4]).Edge(),
                                BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(p[4], p[5], p[0]).Value()).Edge()).Wire()
    return TopoDS.Wire(w.Reversed()) if hole else w


def polygon(pts, hole=False):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in (pts[::-1] if hole else pts):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


def square(cx, cy, h, turn, hole=False):
    """A square of half-side `h` about (cx, cy), turned `turn` rad."""
    pts = [(cx + h * math.sqrt(2) * math.cos(turn + k * math.pi / 2),
            cy + h * math.sqrt(2) * math.sin(turn + k * math.pi / 2)) for k in range(4)]
    return polygon(pts, hole)


def face(outer, holes):
    made = BRepBuilderAPI_MakeFace(gp_Pln(), outer)
    for h in holes:
        made.Add(h)
    return made.Face()


def truth(eroded, grown) -> float:
    """The true core: the eroded outline less each grown hole (booleans on analytic loops)."""
    s = BRepBuilderAPI_MakeFace(gp_Pln(), eroded, True).Face()
    for g in grown:
        s = BRepAlgoAPI_Cut(s, BRepBuilderAPI_MakeFace(gp_Pln(), g, True).Face()).Shape()
    return props(s)[0]


def net(loops) -> float:
    return sum(s * a for a, _, _, s in loops)


def core_of(sec) -> float:
    """A region's core area, read back from its effective area at φ 0.5."""
    return (sec.area - sec.area_eff) / 0.5


# OCCT-057 (a): a disc r20, an obround slot (12 long, r5.1) at (-0.5, -5.2), walls 3.5: OCCT's ONE valid loop of
# 438.75mm² where the core is 418.69 (+4.8%, too stiff)
CASE_A = (lambda: face(circle(20), [slot(-0.5, -5.2, 12, 5.1, hole=True)]), 3.5,
          lambda: truth(circle(16.5), [slot(-0.5, -5.2, 12, 8.6)]))
# OCCT-057 (b): a disc r20, holes r5 at (0, -13.5) and r2 at (13.5, 2.5), walls 2: three valid loops, the big hole's
# grown loop poking out of the outline's (131.8 of its 153.9mm² inside), net 813.67 where the core is 835.84 (-2.7%)
CASE_B = (lambda: face(circle(20), [circle(5, 0, -13.5, hole=True), circle(2, 13.5, 2.5, hole=True)]), 2.0,
          lambda: truth(circle(18), [circle(7, 0, -13.5), circle(4, 13.5, 2.5)]))
# OCCT-058 (c): a disc r20, a square hole of half-side 7 at (6, 0) turned 1.5rad, walls 5.7: done, no wires (read
# as "the walls fill it"), where 183.10mm² of core remain
CASE_C = (lambda: face(circle(20), [square(6, 0, 7, 1.5, hole=True)]), 5.7,
          lambda: truth(circle(14.3), [square(6, 0, 12.7, 1.5)]))


@pytest.mark.parametrize("case", [CASE_A, CASE_B, CASE_C], ids=["a-one-valid-wrong-loop", "b-crossing-loops",
                                                                 "c-done-no-wires"])
def test_a_wrong_whole_face_offset_is_refused_and_the_core_read_loop_by_loop(case):
    """fix-C-rereview I1: `_core` took each of these (a +4.8%, b -2.7%, c -100%); the region reads the true core loop
    by loop (R2 fix H1: `_core` is no longer asked of a holed face, OCCT-059)."""
    make, t, true = case
    f, expected = make(), true()
    with pytest.raises(ValueError, match="hole-free"):
        _core(f, t)
    sec = region(f, Z, walls_t=t, phi=0.5)
    assert sec.core == "loops"
    assert core_of(sec) == pytest.approx(expected, rel=1e-4)


def test_occts_raw_loops_are_what_the_guard_refuses():
    """The same three, read from OCCT's own result: (a) one valid loop off the exact offset area, so `_plausible`
    refuses it (the old 0.03·t·P + t² band took it); (b) loops crossing each other, so `_loops_apart` refuses them,
    though their net is the exact offset area; (c) no wires."""
    f, t, _ = CASE_A
    a = f()
    made = BRepOffsetAPI_MakeOffset(a, GeomAbs_Intersection)
    made.Perform(-t)
    [wire] = sections._wires(made.Shape())
    loop = props(BRepBuilderAPI_MakeFace(wire, True).Face())
    assert loop[0] == pytest.approx(438.75, abs=0.05)
    assert not _plausible(a, t, [(*loop, 1.0)])
    f, t, _ = CASE_B
    b = f()
    made = BRepOffsetAPI_MakeOffset(b, GeomAbs_Intersection)
    made.Perform(-t)
    wires = sections._wires(made.Shape())
    assert len(wires) == 3 and not _loops_apart(wires)
    areas = sorted((props(BRepBuilderAPI_MakeFace(w, True).Face())[0] for w in wires), reverse=True)
    assert areas[0] - areas[1] - areas[2] == pytest.approx(sections._offset_area(b, t), abs=1e-3)  # the formula's
    f, t, _ = CASE_C
    made = BRepOffsetAPI_MakeOffset(f(), GeomAbs_Intersection)
    made.Perform(-t)
    assert made.IsDone() and not sections._wires(made.Shape())


def test_a_holed_faces_core_agrees_with_the_exact_offset_area_to_its_numerics():
    """The whole-face offset is taken only with no pinch, where the exact offset area (A − t·P + t²·C) is exact: so
    its loops must agree with it within `EXACT` of the face's area (1e-3), not batch C's 0.03·t·P + t² (7.3mm² on
    this plate, which took a loop 4mm² off)."""
    f = face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [circle(5, 4, 2, hole=True)])
    loops = _loops_core(f, 1.0)
    assert _plausible(f, 1.0, loops)
    area, c, S, sign = loops[0]
    assert not _plausible(f, 1.0, [(area + 4.0, c, S, sign)] + loops[1:])
    assert sections.EXACT * props(f)[0] < 4.0 < 0.03 * 1.0 * (180 + 10 * math.pi) + 1.0


def test_a_holed_face_is_read_loop_by_loop_first():
    """The loops are the first reading (R2 fix C2: faster, 0.5 to 1.4ms against 1.0 to 2.4ms, and never the
    whole-face offset OCCT-059 crashes on; R2 fix C3: not "never wrong", as C2 said: past an outline's neck OCCT's
    loop offsets were, OCCT-061, so a loop is offset only short of its necks): a holed face reads "loops"; a
    hole-free face still "offset"."""
    holed = face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [circle(5, 4, 2, hole=True)])
    assert region(holed, Z, walls_t=1.2, phi=0.5).core == "loops"
    plain = face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [])
    assert region(plain, Z, walls_t=1.2, phi=0.5).core == "offset"


CRASH = """
import sys
sys.path.insert(0, {root!r})
from aicad.worker import quiet_fatal_signals
quiet_fatal_signals()
import numpy as np
from tests.structure.test_r2_core import circle, face, slot
from aicad.structure.kernel.sections_solved import region
f = face(circle(20), [slot(4, 12, 12, 1, hole=True), circle(5, 10, -5, hole=True)])
print("calling region", flush=True)
sec = region(f, np.array((0.0, 0.0, 1.0)), walls_t=1.0, phi=0.5)
print("read", sec.core, flush=True)
"""


def test_the_face_whose_whole_offset_segfaults_is_read_loop_by_loop():
    """OCCT-059: `MakeOffset(GeomAbs_Intersection).Perform` dies with SIGSEGV on this valid disc (a slot and a round
    hole, nowhere near a pinch, at any wall). Read loop by loop first, the region never asks OCCT for it (in a
    subprocess: were it asked, pytest would die)."""
    from pathlib import Path

    root = str(Path(__file__).parents[2])
    proc = subprocess.run([sys.executable, "-c", CRASH.format(root=root)], capture_output=True, text=True,
                          timeout=120, cwd=root)
    assert proc.returncode == 0, (proc.returncode, proc.stdout[-500:], proc.stderr[-1500:])
    assert proc.stdout.strip().splitlines()[-1] == "read loops"


DUMBBELL = [(-20, -8), (-6, -8), (-6, -1), (6, -1), (6, -8), (20, -8), (20, 8), (6, 8), (6, 1), (-6, 1), (-6, 8),
            (-20, 8)]  # OCCT-036's: two 14 x 16 lobes joined by a 2mm neck


def test_an_outline_occt_will_not_mitre_takes_its_round_cornered_offset():
    """OCCT-036: the dumbbell's mitred offset is never done, so with a hole in a lobe its core fell to the equivalent
    rectangle's (meaningless for a holed face). Its loop alone takes `GeomAbs_Arc`'s offset, OCCT-036's own handling:
    the eight convex corners stay mitred (+t² each), the four reflex corners at the neck round (−π/4·t² each)."""
    f = face(polygon(DUMBBELL), [circle(3, -13, 0, hole=True)])
    t = 0.4
    exact = (472 - math.pi * 9) - t * (140 + 6 * math.pi) + t * t * (8 - math.pi - math.pi)
    sec = region(f, Z, walls_t=t, phi=0.5)
    assert sec.core == "loops"
    assert core_of(sec) == pytest.approx(exact, rel=1e-6)


SMALL_DB = (1.0, 9.0, 10.0, 6.0)  # g, L, H, n: the fuzz profile's dumbbell, its lobes' inner sides (H − n)/2 = 2 long
SMALL_HOLE = ("circle", 1.0, 0.0, -6.05, 0.0)  # and its r1 hole


def _db_truths(db, hole, t):
    from tests.structure.test_fuzz_r2_members import _necked_truth

    return _necked_truth(*db, (hole,), t)  # [mitred] at and past (H − n)/2 = t; [mitred, round-cornered] short of it


@pytest.mark.parametrize("t", [2.0 * (1 - 1e-9), 2.0, 2.0 * (1 + 1e-9), 2.01, 2.1, 1.99, 1.9])
def test_a_round_cornered_offset_far_from_the_mitred_core_is_never_taken(t):
    """R2 fix H3 (fix-H1-report concern 1): OCCT will not mitre this dumbbell (OCCT-036) and its round-cornered offset
    was taken at walls of 2, where its lobes' inner sides are 2 long: +7.3% over the mitred core (50.48 against
    47.05), and +7.8% at 2.1. Its round corners eat those sides from t = 2 on, where the mitre keeps them
    (`_eaten`), and short of it they leave 6% to 7% more core than the mitre (`_rounding`, over `ROUNDED`): the face
    is eroded, mitred, at and around the boundary."""
    from tests.structure.test_fuzz_r2_members import _dumbbell, _hole_loop

    f = face(polygon(_dumbbell(*SMALL_DB)), [_hole_loop(SMALL_HOLE, hole=True)])
    sec = region(f, Z, walls_t=t, phi=0.5)
    assert sec.core == "erosion"
    assert core_of(sec) == pytest.approx(_db_truths(SMALL_DB, SMALL_HOLE, t)[0], rel=1e-6)


def test_a_round_cornered_offset_near_the_mitred_core_is_still_taken():
    """R2 fix H3: the same dumbbell at walls of 1 keeps its round-cornered offset (0.74% over the mitred core, under
    `ROUNDED`), the round-cornered truth exactly."""
    from tests.structure.test_fuzz_r2_members import _dumbbell, _hole_loop

    f = face(polygon(_dumbbell(*SMALL_DB)), [_hole_loop(SMALL_HOLE, hole=True)])
    sec = region(f, Z, walls_t=1.0, phi=0.5)
    mitred, rounded = _db_truths(SMALL_DB, SMALL_HOLE, 1.0)
    assert sec.core == "loops" and core_of(sec) == pytest.approx(rounded, rel=1e-6)
    assert (rounded - mitred) / mitred == pytest.approx(0.0074, abs=1e-4)


def test_an_edge_the_round_corners_eat_and_the_mitre_keeps_is_found():
    """R2 fix H3: `_eaten` and `_rounding` on the dumbbell's outline: under round corners the lobes' inner sides
    (2 long, a convex corner at one end and the neck's reflex one at the other) are eaten from walls of 2 on (to
    rounding), never under the mitre (+t at the reflex end, −t at the convex end); the four reflex corners leave
    (4 − π)t² more core rounded than mitred."""
    from OCP.GeomAbs import GeomAbs_Arc

    from aicad.structure.kernel.sections_solved import _eaten, _rounding, _turning
    from tests.structure.test_fuzz_r2_members import _dumbbell

    _, pieces = _turning(polygon(_dumbbell(*SMALL_DB)), Z)
    for t in (2.0 * (1 - 1e-9), 2.0, 2.0 * (1 + 1e-9), 2.1, 4.0):
        assert _eaten(pieces, t, GeomAbs_Arc) and not _eaten(pieces, t, GeomAbs_Intersection)
    for t in (0.5, 1.0, 1.99):
        assert not _eaten(pieces, t, GeomAbs_Arc) and not _eaten(pieces, t, GeomAbs_Intersection)
    for t in (0.5, 2.0):
        assert _rounding(pieces, t) == pytest.approx((4 - math.pi) * t * t, rel=1e-9)
    assert _rounding(pieces, -1.0) == pytest.approx(
        8 * (1 - math.pi / 4), rel=1e-9)  # grown, the eight convex corners round instead
    # a square hole grown by 1: its four convex corners round, none of its sides is eaten
    _, sq = _turning(polygon([(0, 0), (4, 0), (4, 4), (0, 4)], hole=True), Z)
    assert not _eaten(sq, -1.0, GeomAbs_Arc) and _rounding(sq, -1.0) == pytest.approx(4 - math.pi, rel=1e-9)


@pytest.mark.parametrize("t, how", [(2.0, "erosion"), (2.1, "erosion"), (1.9, "loops")])
def test_a_big_dumbbells_round_cornered_offset_is_refused_where_it_eats_an_edge(monkeypatch, t, how):
    """R2 fix H3: a big dumbbell (lobes 30 x 34, inner sides 2 long) whose mitred offset OCCT is made to refuse
    (OCCT-036's case): its round corners leave only 0.2% more core than the mitre, under `ROUNDED`, but from walls of
    2 they eat the lobes' inner sides, where `_loop_area`'s exact area no longer holds and the mitre keeps them: eroded,
    mitred; short of it the round-cornered offset is taken, its truth exactly."""
    from tests.structure.test_fuzz_r2_members import _dumbbell, _hole_loop

    real = sections._offset
    monkeypatch.setattr(sections, "_offset", lambda f, d, join=GeomAbs_Intersection: (
        None if join == GeomAbs_Intersection else real(f, d, join)))
    db, hole = (1.0, 30.0, 34.0, 30.0), ("circle", 1.0, 0.0, -16.0, 0.0)
    f = face(polygon(_dumbbell(*db)), [_hole_loop(hole, hole=True)])
    sec = region(f, Z, walls_t=t, phi=0.5)
    truths = _db_truths(db, hole, t)
    assert sec.core == how
    assert core_of(sec) == pytest.approx(truths[0] if how == "erosion" else truths[1], rel=1e-6)


def test_walls_past_a_round_outlines_radius_leave_no_core():
    """A disc r20 with an off-centre hole under walls of 21: OCCT offsets the outline with neither join (OCCT-055);
    the walls fill it, exactly, so the core is empty (the effective section the whole face), not a refusal."""
    f = face(circle(20), [circle(4, 5, 0, hole=True)])
    assert _loops_core(f, 21.0) == []
    sec = region(f, Z, walls_t=21.0, phi=0.5)
    assert sec.area_eff == pytest.approx(sec.area)


def test_a_holed_face_no_reading_can_take_is_refused_naming_the_part_and_the_fix(monkeypatch):
    """With neither the loops nor the whole face read, a holed face's core was its equivalent rectangle's, which
    means nothing for a hollow section (OCCT-048's entry): refused, `feature-failed`, naming the part, its line, the
    section and a fix that works: the profile's infill at its most, 1 (R2 fix C3, fix-C2-rereview I2: `infill = 100`
    is refused by the profile, which takes over 0 and at most 1)."""
    f = face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [circle(5, 4, 2, hole=True)])
    monkeypatch.setattr(sections, "_loops_core", lambda face, t: None)
    monkeypatch.setattr(sections, "_core", lambda face, t: None)
    monkeypatch.setattr(sections, "_eroded", lambda face, t: None)
    with pytest.raises(AicadError) as err:
        region(f, Z, walls_t=1.2, phi=0.5, name="frame.bracket", source="parts/frame.py:12")
    assert err.value.code == "feature-failed" and err.value.path == "frame.bracket"
    assert err.value.source == "parts/frame.py:12"
    message = err.value.message
    assert "1.2mm walls" in message and "OCCT-036" in message
    assert message.endswith("[fdm] infill = 1") and "infill = 100" not in message


def test_the_refusals_fix_is_one_the_profile_takes_and_reads_the_section_solid():
    """fix-C2-rereview I2: the fix the refusal names works: the profile takes `infill = 1` (it refused 100), its core
    is as stiff as its walls (φ 1), and a region at φ 1 reads no core at all, so the refusal cannot recur."""
    from aicad.kits.fdm.fdm_settings import _bad_infill
    from aicad.structure.data import core_stiffness

    assert _bad_infill(1) is None and _bad_infill(100) is not None
    assert core_stiffness(1).value == 1.0
    f = face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [circle(5, 4, 2, hole=True)])
    sec = region(f, Z, walls_t=1.2, phi=core_stiffness(1).value)
    assert sec.core == "" and sec.area_eff == pytest.approx(sec.area)


# --- R2 fix C3 (fix-C2-rereview C1, I1) --------------------------------------------------------------------------

BAR = """
import sys
sys.path.insert(0, {root!r})
from aicad.worker import quiet_fatal_signals
quiet_fatal_signals()
from aicad import Box, Holes, Part, build, mm
from aicad.structure.kernel.sections_solved import slice_regions
for d, side in {cases!r}:
    class Bar(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, 50 * mm)
            self.bore = Holes(d * mm).through(getattr(self.body, side))
    built = build(Bar())
    assert built.ok, built
    print("slicing", d, side, flush=True)
    [s] = slice_regions(built.built.shape, (0, 0, 1), 25.0, 1.2, 0.563, "bar")
    print("read", d, side, s.core, repr(s.area), repr(s.area_eff), flush=True)
"""


def test_a_printed_bar_with_a_small_bore_builds_and_reads_its_core():
    """fix-C2-rereview C1: a printed 20 x 20 x 50 bar with a Ø2 hole drilled through from its top, sliced as a member
    is (walls 1.2, φ 0.563, `kernel/members.py`'s call), died with SIGSEGV: the bore's loop, laid reversed (OCCT-056),
    was laid again on its plane turned over, where OpenCascade segfaults on any circle of r ≤ 1 (OCCT-060). A round
    loop is now offset exactly (`_disc`), never by OpenCascade: every bore from Ø0.6 to Ø2, from either end, reads
    the exact core, the 17.6mm square less the bore grown by the walls (in a subprocess: were it to crash, pytest
    would not die)."""
    from pathlib import Path

    root = str(Path(__file__).parents[2])
    cases = [(2.0, "top"), (2.0, "bottom"), (1.5, "top"), (1.0, "top"), (0.6, "bottom")]
    proc = subprocess.run([sys.executable, "-c", BAR.format(root=root, cases=cases)], capture_output=True, text=True,
                          timeout=300, cwd=root)
    assert proc.returncode == 0, (proc.returncode, proc.stdout[-800:], proc.stderr[-1500:])
    reads = [line.split() for line in proc.stdout.splitlines() if line.startswith("read ")]
    assert len(reads) == len(cases)
    for (d, side), (_, d_, side_, how, area, area_eff) in zip(cases, reads):
        core = 17.6 ** 2 - math.pi * (d / 2 + 1.2) ** 2
        assert (float(d_), side_, how) == (d, side, "loops")
        assert float(area) == pytest.approx(400 - math.pi * d * d / 4, rel=1e-6)
        assert float(area_eff) == pytest.approx(float(area) - (1 - 0.563) * core, rel=1e-6)


def test_a_round_loop_is_offset_exactly_never_by_opencascade(monkeypatch):
    """C1's fix: a disc's outline and every round hole are offset analytically (a circle grown or shrunk by t is the
    circle r ± t), so `_offset` never sees one (OCCT-056, OCCT-060); an r0.5 hole in a plate, an r1 one, a disc with
    a square hole and a disc with an r0.3 hole each read their exact core."""
    seen = []
    real = sections._offset

    def spy(f, t, join=sections.GeomAbs_Intersection):
        seen.append([sections._circle(w) for w in sections._wires(f)])
        return real(f, t, join)

    monkeypatch.setattr(sections, "_offset", spy)
    plate = polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)])
    t = 1.2
    for f, exact in ((face(plate, [circle(0.5, 4, 2, hole=True)]), 57.6 * 27.6 - math.pi * 1.7 ** 2),
                     (face(polygon([(-30, -15), (30, -15), (30, 15), (-30, 15)]), [circle(1.0, -20, 9, hole=True)]),
                      57.6 * 27.6 - math.pi * 2.2 ** 2),
                     (face(circle(20), [square(3, 2, 2, 0.0, hole=True)]), math.pi * 18.8 ** 2 - 6.4 ** 2),
                     (face(circle(20), [circle(0.3, 5, 5, hole=True)]), math.pi * (18.8 ** 2 - 1.5 ** 2))):
        sec = region(f, Z, walls_t=t, phi=0.5)
        assert sec.core == "loops" and core_of(sec) == pytest.approx(exact, rel=1e-6)
    assert seen and all(c is None for loops in seen for c in loops)  # the plates' and the square's loops only


def _dumbbell_truth(t: float, holes=((3.0, -13.0, 0.0),)) -> float:
    """DUMBBELL past its neck (t ≥ 1): its two 14 x 16 lobes each shrunk to (14 − 2t) x (16 − 2t) (the mitred
    offset's corners at the neck fall outside them), less each round hole (r, cx, cy) grown to r + t inside a lobe."""
    return 2 * (14 - 2 * t) * (16 - 2 * t) - sum(math.pi * (r + t) ** 2 for r, _, _ in holes)


@pytest.mark.parametrize("t", [1.2, 1.6, 1.9])
def test_a_necked_outline_is_read_by_its_erosion_past_the_neck(t):
    """fix-C2-rereview I1: past the dumbbell's 2mm neck, `_loop_offset` laid its outline turned over, where OCCT's
    mitred offset is done with ONE self-crossing loop (OCCT-061), and took it: −19.8% at t 2 with an r3 hole. A loop
    is now offset only short of its necks (`_necked`), so the loops refuse it and the face is eroded by booleans
    (`_eroded`): the two lobes less the grown hole, exact."""
    f = face(polygon(DUMBBELL), [circle(3, -13, 0, hole=True)])
    assert _loops_core(f, t) is None
    sec = region(f, Z, walls_t=t, phi=0.5)
    assert sec.core == "erosion"
    assert core_of(sec) == pytest.approx(_dumbbell_truth(t), rel=1e-6)


def test_a_hole_free_dumbbell_is_eroded_never_read_as_its_rectangle():
    """fix-C2-rereview Minor 4: a hole-free face OCCT will not offset (OCCT-036's dumbbell) fell to its equivalent
    rectangle's core (+2% to +11% stiff at walls 0.2 to 0.9 in the re-review's sweep, far more past them); it is
    eroded now: past its neck, the two lobes exactly; short of it, the mitred dumbbell (lobes and neck inset by t, its
    four reflex corners mitred)."""
    f = face(polygon(DUMBBELL), [])
    sec = region(f, Z, walls_t=1.6, phi=0.5)
    assert sec.core == "erosion" and core_of(sec) == pytest.approx(2 * 10.8 * 12.8, rel=1e-6)
    sec = region(f, Z, walls_t=0.4, phi=0.5)
    inset = 2 * 13.2 * 15.2 + (12 + 0.8) * (2 - 0.8)  # the lobes inset by t; the neck 1.2 wide, 0.4 into each lobe
    assert sec.core == "erosion" and core_of(sec) == pytest.approx(inset, rel=1e-6)


def test_a_loop_necks_where_its_offset_eats_a_gap_narrower_than_twice_the_walls():
    """`_necked`: DUMBBELL's 2mm neck at walls of 1 and over (not 0.9); a 1mm-wide slot hole grown by 1.2 never (the
    gap between its sides is the hole, not material); a C-shaped hole whose arms close to 1mm across material, grown
    by 0.6; a rounded plate whose r0.5 corners collapse under walls of 1.2 shrinking (not growing)."""
    from aicad.structure.kernel.sections_solved import _necked

    db = polygon(DUMBBELL)
    assert not _necked(db, 0.9, False, Z) and _necked(db, 1.05, False, Z) and _necked(db, 1.6, False, Z)
    assert not _necked(slot(0, 0, 10, 0.5, hole=True), 1.2, True, Z)
    c_hole = polygon([(0, 0), (10, 0), (10, 2), (2, 2), (2, 8), (10, 8), (10, 10), (0, 10)], hole=True)
    assert not _necked(c_hole, 0.6, True, Z)  # the material in its mouth is 6mm across
    tongue = polygon([(0, 0), (10, 0), (10, 4.5), (2, 4.5), (2, 5.5), (10, 5.5), (10, 10), (0, 10)], hole=True)
    assert _necked(tongue, 0.6, True, Z)  # the material in its mouth is 1mm across: grown by 0.6 it is eaten
    plate = _rounded(30, 20, 0.5)
    assert _necked(plate, 1.2, False, Z) and not _necked(plate, 1.2, True, Z) and not _necked(plate, 0.4, False, Z)


def _rounded(w, h, r):
    """A w x h rectangle about the origin with corners rounded to `r`."""
    x, y = w / 2, h / 2
    k = r * (1 - 1 / math.sqrt(2))
    p = [(-x + r, -y), (x - r, -y), (x - k, -y + k), (x, -y + r), (x, y - r), (x - k, y - k), (x - r, y), (-x + r, y),
         (-x + k, y - k), (-x, y - r), (-x, -y + r), (-x + k, -y + k)]
    g = [gp_Pnt(a, b, 0) for a, b in p]
    made = BRepBuilderAPI_MakeWire()
    for k in range(0, 12, 3):
        made.Add(BRepBuilderAPI_MakeEdge(g[k], g[k + 1]).Edge())
        made.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(g[k + 1], g[k + 2], g[(k + 3) % 12]).Value()).Edge())
    return made.Wire()


def test_a_core_that_comes_within_the_walls_or_loses_a_piece_is_refused():
    """`_core_ok`, the check every reading's pieces pass: the face itself (a cutter dropped: its hole's loop inside
    the pieces) and the eroded dumbbell less one lobe (a piece dropped: under the least core the walls can leave,
    A − t·P − t²·Σ, 237.76 here) are refused; the true pieces pass."""
    from aicad.structure.kernel.sections_solved import _core_ok, _least_core

    f = face(polygon(DUMBBELL), [circle(3, -13, 0, hole=True)])
    t = 1.6
    assert _least_core(face(polygon(DUMBBELL), []), t) == pytest.approx(472 - t * 140 - 4 * t * t)
    pieces = sections.faces_of(BRepAlgoAPI_Cut(BRepBuilderAPI_MakeFace(polygon([(-18.4, -6.4), (-7.6, -6.4),
                                                                                   (-7.6, 6.4), (-18.4, 6.4)]),
                                                                          True).Face(),
                                               BRepBuilderAPI_MakeFace(circle(4.6, -13, 0), True).Face()).Shape())
    pieces.append(BRepBuilderAPI_MakeFace(polygon([(7.6, -6.4), (18.4, -6.4), (18.4, 6.4), (7.6, 6.4)]), True).Face())
    assert _core_ok(f, t, pieces)
    assert not _core_ok(f, t, [f])
    assert not _core_ok(f, t, pieces[:-1])


def test_a_members_refusal_is_at_its_parts_line(monkeypatch):
    """fix-C2-rereview I2 (and Minor 3): the refusal had no source line; a member's slices now carry its part's
    (`source_of`, the line `kernel/members.py` passes), so a printed member no reading takes is refused there."""
    from aicad import Box, Holes, Part, build, mm
    from aicad.core.part import source_of
    from aicad.kernel.members import build_member
    from aicad.structure.frame import BeamFrame

    class Plate(Part):
        process = "fdm"

        def build(self):
            self.body = Box(60 * mm, 30 * mm, 40 * mm)
            self.bore = Holes(10 * mm).through(self.body.top)

    built = build(Plate()).built
    for name in ("_loops_core", "_core", "_eroded"):
        monkeypatch.setattr(sections, name, lambda face, t: None)
    with pytest.raises(AicadError) as err:
        build_member(BeamFrame(), built, 1500.0, [(0, 0, 0), (0, 0, 40)], walls_t=1.2, phi=0.563)
    assert err.value.code == "feature-failed" and err.value.source == source_of(built.part)
    assert err.value.source.startswith(__file__)


def test_an_ellipses_core_is_eroded_on_arcs_and_never_refused_where_its_walls_fill_it():
    """`_eroded` on a curve neither a line nor an arc (an ellipse 12 x 5 with an r1.5 hole at (4, 0)): the curve as
    64 three-point arcs (`_arcs`), 23.561mm² at walls of 3 (shapely's buffer of the same ellipse: 23.561; its 64
    chords read 23.465, and 512 took 27s); at walls of 5.2 to 6, past its half-width, the one boolean with every
    cutter left a piece where they overlap, which `_core_ok` refuses, so the next boolean reads it: empty."""
    from OCP.gp import gp_Elips

    ellipse = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Elips(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 12,
                                                                       5)).Edge()).Wire()
    f = face(ellipse, [circle(1.5, 4, 0, hole=True)])
    sec = region(f, Z, walls_t=3.0, phi=0.5)
    assert sec.core == "erosion" and core_of(sec) == pytest.approx(23.561, abs=2e-3)
    for t in (5.2, 5.5, 6.0):
        sec = region(f, Z, walls_t=t, phi=0.5)
        assert sec.core == "erosion" and sec.area_eff == pytest.approx(sec.area)


# --- R2 fix H1 (the final review's I6, m23) ------------------------------------------------------------------------

def ellipse(a, b, cx=0.0, cy=0.0, turn=0.0, hole=False, flipped=False):
    """A one-edge ellipse of semi-axes a ≥ b about (cx, cy), its major axis turned `turn` rad; clockwise as a hole,
    either sense of its making: its anticlockwise wire reversed (OCCT-062's), or `flipped`, its curve laid about -z."""
    from OCP.gp import gp_Elips

    down = hole and flipped
    ax = gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, -1 if down else 1), gp_Dir(math.cos(turn), math.sin(turn), 0))
    w = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Elips(ax, a, b)).Edge()).Wire()
    return TopoDS.Wire(w.Reversed()) if hole and not down else w


def grown_ellipse(a, b, cx, cy, turn, t, n=2000):
    """The ellipse grown by t (its offset curve, convex), as a polygon of `n` points: the truth's grown hole."""
    th = np.linspace(0.0, 2 * math.pi, n, endpoint=False)
    x, y = a * np.cos(th), b * np.sin(th)
    nx, ny = b * np.cos(th), a * np.sin(th)
    k = np.hypot(nx, ny)
    x, y = x + t * nx / k, y + t * ny / k
    c, s = math.cos(turn), math.sin(turn)
    return polygon([(cx + c * u - s * v, cy + s * u + c * v) for u, v in zip(x, y)])


# the C3 deep-dive's face (`c3rev-13273/rev/min364.py`): a rectangle less a small one-edge ellipse
RECT_X, RECT_Y = 9.825816551900282, 7.818908221146451
ELLIPSE = (0.4943541779997582, 0.4404524112915817, 1.7504858144947306, -2.264521343736785,
           math.atan2(0.9905879273591666, -0.13687789511192316))

ELLIPSE_CRASH = """
import sys
sys.path.insert(0, {root!r})
from aicad.worker import quiet_fatal_signals
quiet_fatal_signals()
import numpy as np
from tests.structure.test_r2_core import ELLIPSE, RECT_X, RECT_Y, ellipse, face, polygon
from aicad.structure.kernel.sections_solved import region
for t, flipped in {cases!r}:
    X, Y = RECT_X, RECT_Y
    f = face(polygon([(-X, -Y), (X, -Y), (X, Y), (-X, Y)]), [ellipse(*ELLIPSE, hole=True, flipped=flipped)])
    print("calling region", t, flipped, flush=True)
    sec = region(f, np.array((0.0, 0.0, 1.0)), walls_t=t, phi=0.5)
    print("read", t, flipped, sec.core, repr(sec.area), repr(sec.area_eff), flush=True)
"""


def test_a_small_ellipse_hole_is_eroded_never_cut_by_its_grown_offset():
    """I6 (OCCT-062): a rectangle less a one-edge ellipse of semi-major 0.49, walls 2.5 to 2.7 (more than the
    ellipse's size): `_loop_offset` grew the hole with `MakeOffset` (a valid face) and `BRepAlgoAPI_Cut` with it
    segfaulted (t 2.6) or never returned (2.6327, 2.7). A one-edge loop that is no circle now goes to the
    erosion (booleans on arcs, no offset): every wall reads the true core, the rectangle shrunk by t less the
    ellipse grown by t, the hole made either way (its wire reversed, or its curve about -z; in a subprocess: were it
    to crash or hang, pytest would not)."""
    from pathlib import Path

    root = str(Path(__file__).parents[2])
    cases = [(t, flipped) for t in (2.5, 2.6, 2.6327, 2.7) for flipped in (False, True)]
    proc = subprocess.run([sys.executable, "-c", ELLIPSE_CRASH.format(root=root, cases=cases)], capture_output=True,
                          text=True, timeout=240, cwd=root)
    assert proc.returncode == 0, (proc.returncode, proc.stdout[-800:], proc.stderr[-1500:])
    reads = [line.split() for line in proc.stdout.splitlines() if line.startswith("read ")]
    assert len(reads) == len(cases), proc.stdout[-800:]
    a, b, cx, cy, turn = ELLIPSE
    for (t, _), (_, _, _, how, area, area_eff) in zip(cases, reads):
        inner = polygon([(-RECT_X + t, -RECT_Y + t), (RECT_X - t, -RECT_Y + t), (RECT_X - t, RECT_Y - t),
                         (-RECT_X + t, RECT_Y - t)])
        true = truth(inner, [grown_ellipse(a, b, cx, cy, turn, t)])
        assert how == "erosion", (t, how)
        assert (float(area) - float(area_eff)) / 0.5 == pytest.approx(true, rel=1e-4), (t, true)


def test_loop_offset_offsets_a_one_edge_circle_exactly_itself(monkeypatch):
    """m23: `_loop_offset` sends a one-edge circle to `_disc` itself (only its caller did): OpenCascade segfaults on
    ANY inward offset of a one-edge circle of r ≤ 1, on its own plane too (OCCT-060), so no caller may hand one to
    `MakeOffset`. Grown, shrunk, and shrunk away, never offset by OpenCascade."""
    def never(*args):
        raise AssertionError("a circle offset by OpenCascade")

    monkeypatch.setattr(sections, "_offset", never)
    for r, t, grow, expected in ((1.0, 0.3, False, math.pi * 0.49), (0.5, 0.1, True, math.pi * 0.36),
                                 (1.0, 1.0, False, None), (0.5, 0.7, False, None)):
        got = sections._loop_offset(circle(r), t, grow, Z)
        if expected is None:
            assert got == []
        else:
            [f] = got
            assert props(f)[0] == pytest.approx(expected, rel=1e-9)


def test_loop_offset_sends_an_ellipse_to_the_erosion(monkeypatch):
    """I6: a one-edge loop that is no circle is never offset (OCCT-062): None, so the face erodes."""
    def never(*args):
        raise AssertionError("an ellipse offset by OpenCascade")

    monkeypatch.setattr(sections, "_offset", never)
    for hole, flipped in ((True, False), (True, True), (False, False)):
        assert sections._loop_offset(ellipse(0.5, 0.4, hole=hole, flipped=flipped), 2.6, hole, Z) is None


def halved_ellipse(a, b, cx=0.0, cy=0.0, turn=0.0):
    """The ellipse as two edges (each half), clockwise: a curved loop of more than one edge, so offset, not eroded."""
    from OCP.gp import gp_Elips

    ax = gp_Ax2(gp_Pnt(cx, cy, 0), gp_Dir(0, 0, 1), gp_Dir(math.cos(turn), math.sin(turn), 0))
    e = gp_Elips(ax, a, b)
    w = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(e, 0.0, math.pi).Edge(),
                                BRepBuilderAPI_MakeEdge(e, math.pi, 2 * math.pi).Edge()).Wire()
    return TopoDS.Wire(w.Reversed())


HALVED = ELLIPSE_CRASH.replace("[ellipse(*ELLIPSE, hole=True, flipped=flipped)]", "[halved_ellipse(*ELLIPSE)]").replace(
    "ellipse, face, polygon", "ellipse, face, halved_ellipse, polygon")


def test_a_curved_loops_offset_is_cut_nurbs_converted():
    """I6 (OCCT-062): a curved hole of two edges (the same ellipse in halves) is still read loop by loop, its grown
    loop NURBS-converted before the cut (OCCT-062's cut takes the converted face); sending every curved loop to the
    erosion refused a modelled thread's slices that the loops read (tests/structure/test_holds.py's Threaded). Walls
    2.5 to 2.7, in a subprocess: the true core, read "loops"."""
    from pathlib import Path

    root = str(Path(__file__).parents[2])
    cases = [(t, False) for t in (0.3, 2.5, 2.6, 2.7)]
    proc = subprocess.run([sys.executable, "-c", HALVED.format(root=root, cases=cases)], capture_output=True,
                          text=True, timeout=240, cwd=root)
    assert proc.returncode == 0, (proc.returncode, proc.stdout[-800:], proc.stderr[-1500:])
    reads = [line.split() for line in proc.stdout.splitlines() if line.startswith("read ")]
    assert len(reads) == len(cases), proc.stdout[-800:]
    a, b, cx, cy, turn = ELLIPSE
    for (t, _), (_, _, _, how, area, area_eff) in zip(cases, reads):
        inner = polygon([(-RECT_X + t, -RECT_Y + t), (RECT_X - t, -RECT_Y + t), (RECT_X - t, RECT_Y - t),
                         (-RECT_X + t, RECT_Y - t)])
        true = truth(inner, [grown_ellipse(a, b, cx, cy, turn, t)])
        assert how in ("loops", "erosion"), (t, how)
        assert (float(area) - float(area_eff)) / 0.5 == pytest.approx(true, rel=1e-4), (t, how, true)
    assert reads[0][3] == "loops"  # walls short of anything collapsing: offset, NURBS-converted


def test_a_curved_loops_offset_is_nurbs_converted():
    from OCP.BRepAdaptor import BRepAdaptor_Curve

    [f] = sections._loop_offset(halved_ellipse(2.0, 1.0), 0.3, True, Z)
    assert {str(BRepAdaptor_Curve(e).GetType()).rsplit(".", 1)[-1] for e in sections.edges_of(f)} == \
        {"GeomAbs_BSplineCurve"}
    assert props(f)[0] == pytest.approx(math.pi * 2 + 0.3 * 9.688448220547675 + math.pi * 0.09, rel=1e-4)
