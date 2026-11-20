"""Sheet metal (the PC case example's capability): `Flange` bends a leg off a sheet's edge face, its outside height
or its leg's length given, at any angle, with an inside radius; `Louvres` press hoods into a face; the unfold lays
the part flat by DIN 6935's K-factor; the `sheet-*` lints read the flat (bend radius, flange length, a hole or a
louvre near a bend or an edge, bend relief, the stock sheet, a self-overlapping flat); a flange that runs into the
sheet is refused; `aicad export --format flat` writes a DXF, an SVG and a bend table per part."""
import math

import pytest

from aicad import Extrude, Holes, Part, Sketch, build, deg, mm
from aicad.kits.sheet import Flange, Louvres
from aicad.kits.sheet.kernel.sheet_lints import flat_of
from aicad.profile import Profile
from aicad.kits.sheet.sheet_rules import developed, din_k_factor, k_factor, min_radius

SHEET = Profile(process="sheet", material="steel")


class Tray(Part):
    """A 100 x 60mm base, its long sides bent up 20mm, a lip on one; two louvres and a hole in the base."""

    def build(self):
        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)
        self.right = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end)
        self.left = Flange(self.base.side["-u"], height=20 * mm, toward=self.base.end)
        self.lip = Flange(self.right.end, length=8 * mm, toward=self.right.inner)
        self.vents = Louvres(self.base.end, 30 * mm, 6 * mm, 3 * mm, at=[(0 * mm, -15 * mm), (0 * mm, 0 * mm)])
        self.hole = Holes(5 * mm, at=[(0 * mm, 20 * mm)]).through(self.base.end)


class Angled(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(50 * mm, 40 * mm), 1.5 * mm)
        self.f = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end, angle=60 * deg, radius=2 * mm)


class Clash(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 60 * mm), 1 * mm)
        self.a = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end)
        self.b = Flange(self.base.side["+v"], height=20 * mm, toward=self.base.end)
        self.tab = Flange(self.a.side["+u"], length=10 * mm, toward=self.a.inner)


class Window(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 60 * mm), 1 * mm)
        self.win = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.base.end), cut=True)
        self.tab = Flange(self.win.side["+u"], length=30 * mm, toward=self.base.end)


class Sloppy(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 60 * mm), 1 * mm)
        self.short = Flange(self.base.side["+u"], height=3 * mm, toward=self.base.end, radius=0.4 * mm)
        self.inset = Flange(self.base.side["-u"], height=20 * mm, toward=self.base.end, ends=(10 * mm, 10 * mm))
        self.near = Holes(4 * mm, at=[(-36 * mm, 0 * mm), (0 * mm, 27 * mm), (0 * mm, 0 * mm)]).through(self.base.end)
        self.vent = Louvres(self.base.end, 20 * mm, 5 * mm, 8 * mm, at=[(20 * mm, 0 * mm)])


class Relieved(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 60 * mm), 1 * mm)
        self.f = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end, ends=(10 * mm, 10 * mm),
                        relief=1 * mm)


class LouvreNear(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 60 * mm), 1 * mm)
        self.f = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end)
        self.v = Louvres(self.base.end, 20 * mm, 5 * mm, 3 * mm, at=[(-28 * mm, 0 * mm), (27 * mm, 10 * mm)])


class Long(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(3000 * mm, 60 * mm), 1 * mm)


def codes(result):
    return sorted(d.code for d in result.diagnostics if d.level in ("error", "warning"))


def test_din_6935_k_factor():
    assert din_k_factor(1, 1) == pytest.approx(0.325)
    assert din_k_factor(2, 1.5) == pytest.approx((0.65 + 0.5 * math.log10(2 / 1.5)) / 2)
    assert din_k_factor(10, 1) == pytest.approx(0.5)  # r/t over 5: the neutral line at the middle
    assert k_factor(1, 1, Profile(process="sheet", material="steel", sections={"sheet": {"k_factor": 0.42}})) == 0.42
    assert developed(90, 1, 1, 0.325) == pytest.approx(math.pi / 2 * 1.325)
    assert min_radius("steel") == 1 and min_radius("aluminium_6061") > min_radius("steel")


def test_the_tray_lays_flat_to_the_hand_formula():
    result = build(Tray(), SHEET)
    assert codes(result) == []
    flat = flat_of(result.built, SHEET)
    bend = developed(90, 1, 1, din_k_factor(1, 1))
    # the base, two legs of 20 - r - t, a lip of 8, three bends
    assert flat.size[0] == pytest.approx(100 + 2 * 18 + 8 + 3 * bend, abs=1e-3)
    assert flat.size[1] == pytest.approx(60, abs=1e-3)
    assert len(flat.bends) == 3
    assert all(b.angle == pytest.approx(90) and b.radius == pytest.approx(1) for b in flat.bends)
    assert {b.flange.name for b in flat.bends} == {"right", "left", "lip"}
    assert len(flat.forms) == 2 and len(flat.holes) == 1
    assert flat.overlap == 0
    [blank] = [d for d in result.diagnostics if d.code == "sheet-blank"]
    assert "3 bends" in blank.message and "2 louvres formed" in blank.message


def test_an_angled_flange_s_leg_holds_its_outside_height():
    flat = flat_of(build(Angled(), SHEET).built, SHEET)
    [b] = flat.bends
    k = din_k_factor(2, 1.5)
    leg = (20 - 1.5 - 2 * (1 - math.cos(math.radians(60)))) / math.sin(math.radians(60))
    assert b.angle == pytest.approx(60) and b.k == pytest.approx(k)
    assert flat.size[0] == pytest.approx(50 + leg + developed(60, 2, 1.5, k), abs=1e-3)


