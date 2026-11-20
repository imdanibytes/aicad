"""Profile cutting (`process = "cut"`, plan rev 2 item 10 §1): a part cut as a 2D profile from plate by a laser, a
waterjet or a plasma torch. The cut lints read its plate (its largest face and the face behind it): `cut-profile`
names every face that is not a plate face or a wall square through the thickness (a pocket, a blind hole, a chamfer,
a bend), scoped by `allow(on=)`; `cut-small-hole` a hole under the method's least; `cut-thickness` a plate the method
can't cut; `cut-stock` the plate, the blank, the cut length and the pierces. `[cut]` sets the method, the kerf and the
thickest plate; the BOM words the blank; the fab pack writes `cut.md` and a 1:1 DXF per row."""
import math

import pytest

from aicad import Assembly, Chamfer, Extrude, Holes, Part, Sketch, build, mm
from aicad.kits.sheet import Flange
from aicad.errors import AicadError
from aicad.process import processes
from aicad.profile import Profile, load_profile

CUT = Profile(process="cut", material="steel")


class Plate(Part):
    """An 80 x 40 x 5mm plate with an 8mm and a 3mm hole."""

    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 40 * mm), 5 * mm)
        self.hole = Holes(8 * mm, at=[(20 * mm, 0 * mm)]).through(self.base.end)
        self.small = Holes(3 * mm, at=[(-20 * mm, 0 * mm)]).through(self.base.end)


class Pocketed(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 40 * mm), 5 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.base.end), 2 * mm, cut=True)


class Blind(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), 6 * mm)
        self.blind = Holes(6 * mm, 2 * mm, at=[(0 * mm, 0 * mm)]).through(self.base.end)
        self.allow("cut-profile", on=self.blind, reason="spot drilled after cutting")


class Chamfered(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), 6 * mm)
        self.edge = Chamfer(1 * mm, edges_between=(self.base.side["+u"], self.base.end))


class Bent(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), 1 * mm)
        self.lip = Flange(self.base.side["+u"], height=15 * mm, toward=self.base.end)


class Thick(Part):
    def build(self):
        self.base = Extrude(Sketch.rect(80 * mm, 80 * mm), 30 * mm)


def _codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def test_the_registry_entry():
    p = processes()["cut"]
    assert p.settings == "cut" and p.lints == ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock",
                                               "hole-edge")
    assert p.scopable == ("cut-profile", "cut-small-hole", "hole-edge")
    assert (p.machined, p.printed, p.part_file, p.pack) == (False, False, "step", "aicad.kits.cut.kernel.fab_cut")


def test_a_profile_reads_its_plate_cut_length_and_pierces():
    from aicad.kits.cut.kernel.cut_lints import describe

    r = build(Plate(), CUT)
    assert not _codes(r, "cut-profile") and not _codes(r, "cut-thickness")
    d = describe(r.built, CUT)
    assert math.isclose(d["t"], 5, abs_tol=1e-6) and d["pierces"] == 3 and d["holes"] == 2
    assert math.isclose(d["length"], 2 * (80 + 40) + math.pi * (8 + 3), rel_tol=1e-3)
    assert sorted(round(v, 3) for v in d["size"]) == [40, 80]
    [stock] = _codes(r, "cut-stock")
    assert stock.level == "info" and "5mm steel plate, laser cut (kerf 0.2mm)" in stock.message
    assert "3 pierces" in stock.message


def test_a_small_hole_by_method():
    [small] = _codes(build(Plate(), CUT), "cut-small-hole")
    assert "plate.small" in small.message and "5mm" in small.message  # a laser: about the thickness
    jet = Profile(process="cut", material="steel", sections={"cut": {"method": "waterjet"}})
    assert not _codes(build(Plate(), jet), "cut-small-hole")  # a waterjet: about 1mm
    plasma = Profile(process="cut", material="steel", sections={"cut": {"method": "plasma"}})
    [d] = _codes(build(Plate(), plasma), "cut-small-hole")  # 1.5t, 7.5mm: the 8mm hole passes
    assert "plate.small" in d.message and "7.5mm" in d.message
    narrow = Profile(process="cut", material="steel", sections={"cut": {"method": "plasma", "kerf": 4 * mm}})
    assert len(_codes(build(Plate(), narrow), "cut-small-hole")) == 1  # the kerf is under 8mm too


