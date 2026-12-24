"""F1 Task 7 (spec §4): the cut list's rails (E at each end against HIWIN's bounds), ball screws (journals by THK's
shape), extrusions (end taps per end, ends=), and the cables with ids and contacts."""
import dataclasses
from types import SimpleNamespace

import pytest

from aicad import Assembly, Pose, build, mm
from aicad.kernel.fab_cuts import cut_rows
from aicad.kits.cnc import Extrusion
from aicad.kits.mech import Rail
from aicad.parts.bought import PartError
from aicad.kits.mech.catalogue.data import rail


class Frame(Assembly):
    def build(self):
        self.rails = Rail("MGN12", 500 * mm).at_each([Pose(0 * mm, y * mm, 0 * mm) for y in (-50, 50)])
        self.beam = Extrusion("HFS5-2040", length=400 * mm, ends=("tap", None)).at(0 * mm, 0 * mm, 50 * mm)


@pytest.fixture(scope="module")
def frame():
    r = build(Frame(), checks=False)
    assert r.ok
    return r


def test_a_rails_end_distances_are_its_holes(frame):
    rows, diags, _ = cut_rows(frame, {}, frame.profile)
    [r] = [r for r in rows if r.designation == "MGN12 rail 500mm"]
    xs = [x.value for x in rail("MGN12").holes(500 * mm)]
    assert r.end_a == f"E {xs[0]:g}mm (HIWIN 5 to 20)" and r.end_b == f"E {500 - xs[-1]:g}mm (HIWIN 5 to 20)"
    assert r.note == "x 2" and not diags


def test_an_extrusions_ends_say_which_is_tapped(frame):
    rows, _, _ = cut_rows(frame, {}, frame.profile)
    [b] = [r for r in rows if r.designation.startswith("HFS5-2040")]
    assert b.end_a.startswith("M5 tap x 2") and b.end_b == "none", b


def test_ends_is_validated_naming_the_fix():
    with pytest.raises(PartError) as err:
        Extrusion("HFS5-2040", length=100 * mm, ends=("tapped", None))
    assert 'ends=("tap", None)' in str(err.value)


def test_an_untapped_end_has_no_feature():
    r = build(Frame(), checks=False)
    beam = r.built.children["beam"].part
    assert hasattr(beam, "end_a") and not hasattr(beam, "end_b")


def test_a_rail_outside_its_end_bounds_warns():
    odd = dataclasses.replace(rail("MGN12"), name="ODD12", end_max=6 * mm)

    class One(Assembly):
        def build(self):
            self.r = Rail(spec=odd, length=500 * mm)  # centred holes: E = 12.5mm, over the 6mm bound

    r = build(One(), checks=False)
    _, [d], _ = cut_rows(r, {}, r.profile)
    assert d.code == "fab-rail-end" and "ODD12" in d.message and "end_max" not in d.message, d.message
    assert "a rail length of" in d.message  # the fix: the length that centres E within the bounds


def test_a_terminal_without_a_contact_is_a_gap():
    from aicad.kits.wiring.cable_catalogue import JST_XH
    assert JST_XH.contact is None  # the research gives none: no invented part number


def test_a_ball_screws_journals_follow_thks_shape_and_a_lone_screw_mates_nothing():
    from aicad.kits.mech import BallScrew

    class Lone(Assembly):
        def build(self):
            self.screw = BallScrew("SFU1204", length=400 * mm)

    r = build(Lone(), checks=False)
    rows, _, _ = cut_rows(r, {"lone.screw": SimpleNamespace(id="C09")}, r.profile)
    [s] = rows
    assert s.id == "C09" and s.length == "400"
    assert s.end_a == "BF10: K, Ø8 h7 x 10, snap-ring groove Ø7.6 x 0.9 at 7.9; no BF10 touches it in the model"
    assert s.end_b == "BK10: J, Ø10 h7 x 39, M10x1 x 16, Ø8 h7 x 15; no BK10 touches it in the model"


def test_a_contact_needs_its_source_and_a_source_needs_its_contact():
    from aicad.cards import Source
    from aicad.kits.wiring.cable_catalogue import JST_XH

    src = Source("a test catalogue", "its page", "typical")
    with pytest.raises(PartError, match="contact_source"):
        dataclasses.replace(JST_XH, contact="X-1")
    with pytest.raises(PartError, match="contact="):
        dataclasses.replace(JST_XH, contact_source=src)
    assert dataclasses.replace(JST_XH, contact="X-1", contact_source=src).contact == "X-1"


def test_a_belt_is_bought_by_its_length_in_the_bom_and_the_cut_list():
    """F1 Task 11 (the plotter's pack): a belt was a bought row, `GT2_6` x 2 with no length, and no cut row; and the
    assembly STEP drew every belt of one name with the first one's band. An open belt is stock by its length to cut
    (belt_ok's: its path and both clamps' engagement), a closed loop by its pitch length, each a cut-list row."""
    from aicad.kernel.fab_bom import bom_build
    from tests.mech.test_belt import Axis, Loop

    for model, desig, ends, stock in ((Axis(), "GT2_6 belt 634mm", "clamped: its engagement in the length",
                                       "gap: see GAPS.md"),
                                      (Loop(), "GT2_6 belt 240mm loop", "", "a closed loop of its pitch length")):
        r = build(model, checks=False)
        bom = bom_build(r, r.profile)
        [row] = [x for x in bom.rows if x.designation.startswith("GT2_6")]
        assert (row.kind, row.designation, row.qty) == ("stock", desig, 1), row
        rows, _, gaps = cut_rows(r, bom.row_of, r.profile)
        [cut] = [x for x in rows if x.designation == desig]
        assert (cut.id, cut.end_a, cut.end_b, cut.stock) == (row.id, ends, ends, stock), cut
        assert bool([g for g in gaps if desig in g.what]) == (stock == "gap: see GAPS.md"), gaps


def test_parts_of_one_length_cut_differently_are_two_rows_with_their_own_ids():
    """#180: the rows were grouped by designation alone and read from the first part, so another colour's id was
    overwritten and another part's access holes were left out."""
    from aicad.kernel.fab_bom import bom_build

    class Black(Extrusion):
        colour = "black"

    class Three(Assembly):
        def build(self):
            self.plain = Extrusion("HFS5-2040", length=400 * mm, ends=(None, None))
            self.black = Black("HFS5-2040", length=400 * mm, ends=(None, None)).at(0 * mm, 0 * mm, 50 * mm)
            self.tapped = Black("HFS5-2040", length=400 * mm, ends=("tap", None)).at(0 * mm, 0 * mm, 100 * mm)

    r = build(Three(), checks=False)
    assert r.ok, str(r)
    bom = bom_build(r, r.profile)
    rows, _, _ = cut_rows(r, bom.row_of, r.profile)
    plain, black = (bom.row_of[f"three.{k}"].id for k in ("plain", "black"))
    assert plain != black == bom.row_of["three.tapped"].id
    assert [(c.id, c.end_a[:6], c.note) for c in rows] == [(plain, "none", ""), (black, "none", ""),
                                                           (black, "M5 tap", "")], rows
