"""Hardware, fits and buying spec §6 (task 7): cut-to-length orders that state the length, the maker's cut tolerance,
a ball screw's machined ends and the piece it is cut from; crimp contacts named by part number and wire range; clips'
bases in their specs, so their screws get a stock length by rule C."""
import dataclasses
from types import SimpleNamespace

import pytest

from aicad import Assembly, Pose, build, mm
from aicad.cards import Source
from aicad.errors import AicadError
from aicad.kernel.fab_cuts import cut_rows
from aicad.kits.mech import MGN12, BallScrew, Rail
from aicad.cables.catalogue import TERMINALS, CrimpContact
from aicad.kits.mech.catalogue.data import RAILS
from aicad.parts.data import PartError
from aicad.kits.mech.catalogue.screw_data import BALL_SCREWS
from aicad.kits.mech.catalogue.stock_data import CutStock


class Axis(Assembly):
    def build(self):
        self.rails = Rail("MGN12", 500 * mm).at_each([Pose(0 * mm, y * mm, 0 * mm) for y in (-50, 50)])
        self.screw = BallScrew("SFU1204", length=428 * mm)


@pytest.fixture(scope="module")
def axis():
    r = build(Axis(), checks=False)
    assert r.ok
    return r


# --- cut-to-length orders --------------------------------------------------------------------------------------------


def test_every_catalogue_rail_and_ball_screw_has_a_sourced_order():
    for spec in [*RAILS.values(), *BALL_SCREWS.values()]:
        cut = spec.cut
        assert isinstance(cut, CutStock), spec.name
        for q in (cut.longest, cut.minus, cut.plus):
            assert q.source.kind in ("maker", "typical") and q.source.url, (spec.name, q.source)
    assert RAILS["MGN12"].cut.longest.value == 2000 and RAILS["MGN9"].cut.longest.value == 1200
    assert RAILS["HGR20"].cut.longest.value == 4000
    assert BALL_SCREWS["SFU1204"].cut.longest.value == 500 and BALL_SCREWS["SFU2005"].cut.longest.value == 2000
    assert BALL_SCREWS["SFU1204"].cut.machined == "ends" and RAILS["MGN12"].cut.machined == ""


def test_a_rails_order_states_its_length_tolerance_and_stock(axis):
    rows, diags, gaps = cut_rows(axis, {}, axis.profile)
    [r] = [r for r in rows if r.designation == "MGN12 rail 500mm"]
    assert r.stock == "order cut to 500mm +1/-2mm (HIWIN); one piece of HIWIN MGN12 rail (longest 2000mm)", r.stock
    assert not [g for g in gaps if "stock length" in g.what], gaps
    assert not [d for d in diags if d.code == "fab-stock-length"]


def test_a_ball_screws_order_names_its_ends_by_their_support_units_shapes(axis):
    rows, _, _ = cut_rows(axis, {}, axis.profile)
    [s] = [r for r in rows if r.designation == "SFU1204 ball screw 428mm"]
    assert s.stock == ("order cut to 428mm ±1mm (typical), ends machined BF10 (THK shape K) at end a, BK10 (THK "
                       "shape J) at end b; one piece of THK C7 SFU1204 (longest 500mm)"), s.stock
    assert s.end_a.startswith("BF10: K") and s.end_b.startswith("BK10: J")


def test_a_cut_past_the_makers_longest_piece_is_a_finding():
    short = dataclasses.replace(MGN12, cut=dataclasses.replace(MGN12.cut, longest=150 * mm))

    class Long(Assembly):
        def build(self):
            self.r = Rail(spec=short, length=200 * mm)

    r = build(Long(), checks=False)
    rows, diags, _ = cut_rows(r, {}, r.profile)
    [d] = [d for d in diags if d.code == "fab-stock-length"]
    assert "longer than HIWIN's longest MGN12 rail, 150mm" in d.message and "joined end to end" in d.message
    [row] = rows
    assert "longer than HIWIN's longest MGN12 rail (150mm): see the finding" in row.stock


def test_a_rail_with_no_order_is_still_a_gap():
    bare = dataclasses.replace(MGN12, cut=None)

    class Bare(Assembly):
        def build(self):
            self.r = Rail(spec=bare, length=200 * mm)

    r = build(Bare(), checks=False)
    rows, _, gaps = cut_rows(r, {}, r.profile)
    assert rows[0].stock == "gap: see GAPS.md"
    assert [g.what for g in gaps] == ["MGN12 rail 200mm: the stock length it is cut from is not in its spec"]


