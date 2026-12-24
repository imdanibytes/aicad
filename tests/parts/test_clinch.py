"""PEM clinch hardware (hardware spec §5): the sourced nuts and standoffs, `hole.clinch` and `hole.clinch_thread`,
`sheet_findings` and the `sheet-clinch` lint, `ClinchNut` and `Standoff` as parts, and a screw driven into one found
and sized by the fab pack as into a tap, its nut or standoff a bought BOM row."""
import pytest

from aicad import M3, Assembly, Extrude, Holes, Part, Sketch, build, hole, mm, xyz
from aicad.kits.sheet import Flange
from aicad.catalog import CatalogError
from aicad.library.catalogue_search import lookup
from aicad.hole.checks import min_engagement
from aicad.kernel.fab_bom import bom_rows
from aicad.parts import CLINCH_NUTS, STANDOFFS, ClinchNut, Standoff, clinch, sheet_findings
from aicad.parts.bought import PartError
from aicad.profile import Profile

SHEET = Profile(process="sheet", material="steel")


# --- the catalogue --------------------------------------------------------------------------------------------------

def test_the_tables_hold_pems_figures_with_their_sources():
    n = clinch("CLS-M3-1")
    assert (n.hole, n.min_sheet, n.shank, n.shank_d, n.head_d, n.height, n.edge) == (
        4.22 * mm, 1.0 * mm, 0.97 * mm, 4.2 * mm, 6.35 * mm, 1.5 * mm, 4.8 * mm)
    # code 1's sheet is PEM's 1.0mm, not its shank's 0.97mm A (a distributor's copy)
    assert all(clinch(f"CLS-{t}-1").min_sheet == 1.0 * mm for t in ("M3", "M4", "M5"))
    assert "Zygology" in n.min_sheet.source.title
    assert n.bolt is M3 and not n.standoff and n.through and n.kind == "clinch_nut"
    assert "pemnet.com" in n.hole.source.url and not n.typical
    assert clinch("cls m3 0").min_sheet == 0.8 * mm and clinch("CLS-M4-1").hole == 5.41 * mm
    so = clinch("SO-M3-8")
    assert (so.hole, so.min_sheet, so.edge, so.head_d, so.height) == (4.22 * mm, 1.02 * mm, 6 * mm, 4.8 * mm, 8 * mm)
    assert so.standoff and so.kind == "standoff" and so.through
    tso = clinch("TSO-M3-8")
    assert (tso.min_sheet, tso.edge) == (0.63 * mm, 5.8 * mm)
    bso = clinch("BSO-M3-10")
    assert not bso.through and bso.thread_depth == 5 * mm and bso.thread_depth.typical
    assert {s.type for s in STANDOFFS.values()} == {"SO", "BSO", "TSO"}
    assert {s.type for s in CLINCH_NUTS.values()} == {"CLS", "CLSS"}
    for spec in (*CLINCH_NUTS.values(), *STANDOFFS.values()):
        assert spec.source_text and "your own" not in spec.source_text, spec.name


def test_an_unknown_one_names_what_there_is():
    with pytest.raises(PartError, match=r"PEM clinch hardware 'CLS-M7-1': aicad.parts has the nuts CLS-M3-0"):
        clinch("CLS-M7-1")


def test_lookup_finds_them_by_a_word_naming_them_and_m3_stays_the_cap_screw():
    assert {i.name for i in lookup("clinch nut")} >= {"CLS-M3-1", "CLS-M4-1"}
    assert "SO-M3-8" in {i.name for i in lookup("m3 standoff")}
    assert {i.kind for i in lookup("m3")}.isdisjoint({"clinch_nut", "standoff"})


def test_engagement_a_nuts_whole_thread_a_standoffs_one_d_to_its_end():
    assert clinch("CLS-M3-1").engagement()[:2] == (pytest.approx(2.47), None)
    assert clinch("SO-M3-8").engagement()[:2] == (3.0, pytest.approx(9.02))
    assert clinch("BSO-M3-6").engagement()[:2] == (3.0, 3.2)
    least, most, _ = clinch("TSO-M3-2").engagement()  # a thread shorter than 1·d: all of it
    assert least == most == pytest.approx(2.63)


# --- the holes ------------------------------------------------------------------------------------------------------

