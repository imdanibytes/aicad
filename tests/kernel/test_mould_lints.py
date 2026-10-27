"""The moulding lints (the mouse): `process = "moulded"` gets `mould-*` (the casting lints' machinery with `[moulded]`'s
rules and words), and a freeform face reads its draft from samples, or as a parting line when its normal turns through
square to the pull. Expected values written here: a tapered block's draft is its taper; a lofted wedge's freeform side
leans by the angle its sections give it."""
import math

import pytest

from aicad import Box, Datum, Extrude, Holes, Loft, Part, Sketch, build, deg, mm
from aicad.profile import Profile, ProfileError, load_profile


def moulded(draft=1.0, wall=1.1, fillet=1.0):
    return Profile(process="moulded", material="abs", moulded_draft=draft * deg, moulded_min_wall=wall * mm,
                   moulded_fillet=fillet * mm)


class Block(Part):
    taper = 2.0

    def build(self):
        self.block = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm, taper=self.taper * deg)


class Bossed(Part):
    def build(self):
        self.block = Extrude(Sketch.rect(40 * mm, 30 * mm), 20 * mm, taper=2 * deg)
        self.pin = Holes(3 * mm, depth=10 * mm, at=[(0 * mm, 0 * mm)]).through(self.block.end)


class Leaning(Part):
    """A loft between two oval outlines (each two splines meeting tangent at the ends of the long axis), the top one
    smaller: its freeform sides lean in by atan((big - small) / h) at the ends of the long axis, less along the
    short one (0.7 of it)."""
    big, small, h = 20.0, 18.0, 20.0

    def build(self):
        def outline(r):
            upper = [(r * math.cos(t) * mm, 0.7 * r * math.sin(t) * mm) for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4)]
            lower = [(-u, -v) for u, v in upper]
            return (Sketch.path(start=(r * mm, 0 * mm))
                    .spline_through([*upper, (-r * mm, 0 * mm)], start_tangent=(0, 1), end_tangent=(0, -1), key="a")
                    .spline_through([*lower, (r * mm, 0 * mm)], start_tangent=(0, -1), end_tangent=(0, 1), key="b")
                    .close())

        self.top = Datum.frame(at=(0 * mm, 0 * mm, self.h * mm), normal="+z")
        self.body = Loft([outline(self.big), outline(self.small).on(self.top)])


class Barrel(Part):
    """A loft that bulges out between its ends: its side faces up the pull above its waist, down it below."""

    def build(self):
        self.mid = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm), normal="+z")
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.body = Loft([Sketch.circle(20 * mm), Sketch.circle(26 * mm).on(self.mid), Sketch.circle(20 * mm).on(self.top)])


def _codes(part, profile, code):
    return [d for d in build(part, profile).diagnostics if d.code == code]


def test_a_moulded_part_gets_the_mould_codes_not_the_cast_ones():
    diags = build(Block(), moulded(draft=3.0)).diagnostics
    codes = {d.code for d in diags}
    assert "mould-draft" in codes and not any(c.startswith("cast-") for c in codes)
    (d,) = [d for d in diags if d.code == "mould-draft"]
    assert d.measured == "2deg" and d.expected == ">= 3deg" and "[moulded] draft 3deg" in d.message
    assert not _codes(Block(), moulded(draft=1.5), "mould-draft")


def test_a_moulded_parts_holes_are_core_pins_left_out():
    assert not _codes(Bossed(), moulded(draft=1.5), "mould-draft")


def test_a_freeform_side_reads_its_lean():
    part = Leaning()
    lean = math.degrees(math.atan((part.big - part.small) / part.h))  # at the ends of the long axis
    found = _codes(part, moulded(draft=20.0), "mould-draft")
    assert len(found) == 1 and "(2 faces)" in found[0].message
    measured = float(found[0].measured.removesuffix("deg"))
    # the least over the samples: no steeper than the long axis' lean, and well over 0 (it leans everywhere)
    assert 0.5 * lean * 0.7 < measured <= lean + 0.05
    assert not _codes(part, moulded(draft=0.5 * lean * 0.7), "mould-draft")