def test_a_cut_stock_refuses_a_negative_tolerance_and_writes_a_symmetric_one():
    with pytest.raises(AicadError, match="minus"):
        CutStock("X", 100 * mm, -1 * mm, 1 * mm)
    with pytest.raises(AicadError, match="longest"):
        CutStock("X", 0 * mm, 1 * mm, 1 * mm)
    assert CutStock("X", 100 * mm, 0.5 * mm, 0.5 * mm).tolerance == "±0.5mm"
    assert CutStock("X", 100 * mm, 2 * mm, 1 * mm).tolerance == "+1/-2mm"


# --- crimp contacts ---------------------------------------------------------------------------------------------------


def test_the_jst_housings_name_their_contacts_with_wire_ranges():
    xh, vh, ph = TERMINALS["JST_XH"], TERMINALS["JST_VH"], TERMINALS["JST_PH"]
    assert [c.part for c in xh.contacts] == ["SXH-001T-P0.6", "SXH-002T-P0.6"]
    assert [c.part for c in vh.contacts] == ["SVH-21T-P1.1", "SVH-41T-P1.1"]
    assert [c.part for c in ph.contacts] == ["SPH-002T-P0.5S"]
    assert xh.contacts[0].wire == (0.08, 0.33) and vh.contacts[1].wire == (0.5, 1.25)
    for c in (*xh.contacts, *vh.contacts, *ph.contacts):
        assert c.source.kind == "maker" and c.source.url
    assert "SXH-001T-P0.6 (AWG 28 to 22" in xh.extra()["contact"]


def test_a_contact_is_chosen_by_the_cables_core():
    xh, vh = TERMINALS["JST_XH"], TERMINALS["JST_VH"]
    assert xh.contact_for(0.14)[0].part == "SXH-001T-P0.6"  # CF9_3X014
    assert xh.contact_for(0.06)[0].part == "SXH-002T-P0.6"
    assert xh.contact_for(0.5)[0] is None
    assert vh.contact_for(0.5)[0].part == "SVH-21T-P1.1"  # both take 0.5mm²: the one centred nearer
    assert vh.contact_for(1.0)[0].part == "SVH-41T-P1.1"
    assert vh.contact_for(0.326)[0].part == "SVH-21T-P1.1"  # AWG 22's own section: JST prints it 0.33mm²
    assert vh.contact_for(None)[0] is None and len(vh.contact_for(None)[1]) == 2


def test_a_crimp_contact_needs_a_part_a_range_and_a_source():
    src = Source("a test catalogue", "its page", "typical")
    with pytest.raises(PartError, match="part number"):
        CrimpContact("", (0.1, 0.2), src)
    with pytest.raises(PartError, match="low <= high"):
        CrimpContact("X-1", (0.3, 0.2), src)
    with pytest.raises(PartError, match="Source"):
        CrimpContact("X-1", (0.1, 0.2), "its page")
    with pytest.raises(PartError, match="contacts is a tuple"):
        dataclasses.replace(TERMINALS["JST_XH"], contacts=("SXH-001T-P0.6",))


def _cable(path, spec, terms):
    return SimpleNamespace(path=path, spec=spec, source=None, terminal_at=lambda i: terms[i])


def _contacts(monkeypatch, cables):
    import aicad.cables.cable as cables_mod
    from aicad.core.units import Quantity
    from aicad.kernel.fab_cuts import _contacts as contacts

    monkeypatch.setattr(cables_mod, "model_cables", lambda part: cables)
    records = {c.path: {"terminal a count": Quantity(1, "count"), "terminal b count": Quantity(1, "count")}
               for c in cables}
    return contacts(SimpleNamespace(built=SimpleNamespace(part=None)), records)


