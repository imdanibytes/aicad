"""`WrenchFlats` (spec 2026-10-28 hardware-fits §4, the valve's finding 14): two or six flats across a round by their
width across flats (ISO 272's, or a size ISO 3318 makes a spanner for), along a length, on the placement's axis; a
width across flats not under the diameter, or one leaving flats a spanner bears only on the corners of, refused with
the sizes that fit; the turning lint accepting the flats by itself; the drawing's `AF` callout; the open-end spanner."""
import math

import numpy as np
import pytest

import aicad
from aicad import Cylinder, Datum, Part, WrenchFlats, build, check, deg, mm, spanner, spanner_fits
from aicad.core.flats import ISO_272, ISO_3318, SIZES, WrenchFlats as Flats, nearest
from aicad.core.graph import ModelError
from aicad.kernel.faces import FaceKey, centroid, faces_of, is_planar, plane_normal, volume
from aicad.kernel.flats import flat_width
from aicad.kernel.tagged import KernelOpError


def removed(af: float, flats: int, d: float, length: float) -> float:
    """The volume (mm³) flats `af` across take off a round `d` across over `length`: each flat's circular segment
    (a hex's six while its flats are shorter than its sides), else the circle less the hexagon."""
    r, a = d / 2, af / 2
    segment = r * r * math.acos(a / r) - a * math.sqrt(r * r - a * a)
    if flats == 2:
        return 2 * segment * length
    if math.sqrt(r * r - a * a) <= a / math.sqrt(3):
        return 6 * segment * length
    return (math.pi * r * r - 2 * math.sqrt(3) * a * a) * length


def round_with(flats, d=40.0, h=30.0, process="turn"):
    class Round(Part):
        def build(self):
            self.round = Cylinder(d / 2 * mm, h * mm)
            self.flats = flats()

    Round.process = process
    Round.material = "brass"
    return Round()


def flat_faces(result, role="flat"):
    node = result.built
    table = node.local_body.table.faces
    return [k.face for k, tags in table.items() if any(t.role == role and isinstance(t.feature, Flats) for t in tags)]


def across(faces, axis=(0, 0, 1), origin=(0, 0, 0)):
    """Each flat's distance from the axis, by its plane."""
    out = []
    for f in faces:
        assert is_planar(f)
        n = np.array(plane_normal(f))
        assert abs(n @ np.array(axis, float)) < 1e-9  # a flat runs along the axis
        out.append(round(abs((np.array(centroid(f)) - np.array(origin)) @ n), 6))
    return out


def test_two_flats_measure_their_width_across_and_take_their_segments():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 16 * mm).at(0 * mm, 0 * mm, 5 * mm)), checks=False)
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    faces = flat_faces(r)
    assert len(faces) == 2 and across(faces) == [18.0, 18.0]
    normals = sorted(tuple(round(c, 9) + 0.0 for c in plane_normal(f)) for f in faces)
    assert normals == [(-1.0, 0.0, 0.0), (1.0, 0.0, 0.0)]  # the frame's u: the first flat faces +x
    full = math.pi * 20 ** 2 * 30
    assert volume(r.built.local_body.shape) == pytest.approx(full - removed(36, 2, 40, 16), rel=1e-6)
    shoulders = flat_faces(r, "shoulder")
    assert sorted(round(centroid(f)[2], 6) for f in shoulders) == [5.0, 5.0, 21.0, 21.0]


def test_a_hex_has_six_flats_its_width_across_apart():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 12 * mm, flats=6, angle=15 * deg)), checks=False)
    faces = flat_faces(r)
    assert len(faces) == 6 and set(across(faces)) == {18.0}
    angles = sorted(round(math.degrees(math.atan2(*plane_normal(f)[1::-1])) % 360, 6) for f in faces)
    assert angles == [15.0, 75.0, 135.0, 195.0, 255.0, 315.0]
    assert volume(r.built.local_body.shape) == pytest.approx(math.pi * 400 * 30 - removed(36, 6, 40, 12), rel=1e-6)


def test_a_hex_with_sharp_corners_on_a_larger_round():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 10 * mm, flats=6), d=44.0), checks=False)
    assert volume(r.built.local_body.shape) == pytest.approx(math.pi * 22 ** 2 * 30 - removed(36, 6, 44, 10),
                                                             rel=1e-6)


def test_flats_on_a_datums_axis():
    class Bar(Part):
        process = "cnc"
        material = "brass"

        def build(self):
            self.start = Datum.frame(at=(-30 * mm, 0 * mm, 15 * mm), normal="+x")
            self.round = Cylinder(10 * mm, 60 * mm).on(self.start)
            self.mid = Datum.frame(at=(0 * mm, 0 * mm, 15 * mm), normal="+x")
            self.flats = WrenchFlats(16 * mm, 10 * mm).on(self.mid)

    r = build(Bar(), checks=False)
    faces = flat_faces(r)
    assert len(faces) == 2 and across(faces, axis=(1, 0, 0), origin=(0, 0, 15)) == [8.0, 8.0]
    assert sorted(round(centroid(f)[0], 6) for f in faces) == [5.0, 5.0]