def test_a_freeform_face_turning_through_square_is_a_parting_line():
    found = _codes(Barrel(), moulded(), "mould-draft")
    parting = [d for d in found if "turns through square" in d.message]
    assert parting and parting[0].measured.startswith("0deg")


def test_a_moulded_wall_under_min_wall():
    class Thin(Part):
        def build(self):
            self.plate = Box(40 * mm, 30 * mm, 0.8 * mm)

    found = _codes(Thin(), moulded(), "mould-thin-wall")
    assert found and found[0].measured == "0.8mm" and "[moulded] min_wall 1.1mm" in found[0].message


def test_the_moulded_section_parses(tmp_path):
    path = tmp_path / "project.toml"
    path.write_text('[project]\nprocess = "moulded"\nmaterial = "abs"\n'
                    '[moulded]\nmin_wall = "1.5mm"\ndraft = "2deg"\nfillet = "0.75mm"\npull_direction = [0, 0, -1]\n')
    p = load_profile(path)
    assert p.moulded_min_wall == 1.5 * mm and p.moulded_draft == 2 * deg and p.moulded_fillet == 0.75 * mm
    assert p.moulded_pull == (0, 0, -1)
    path.write_text('[moulded]\nallowance = "3mm"\n')
    with pytest.raises(ProfileError, match=r"moulded.allowance.*unknown key"):
        load_profile(path)


def _spline_outline(r):
    upper = [(r * math.cos(t) * mm, 0.7 * r * math.sin(t) * mm) for t in (math.pi / 4, math.pi / 2, 3 * math.pi / 4)]
    return (Sketch.path(start=(r * mm, -1 * mm)).line_to((r * mm, 1 * mm), key="end")
            .spline_through([*upper, (-r * mm, 0 * mm), (r * mm, -1 * mm)], key="round").close())


def test_a_tapered_spline_outline_names_occt_161():
    """Its taper is not read as closing at 0mm (OCCT's offset of a spline splits it into more edges); the draft
    itself fails on the spline's side, and the refusal says so and how to loft it instead."""
    class Tapered(Part):
        def build(self):
            self.plate = Extrude(_spline_outline(20), 3 * mm, taper=1.5 * deg)

    [err] = [d for d in build(Tapered(), Profile(process="none")).diagnostics if d.level == "error"]
    assert "closes" not in err.message
    assert "OCCT-161" in err.message and "Loft" in err.message


class Slitted(Part):
    """A shelled dome with a drafted slit down through its top: the slit's walls lean 1.5deg, and a ray down from one
    runs a hundredth of a mm from the wall's own edge on the inner face (inside OCCT's tolerance there)."""

    def build(self):
        from tests.kernel.test_shell_smooth import STATIONS, _section

        sections = []
        for i, (x, hw, h) in enumerate(STATIONS):
            station = Datum.frame(at=(x * mm, 0 * mm, 0 * mm), normal="+x")
            setattr(self, f"st{i}", station)
            sections.append(_section(hw, h).on(station))
        self.body = Loft(sections)
        self.nose = Fillet(6 * mm, edges_between=(self.body.start, self.body.side["top"]))
        self.tail = Fillet(6 * mm, edges_between=(self.body.end, self.body.side["top"]))
        from aicad import Shell

        self.shell = Shell(self.body.side["bottom"], 2 * mm)
        self.slit = Extrude(Sketch.slot(40 * mm, 1.2 * mm).at(50 * mm, 0 * mm, 45 * mm), 46 * mm, cut=True,
                            taper=-1.5 * deg)


def test_a_drafted_slit_through_a_freeform_shell_is_no_undercut():
    found = _codes(Slitted(), moulded(), "mould-undercut")
    assert not [d for d in found if "slit" in d.message], [d.message[:200] for d in found]