def test_the_cut_list_names_each_cables_contact_and_a_wire_outside_is_a_finding(monkeypatch):
    from aicad.cables.catalogue import CABLES

    xh, vh = TERMINALS["JST_XH"], TERMINALS["JST_VH"]
    rows, gaps, diags = _contacts(monkeypatch, [
        _cable("m.limit", CABLES["CF9_3X014"], (xh, xh)),
        _cable("m.motor", CABLES["CF9_4X05"], (vh, None)),
        _cable("m.lead", CABLES["LEAD_17HS19"], (None, vh)),  # its core section unpublished
        _cable("m.fat", CABLES["CF10_4G15C"], (xh, None)),  # 1.5mm² into an XH: no contact takes it
    ])
    named = {r.designation: r.note for r in rows}
    assert named["SXH-001T-P0.6"].startswith("crimp contact for JST_XH (AWG 28 to 22, 0.08 to 0.33mm²), x 2 housings")
    assert named["SVH-21T-P1.1"].startswith("crimp contact for JST_VH (AWG 22 to 18")
    assert "by its wire (the cable's core section is unpublished)" in named["SVH-21T-P1.1 or SVH-41T-P1.1"]
    assert not gaps
    [d] = diags
    assert d.code == "fab-contact-wire" and d.path == "m.fat" and "1.5mm² cores (CF10_4G15C)" in d.message
    assert "SXH-001T-P0.6 takes AWG 28 to 22" in d.message


def test_a_housing_with_no_contact_is_still_a_gap(monkeypatch):
    from aicad.cables.catalogue import CABLES

    bare = dataclasses.replace(TERMINALS["JST_XH"], contacts=())
    rows, gaps, _ = _contacts(monkeypatch, [_cable("m.limit", CABLES["CF9_3X014"], (bare, None))])
    assert not rows
    assert [g.what for g in gaps] == [("JST_XH: its crimp contact's part number is not in aicad's catalogue "
                                       "(1 housing used)")]
    assert "CrimpContact(" in gaps[0].fill


# --- clips: the base at the hole ------------------------------------------------------------------------------------


def test_the_catalogue_clips_bases_give_their_screws_a_stock_length():
    from aicad.cables.clip_catalogue import clip
    from aicad.cables.clip_rules import bought, mount_plan

    for name, t in (("HT_MB3A", 1.2), ("HT_MB4A", 1.5), ("HT_MB3APT_A", 1.2)):
        spec = clip(name)
        assert spec.base.value == t and spec.base.typical and spec.base.source.url, name
    spec = clip("HT_MB4A")
    blind = mount_plan(spec, "screw", None, "cnc", 20.0)  # a blind M3 tap, 6mm deep
    [(_, item, _, why)] = [b for b in bought(spec, blind) if b[0] == "screw"]
    assert item == "M3x6" and "length to suit" not in why, why
    assert "any base from 0 to 3mm" in why and "ClipSpec.with_base" in why, why
    # a measured base (`with_base`) is the author's: no typical range is said
    [(_, item, _, why)] = [b for b in bought(spec.with_base(2 * mm), blind) if b[0] == "screw"]
    assert item == "M3x8" and "any base from" not in why, (item, why)


def test_a_catalogue_clip_screw_is_a_stock_length_in_the_bom():
    from aicad import xyz
    from aicad.kernel.fab_screws import clip_screws
    from aicad.parts import Clip
    from tests.test_f1_screws import Block

    class One(Assembly):
        def build(self):
            self.base = Block()
            self.a = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=10 * mm, y=10 * mm), along="x", fix="screw")

    r = build(One(), checks=False)
    [c] = clip_screws(r.built)
    assert c.length == 6.0 and c.source == "derived", c


# --- hardware in the cut list: a bolt is bought by its size, a sleeve is cut from tube ------------------------------


def test_hardware_sold_by_size_is_no_cut_row_and_a_sleeve_is_cut_from_its_tube():
    from aicad.parts import DowelPin, Pivot

    class Hinge(Assembly):
        def build(self):
            self.p = Pivot("ISO 4014 M8", layers=[(0 * mm, 5 * mm), (30 * mm, 35 * mm)], sleeves=(1,))
            self.pin = DowelPin("ISO 8734 6", length=20 * mm).at(40 * mm, 0 * mm, 0 * mm)

    r = build(Hinge(), checks=False)
    assert r.ok
    rows, _, gaps = cut_rows(r, {}, r.profile)
    assert not [g for g in gaps if "stock length" in g.what], gaps
    assert not [row for row in rows if "ISO 4014" in row.designation or "ISO 8734" in row.designation], rows
    [s] = rows
    assert s.designation.startswith("spacer sleeve, steel tube 12 x 1.5 (EN 10305-1), cut ")
    assert s.stock.startswith("cut from steel tube 12 x 1.5 (EN 10305-1), sold by the 6m length"), s.stock