@pytest.mark.parametrize("af, near", [(35, "34 or 36"), (40, "36 or 41"), (26, "25 or 27")])
def test_a_width_across_flats_no_spanner_is_made_for_is_refused(af, near):
    with pytest.raises(ModelError) as e:
        WrenchFlats(af * mm, 10 * mm)
    assert "no standard width across flats" in str(e.value) and f"af={near}*mm" in str(e.value)


def test_bad_counts_and_angles_are_refused():
    with pytest.raises(ModelError, match="flats= is 2"):
        WrenchFlats(36 * mm, 10 * mm, flats=4)
    with pytest.raises(ModelError, match="flats= is 2"):
        WrenchFlats(36 * mm, 10 * mm, flats=True)
    with pytest.raises(aicad.core.units.UnitError):
        WrenchFlats(36 * mm, 10 * mm, angle=15 * mm)
    with pytest.raises(aicad.core.units.UnitError):
        WrenchFlats(36 * mm, -1 * mm)


def test_flats_not_under_the_diameter_are_refused_with_the_sizes_that_fit():
    r = build(round_with(lambda: WrenchFlats(41 * mm, 10 * mm)), checks=False)
    assert not r.ok
    (d,) = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "no-effect" and "is not smaller than the diameter it is cut across (Ø40mm" in d.message
    assert "fix: af=34 or 36*mm" in d.message, d.message


def test_flats_too_narrow_for_a_spanner_are_refused():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 10 * mm), d=37.0), checks=False)
    (d,) = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "feature-failed" and "leaves flats 8.54mm wide, under a quarter" in d.message, d.message
    assert "fix: af=32 or 34*mm (at most 35.9mm on Ø37mm)" in d.message, d.message


def test_flats_off_the_body_cut_nothing():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 10 * mm).at(0 * mm, 0 * mm, 40 * mm)), checks=False)
    (d,) = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "no-effect" and "finds no material" in d.message


def test_the_turning_lint_accepts_milled_flats_by_itself():
    r = build(round_with(lambda: WrenchFlats(36 * mm, 16 * mm, flats=6)), checks=False)
    (d,) = [d for d in r.diagnostics if d.code == "turn-off-axis"]
    assert d.suppressed_reason == Flats.MILLED and "flats.flat (6 faces)" in d.message
    assert not [d for d in r.diagnostics if d.code == "unused-allow"]


def test_the_drawing_calls_out_the_af_size_and_the_flats_length():
    from aicad.drawing.model import Text
    from aicad.drawing.lint import CODE
    from aicad.drawing.kernel.drawing import part_drawing

    r = build(round_with(lambda: WrenchFlats(36 * mm, 16 * mm, flats=6).at(0 * mm, 0 * mm, 4 * mm)), checks=False)
    sheet = part_drawing(r, "round", r.profile)[0]
    (c,) = [x for x in sheet.auto if x["kind"] == "callout" and x["feature"] == "round.flats"]
    assert c["text"] == "AF 36 hex" and c["af"] == 36 and c.get("placed") == "drawn"
    (n,) = [x for x in sheet.auto if x.get("what") == "flats length"]
    assert n["value"] == 16.0
    texts = {p.text for v in sheet.views for p in v.prims if isinstance(p, Text)}
    assert "AF 36 hex" in texts
    assert not [f for f in sheet.findings if f.code == CODE and "round.flats" in f.message], sheet.findings


def test_two_flats_read_as_two_flats():
    assert WrenchFlats(41 * mm, 10 * mm).text == "AF 41 (2 flats)"
    assert WrenchFlats(17 * mm, 10 * mm).preferred is False  # an old DIN 934 size: a spanner, not ISO 272's
    assert WrenchFlats(16 * mm, 10 * mm).preferred is True


def test_the_open_end_spanner():
    s = spanner(36 * mm)
    assert (s.b1, s.b2) == (83.0, 56.0) and s.h == pytest.approx(15.1)
    assert spanner(13).b1 == 34.0
    with pytest.raises(ModelError, match="no open-end spanner of 70mm"):
        spanner(70)
    assert set(ISO_272) <= set(SIZES) and set(ISO_3318) <= set(SIZES)
    assert nearest(35) == [34, 36] and nearest(40, below=38) == [34, 36]
    assert flat_width(36, 2, 40) == pytest.approx(2 * math.sqrt(76))
    assert flat_width(36, 6, 50) == pytest.approx(36 / math.sqrt(3))


def test_spanner_fits_reads_the_jaws_thickness():
    long = WrenchFlats(36 * mm, 16 * mm)
    short = WrenchFlats(36 * mm, 12 * mm)
    ok, bad = spanner_fits(long), spanner_fits(short, name="short")
    assert ok.ok and "a 36mm open-end spanner" in ok.note
    assert not bad.ok and bad.name == "short" and "at least 15.1mm long" in bad.fix
    big = spanner_fits(WrenchFlats(70 * mm, 10 * mm))
    assert big.ok and "ring spanner" in big.note
    with pytest.raises(ModelError, match="spanner_fits takes a WrenchFlats"):
        spanner_fits(check("x", True))


def test_it_is_exported_and_in_the_reference():
    from aicad.reference import FEATURES, METHODS

    assert {"WrenchFlats", "spanner", "spanner_fits"} <= set(aicad.__all__)
    assert WrenchFlats in FEATURES and WrenchFlats in METHODS