def test_hole_clinch_is_pems_hole_through_the_sheet():
    spec = hole.clinch("CLS-M3-1")
    assert spec.purpose == "clinch" and spec.item is clinch("CLS-M3-1") and spec.depth is None
    assert spec.resolve("sheet").segments[0].d == pytest.approx(4.22)
    assert spec.resolve("fdm").segments[0].d == pytest.approx(4.22)  # a maker's hole: no allowance
    assert str(spec) == "hole.clinch('CLS-M3-1')"
    with pytest.raises(CatalogError, match="hole.clinch: PEM clinch hardware"):
        hole.clinch("nope")


def test_hole_clinch_thread_is_the_thread_a_screw_engages():
    spec = hole.clinch_thread("CLS-M3-1")
    assert spec.purpose == "clinch_thread" and spec.thread == "M3x0.5" and spec.depth is None
    assert min_engagement(spec)[0].value == pytest.approx(2.47)
    blind = hole.clinch_thread("BSO-M3-8")
    assert blind.depth == 4 * mm and blind.engage_most == 4 * mm


# --- the sheet's rules ----------------------------------------------------------------------------------------------

def test_sheet_findings_name_each_broken_rule():
    n = clinch("CLS-M3-1")
    assert sheet_findings(n, 1.0, 10, 10, "steel") == []
    found = sheet_findings(n, 0.8, 3.0, 2.0, "stainless_316")
    assert [f.rule for f in found] == ["sheet", "edge", "bend", "hard"]
    assert [f.rule for f in sheet_findings(n, 0.97)] == ["sheet"]  # under its 1.0mm
    assert "1mm or thicker" in found[0].message and "4.8mm" in found[1].message and "SP" in found[3].message
    assert sheet_findings(clinch("TSO-M3-8"), 0.7) == []
    assert [f.rule for f in sheet_findings(clinch("SO-M3-8"), 1.0)] == ["sheet"]  # SO wants 1.02mm


class Lip(Part):
    """A 60 x 40mm base with a 15mm flange; clinch holes in the flange, one near its top edge."""

    t = 1.0
    nut = "CLS-M3-1"

    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), self.t * mm)
        self.side = Flange(self.base.side["+u"], height=15 * mm, toward=self.base.end)
        self.nuts = Holes(hole.clinch(self.nut), self.t * mm, at=[xyz(y=-10 * mm, z=9 * mm),
                                                                  xyz(y=10 * mm, z=12 * mm)]).through(self.side.outer)


class ThinLip(Lip):
    t = 0.8


def _clinch_diags(result):
    return [d for d in result.diagnostics if d.code == "sheet-clinch"]


def test_the_lint_reads_the_edge_and_the_sheet():
    found = _clinch_diags(build(Lip(), SHEET))
    assert len(found) == 1 and "from the sheet's edge" in found[0].message and "4.8mm" in found[0].message
    assert found[0].level == "warning" and found[0].measured == pytest.approx(3.0, abs=0.05)
    thin = _clinch_diags(build(ThinLip(), SHEET))
    assert sorted("thicker" in d.message for d in thin) == [False, True, True]  # each hole's sheet, one's edge


class Windowed(Lip):
    """The lip with a 6mm cutout 7mm beside its lower nut's centreline: 4mm of sheet, under the CLS-M3-1's 4.8mm."""

    def build(self):
        super().build()
        self.window = Holes(6 * mm, 1 * mm, at=[xyz(y=-3 * mm, z=9 * mm)]).through(self.side.outer)


def test_the_lints_edge_is_an_inner_cutouts_too():
    found = _clinch_diags(build(Windowed(), SHEET))
    assert len(found) == 2, [d.message for d in found]  # the top nut by the outline, the lower one by the window
    assert sorted(round(d.measured, 1) for d in found) == [3.0, 4.0]


# --- as parts, and their screws -------------------------------------------------------------------------------------

def test_a_standoff_name_is_not_a_nut():
    with pytest.raises(PartError, match=r"a SO is a standoff: Standoff\('SO-M3-8'\)"):
        ClinchNut("SO-M3-8")


class Plate(Part):
    """A 1mm sheet with a CLS-M3-1 nut's hole and a TSO-M3-8 standoff's."""

    process = "sheet"
    material = "steel"

    def build(self):
        self.base = Extrude(Sketch.rect(60 * mm, 40 * mm), 1 * mm)
        self.nut_hole = Holes(hole.clinch("CLS-M3-1"), 1 * mm, at=[xyz(x=-15 * mm, y=0 * mm)]).through(self.base.end)
        self.so_hole = Holes(hole.clinch("TSO-M3-8"), 1 * mm, at=[xyz(x=15 * mm, y=0 * mm)]).through(self.base.end)