def test_a_flange_that_runs_into_the_sheet_is_refused():
    [d] = [d for d in build(Clash(), SHEET).diagnostics if d.level == "error"]
    assert d.code == "feature-failed" and "runs into the sheet" in d.message


def test_a_flat_that_overlaps_itself_is_reported():
    result = build(Window(), SHEET)
    [d] = [d for d in result.diagnostics if d.code == "sheet-unfold"]
    assert "overlaps itself" in d.message
    assert flat_of(result.built, SHEET).overlap == pytest.approx(240, rel=0.05)


def test_the_lints_read_the_flat():
    assert codes(build(Sloppy(), SHEET)) == sorted(
        ["sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend", "sheet-bend-relief", "sheet-bend-relief",
         "sheet-louvre", "sheet-hole-edge"])
    assert codes(build(LouvreNear(), SHEET)) == ["sheet-louvre", "sheet-louvre"]
    assert codes(build(Long(), SHEET)) == ["sheet-size"]


def test_a_relieved_inset_flange_needs_no_relief_and_has_its_notches():
    result = build(Relieved(), SHEET)
    assert codes(result) == []
    flat = flat_of(result.built, SHEET)
    plain = 80 * 60 + 40 * (18 + developed(90, 1, 1, din_k_factor(1, 1)))
    assert flat.area < plain - 1  # the two notches cut into the base


def test_a_louvre_on_a_part_that_is_not_sheet_is_still_a_louvre():
    result = build(Tray(), Profile(process="cnc", material="aluminium_6061"))
    assert not [d for d in result.diagnostics if d.code.startswith("sheet-")]


class Vent(Louvres):
    """A project's own louvres: a subclass, pressed as the `Louvres` it is."""


class Vented(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)
        self.vents = Vent(self.base.end, 30 * mm, 6 * mm, 3 * mm, at=[(0 * mm, -15 * mm), (0 * mm, 0 * mm)])


class Plain(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)
        self.vents = Louvres(self.base.end, 30 * mm, 6 * mm, 3 * mm, at=[(0 * mm, -15 * mm), (0 * mm, 0 * mm)])


def test_a_louvres_subclass_is_pressed_as_louvres():
    """O2 fix batch: the sheet kit's feature hook reads a feature's class up its bases (a subclass of `Louvres` was a
    KeyError)."""
    from aicad.kernel.faces import volume

    got, plain = build(Vented(), SHEET), build(Plain(), SHEET)
    assert not [d for d in got.diagnostics if d.level == "error"], got.diagnostics
    assert volume(got.built.local_body.shape) == pytest.approx(volume(plain.built.local_body.shape), rel=1e-9)


def test_export_flat_writes_a_dxf_an_svg_and_a_bend_table(tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text('[project]\nprocess = "sheet"\nmaterial = "steel"\n')
    (tmp_path / "parts" / "tray.py").write_text(
        "from aicad import *\nfrom aicad.kits import sheet\n\n\nclass Tray(Part):\n    def build(self):\n"
        "        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)\n"
        "        self.right = sheet.Flange(self.base.side['+u'], height=20 * mm, toward=self.base.end)\n"
        "        self.hole = Holes(5 * mm, at=[(0 * mm, 20 * mm)]).through(self.base.end)\n")
    from aicad.cli import main

    assert main(["export", "parts/tray.py", "--root", str(tmp_path), "--format", "flat", "--no-skills"]) == 0
    out = tmp_path / "out" / "flat"
    dxf = (out / "tray.dxf").read_text()
    assert "UP 90%%d R1 K0.325" in dxf and "CIRCLE" in dxf
    assert "<svg" in (out / "tray.svg").read_text()
    table = (out / "flat.md").read_text()
    assert "| 1 | up | 90° | 1mm | 0.325 |" in table


def test_height_is_for_a_flange_up_to_90deg_and_length_past_it():
    class Over(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(40 * mm, 30 * mm), 1 * mm)
            self.f = Flange(self.base.side["+u"], height=10 * mm, toward=self.base.end, angle=120 * deg)

    [d] = build(Over(), SHEET).diagnostics
    assert d.code == "bad-feature-args" and "give length=" in d.message

    class Hem(Part):
        def build(self):
            self.base = Extrude(Sketch.rect(40 * mm, 30 * mm), 1 * mm)
            self.f = Flange(self.base.side["+u"], 10 * mm, toward=self.base.end, angle=120 * deg)

    flat = flat_of(build(Hem(), SHEET).built, SHEET)
    assert flat.size[0] == pytest.approx(40 + 10 + developed(120, 1, 1, din_k_factor(1, 1)), abs=1e-3)


def test_the_sheet_section_is_read_and_checked(tmp_path):
    from aicad.profile import load_profile
    from aicad.settings import ProfileError

    toml = tmp_path / "project.toml"
    toml.write_text('[project]\nprocess = "sheet"\nmaterial = "steel"\n[sheet]\nradius = "1.5mm"\nk_factor = 0.4\n'
                    'sheet_size = ["1000mm", "2000mm"]\nbrake_length = "1000mm"\n')
    p = load_profile(toml)
    assert p.settings("sheet").radius.value == 1.5 and p.settings("sheet").k_factor == 0.4
    sheet = p.settings("sheet")
    assert [s.value for s in sheet.sheet_size] == [1000, 2000] and sheet.brake_length.value == 1000
    toml.write_text('[sheet]\nk_factor = 0.7\n')
    with pytest.raises(ProfileError, match="k_factor"):
        load_profile(toml)
    toml.write_text('[sheet]\nbend = "1mm"\n')
    with pytest.raises(ProfileError, match="unknown key"):
        load_profile(toml)