def test_off_profile_faces_are_errors_by_feature():
    pocket = _codes(build(Pocketed(), CUT), "cut-profile")
    assert len(pocket) == 1 and pocket[0].level == "error"
    assert "pocketed.pocket" in pocket[0].message and "into the 5mm plate" in pocket[0].message
    chamfer = _codes(build(Chamfered(), CUT), "cut-profile")
    assert any("not square to the plate" in d.message for d in chamfer)
    [blind] = _codes(build(Blind(), CUT), "cut-profile")
    assert blind.suppressed_reason == "spot drilled after cutting"  # allow(on=) scopes it
    [bent] = [d for d in _codes(build(Bent(), CUT), "cut-profile") if "bends" in d.message]
    assert 'process = "sheet"' in bent.message


def test_the_thickness_by_method_and_the_shops_own():
    [thick] = _codes(build(Thick(), CUT), "cut-thickness")
    assert "30mm steel plate is thicker than a laser cuts it, 20mm" in thick.message
    assert not _codes(build(Thick(), Profile(process="cut", material="steel", sections={"cut": {"method": "waterjet"}})),
                      "cut-thickness")
    own = Profile(process="cut", material="steel", sections={"cut": {"thickest": (("steel", 32 * mm),)}})
    assert not _codes(build(Thick(), own), "cut-thickness")
    alu = Profile(process="cut", material="aluminium_6061", sections={"cut": {"thickest": (("aluminium", 10 * mm),)}})
    [d] = _codes(build(Thick(), alu), "cut-thickness")
    assert "10mm" in d.message
    # a material no chart lists has no limit, and the stock line says so
    pla = Profile(process="cut", material="pla")
    assert not _codes(build(Thick(), pla), "cut-thickness")
    assert "no thickest plate known for pla" in _codes(build(Thick(), pla), "cut-stock")[0].message


def test_the_cut_section_reads_and_refuses(tmp_path):
    f = tmp_path / "project.toml"
    f.write_text('[project]\nprocess = "cut"\n[cut]\nmethod = "plasma"\nkerf = "1.2mm"\n'
                 'thickest = { steel = "12mm", stainless_316 = "8mm" }\n')
    p = load_profile(f)
    assert p.settings("cut").method == "plasma" and p.settings("cut").kerf == 1.2 * mm
    assert dict(p.settings("cut").thickest) == {"steel": 12 * mm, "stainless_316": 8 * mm}
    for body, key in (('method = "saw"', "cut.method"), ('kerf = "9mm"', "cut.kerf"), ('kerf = "0mm"', "cut.kerf"),
                      ('thickest = "12mm"', "cut.thickest"), ('thickest = { steel = "-1mm" }', "cut.thickest"),
                      ('speed = 3', "cut.speed")):
        f.write_text(f"[cut]\n{body}\n")
        with pytest.raises(AicadError) as exc:
            load_profile(f)
        assert exc.value.path == key, body
    with pytest.raises(AicadError):
        Profile(sections={"cut": {"method": "saw"}})


def test_the_blank_and_the_rules():
    from aicad.kits.cut import cut_rules as rules
    from aicad.kits.cut.kernel.cut_lints import blank

    r = build(Plate(), CUT)
    assert blank(r.built, object(), "80 x 40 x 5 mm", "steel", CUT) == "80 x 40 mm profile from 5mm plate, laser cut " \
                                                                      "(cut.md)"
    assert [rules.family(m) for m in ("steel_4130", "stainless_316", "aluminium_6061", "brass", "oak", None)] == \
        ["steel", "stainless", "aluminium", "brass", None, None]
    assert rules.least_hole("waterjet", 20, 0.9) == 1.0 and rules.least_hole("plasma", 4, 1.5) == 6.0
    assert rules.kerf(Profile(sections={"cut": {"method": "plasma"}})) == 1.5
    assert rules.kerf(Profile(sections={"cut": {"kerf": 0.3 * mm}})) == 0.3


class Two(Assembly):
    def build(self):
        self.a = Plate()
        self.b = Plate().at(0 * mm, 60 * mm, 0 * mm)


def test_the_fab_pack_writes_cut_md_and_a_dxf_per_row(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.cut.kernel.fab_cut import pack

    profile = CUT
    r = build(Two(), profile)
    text, listed, gaps = pack(r.built, bom_build(r, profile), tmp_path, profile)
    assert listed and not gaps
    [row] = [line for line in text.splitlines() if line.startswith("| P")]
    assert "| 2 | 5mm steel |" in row and "| 3 |" in row and "cut/" in row
    [dxf] = list((tmp_path / "cut").glob("*.dxf"))
    body = dxf.read_text()
    assert "VISIBLE" in body and "CIRCLE" in body
    assert "| 5mm steel | 62.9 |" in text  # two 80 x 40 profiles less their holes: 2 x (3200 - 57.3) mm²