class Lid(Part):
    """A 2mm plate under the sheet (screwed up into the nut) and a 1.6mm board on the standoff."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Extrude(Sketch.rect(20 * mm, 20 * mm), 2 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.start)


class Card(Part):
    process = "none"
    material = "fr4"
    bought_source = "a test board"

    def build(self):
        self.pcb = Extrude(Sketch.rect(20 * mm, 20 * mm), 1.6 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.pcb.end)


class Clinched(Assembly):
    def build(self):
        self.plate = Plate()
        self.nut = ClinchNut("CLS-M3-1").at(-15 * mm, 0 * mm, 1 * mm)  # its head on top, its shank down the hole
        self.standoff = Standoff("TSO-M3-8").at(15 * mm, 0 * mm, 1 * mm)
        self.ride(self.nut, on=self.plate)
        self.ride(self.standoff, on=self.plate)
        self.lid = Lid().at(-15 * mm, 0 * mm, -2.5 * mm)  # 0.5mm under the sheet
        self.card = Card().at(15 * mm, 0 * mm, 9 * mm)


def test_the_screws_into_their_threads_are_found_and_sized_and_the_bom_lists_them():
    result = build(Clinched(), Profile(process="sheet", material="steel"))
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    rows, _ = bom_rows(result, result.profile)
    names = {r.designation: r for r in rows}
    assert names["PEM CLS-M3-1 self-clinching nut"].qty == 1
    assert names["PEM TSO-M3-8 self-clinching standoff"].qty == 1
    # up through the 2mm lid, 0.5mm of air and 0.03mm of the sheet's hole, then the nut's whole 2.47mm thread; and
    # down through the 1.6mm board into the standoff, 1·d (3.4mm at the 5mm stock length): both M3x5
    screws = names["ISO 4762 M3x5"]
    assert screws.qty == 2 and "grip 1.6 to 2.53 + engagement 2.47 to 3.4" in screws.source
    assert set(screws.used_on.split(", ")) == {"lid–nut x 1", "card–standoff x 1"}
    assert not any(r.designation.startswith("ISO 4032") for r in rows)  # no loose nut: the clinch nut is its row


class FitIntoTheNut(Clinched):
    length = 5

    def checks(self):
        from aicad import screw_fits

        yield screw_fits(M3, self.length * mm, through=self.lid.screw, into=self.nut.thread)


@pytest.mark.parametrize("length, passed", [(4, False), (5, True), (6, True)])
def test_screw_fits_up_into_a_clinch_nut_from_the_sheets_other_face(length, passed):
    # the nut's thread is drilled from its shank's end, the face its screw comes from: not "face opposite ways"
    fit = FitIntoTheNut()
    fit.length = length
    [c] = [c for c in build(fit, SHEET).checks if c.name.startswith("screw_fits")]
    assert c.passed is passed, c.message
    assert "opposite ways" not in c.message
    if not passed:
        assert "engages only 1.5mm < 2.47mm" in c.message


def test_a_clinch_nuts_thread_opens_on_its_shank_a_standoffs_on_its_top():
    nut, standoff = ClinchNut("CLS-M3-1"), Standoff("SO-M3-8")
    assert (nut.thread.target.node, nut.thread.target.role) == (nut.shank, "bottom")
    assert (standoff.thread.target.node, standoff.thread.target.role) == (standoff.body, "top")


class FitIntoTheStandoff(Clinched):
    length = 8

    def checks(self):
        from aicad import screw_fits

        yield screw_fits(M3, self.length * mm, through=self.card.screw, into=self.standoff.thread)


@pytest.mark.parametrize("length, passed", [(8, True), (10, True), (12, False)])
def test_a_screw_down_a_through_standoff_may_not_run_out_of_its_far_end(length, passed):
    # the TSO-M3-8's thread is its 8mm and 0.63mm shank: past 8.63mm the tip stands out of the sheet's far face, though
    # the through hole has no depth
    fit = FitIntoTheStandoff()
    fit.length = length
    [c] = [c for c in build(fit, SHEET).checks if c.name.startswith("screw_fits")]
    assert c.passed is passed, c.message
    if not passed:
        assert "out of the TSO-M3-8's far end" in c.message and "10.4mm" in c.message
