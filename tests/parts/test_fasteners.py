"""Pivot hardware and the grip (hardware spec §2): the sourced catalogue (hex bolts, nuts and washers from
`aicad.fastener`; shoulder bolts, Chicago screws, rivets, sleeves), `Pivot` laying a stack out along an axis, `grip`/`grips` reading it from the build,
the grip rules' messages, and the fab pack's BOM listing the placed hardware once."""
import pytest

from aicad import M8, Assembly, Box, Holes, Part, build, grip_ok, grips_ok, hole, mm, no_interference
from aicad.library.catalogue_search import lookup
from aicad.kernel.fab_bom import bom_rows
from aicad import fastener
from aicad.fastener import FastenerError
from aicad.fastener import nut, screw as hex_bolt, washer
from aicad.parts import (SHOULDER_BOLTS, BlindRivet, ChicagoScrew, Nut, Pivot, Screw, ShoulderBolt, Sleeve, SolidRivet,
                         Washer, shoulder_bolt)
from aicad.parts import grip_rules as gr
from aicad.parts.data import PartError
from aicad.profile import Profile


# --- the catalogue --------------------------------------------------------------------------------------------------

def test_the_tables_hold_m3_to_m10_with_their_sources():
    for size in ("M3", "M4", "M5", "M6", "M8", "M10"):
        for std in ("ISO 4014", "ISO 4017"):
            assert hex_bolt(f"{std} {size}").name == f"{std} {size}"
        for std in ("ISO 4032", "ISO 7040"):
            assert nut(f"{std} {size}").name == f"{std} {size}"
        for std in ("ISO 7089", "ISO 7093-1"):
            assert washer(f"{std} {size[1:]}").name == f"{std} {size[1:]}"
    b = hex_bolt("ISO 4014 M8")
    assert (b.form.af, b.head_h, b.thread_length, b.pitch) == (13, 5.3 * mm, 22 * mm, 1.25 * mm)
    assert b.lengths == (40.0, 45.0, 50.0, 55.0, 60.0, 65.0, 70.0, 80.0)  # ISO 4014's own range on its series
    assert (b.b(125), b.b(130), b.b(210), hex_bolt("ISO 4014 M6").lengths[-1]) == (22, 28, 41, 60.0)
    assert hex_bolt("iso 4017 m8").thread_length is None
    n = nut("ISO 7040 M8")
    assert (n.height, n.s, n.m) == (9.5 * mm, 13 * mm, 6.44 * mm) and n.locking
    assert nut("ISO 4032 M8").height == 6.8 * mm
    assert (washer("ISO 7089 8").d2, washer("ISO 7089 M8").h, washer("ISO 7093 8").d2) == (16 * mm, 1.6 * mm, 24 * mm)
    s = shoulder_bolt("ISO 7379 10 M8")
    assert (s.shoulder, s.dk, s.k) == (10 * mm, 16 * mm, 7 * mm) and 40.0 in s.lengths
    for spec in (nut("ISO 4032 M8"), nut("ISO 7040 M8"), washer("ISO 7089 8"), *SHOULDER_BOLTS.values()):
        assert spec.source_text and "your own" not in spec.source_text, spec.name
    assert "iso-4014" in b.source.lower()


def test_an_unknown_size_names_the_sizes_there_are():
    with pytest.raises(FastenerError, match=r"ISO 4014 \(hexagon head bolt, part threaded\) lists M1.6, .*M8"):
        hex_bolt("ISO 4014 M7")


def test_a_length_off_the_stock_list_is_refused_naming_the_list():
    with pytest.raises(PartError, match=r"ISO 4014 M8 comes in 40, 45, .* 80mm \(longer to order: 85, 90, .*\), not 62mm"):
        Screw("ISO 4014 M8", length=62 * mm)


def test_lookup_finds_hardware_by_a_word_naming_it_and_m8_stays_the_cap_screw():
    assert {i.name for i in lookup("m8 nyloc")} == {"ISO 7040 M8"}
    assert "ISO 4014 M8" in {i.name for i in lookup("m8 hex bolt")}
    assert "ISO 7089 8" in {i.name for i in lookup("m8 washer")}
    assert {i.kind for i in lookup("shoulder bolt")} == {"shoulder_bolt"}
    assert M8 in lookup("m8") and not {i.kind for i in lookup("m8")} & {"hex_nut", "washer"}
    assert all(i.kind == "bolt" for i in lookup("bolt"))


@pytest.mark.parametrize("part", [
    Screw("ISO 4014 M8", length=80 * mm), Screw("ISO 4017 M3", length=10 * mm), Nut("ISO 7040 M8"),
    Washer("ISO 7093 10"), ShoulderBolt("ISO 7379 10 M8", length=40 * mm), ChicagoScrew("CHICAGO M5", length=12 * mm),
    SolidRivet("DIN 660 5", length=12 * mm), BlindRivet("ISO 15977 4.8", length=10 * mm),
    Sleeve("TUBE 12x1.5", length=53.4 * mm)])
def test_each_part_builds_with_its_ports(part):
    r = build(part, Profile(process="none"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    assert part.designation


# --- the grip rules -------------------------------------------------------------------------------------------------

def test_a_hex_bolt_needs_two_pitches_past_its_nut_and_names_the_stock_length():
    spec = hex_bolt("ISO 4017 M8")
    stack = gr.GripStack(nut=30.0, nut_h=9.5, last=30.0)
    v = gr.judge(spec, 40, stack)
    assert not v.ok and v.fits == 45.0
    assert "its thread runs 0.5mm past the nut (at least 2.5mm, two 1.25mm pitches)" in v.message
    assert v.message.endswith("ISO 4017 M8 x 45 fits, the shortest stock length that does")
    assert gr.judge(spec, 45, stack).ok
    long = gr.judge(spec, 60, stack)
    assert not long.ok and "it is long: ISO 4017 M8 x 45 fits too, 15mm shorter" in long.message


def test_a_part_threaded_pivot_bolt_keeps_its_thread_out_of_the_turning_layers():
    spec = hex_bolt("ISO 4014 M8")  # b 22
    stack = gr.GripStack(nut=58.85, nut_h=9.5, last=58.85, turning=55.55)
    assert gr.judge(spec, 80, stack, pivot=True).ok  # shank 58, past 55.55; thread from 58, under the nut at 58.85
    v = gr.judge(spec, 75, stack, pivot=True)
    assert not v.ok and "its plain shank (53mm) ends 2.55mm inside a layer that turns on it" in v.message
    one = gr.GripStack(nut=57.2, nut_h=9.5, last=57.2, turning=55.55)  # one washer less under the nut: nothing fits
    v = gr.judge(spec, 80, one, pivot=True)
    assert not v.ok and v.fits is None and "a washer more under the nut" in v.message
    assert gr.judge(spec, 80, one, pivot=False).ok is False  # its thread starts past the nut's face either way


def test_a_shoulder_is_longer_than_its_stack_by_the_play():
    spec = shoulder_bolt("ISO 7379 10 M8")
    stack = gr.GripStack(nut=40.0, nut_h=9.5, last=39.6, play=0.1)
    assert gr.judge(spec, 40, stack, pivot=True).ok
    v = gr.judge(spec, 40, gr.GripStack(nut=40.0, nut_h=9.5, last=40.3, play=0.1), pivot=True)
    assert not v.ok and "0.3mm shorter than the stack it passes" in v.message and v.fits == 45.0


def test_a_rivet_takes_its_grip_plus_its_closing_head():
    from aicad.parts import blind_rivet, rivet

    v = gr.judge(rivet("DIN 660 5"), 10, gr.GripStack(last=6.0))
    assert not v.ok and "6.5mm to 8mm" in v.message and v.fits == 14.0
    assert gr.judge(blind_rivet("ISO 15977 4.8"), 10, gr.GripStack(last=5.0)).ok
    v = gr.judge(blind_rivet("ISO 15977 4.8"), 10, gr.GripStack(last=7.0))
    assert not v.ok and "outside its 10mm length's range (4 to 6mm)" in v.message and v.fits == 12.0


# --- Pivot and the check from the build --------------------------------------------------------------------------

class Plate(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.b = Box(40 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.h = Holes(hole.clearance(M8)).through(self.b.top)


class Joint(Assembly):
    """Two 5mm plates 3mm apart on one M8 pivot (part threaded: its plain shank through the plates)."""

    fastener = "ISO 4014 M8"
    length = None
    nut_washers = "auto"

    def build(self):
        self.a = Plate().at(0 * mm, 0 * mm, 0 * mm)
        self.c = Plate().at(0 * mm, 0 * mm, 8 * mm)
        self.p = Pivot(self.fastener, layers=[(0 * mm, 5 * mm), (8 * mm, 13 * mm)], length=self.length,
                       nut_washers=self.nut_washers)

    def checks(self):
        yield from grips_ok(self)
        yield no_interference(self.p, self.a)
        yield no_interference(self.p, self.c)


def test_a_pivot_lays_out_its_washers_and_picks_the_length_that_fits():
    r = build(Joint(), Profile(process="cnc"))
    assert r.ok and all(c.passed for c in r.checks), [c.message for c in r.checks]
    assert {"washer_head", "washer_1", "washer_nut_1", "nut", "bolt"} <= set(r.built.children["p"].children)
    [g] = [c for c in r.checks if c.name == "grip(p.bolt)"]
    assert "ISO 4014 M8 x 40: grip 18.05mm (head face to nut face)" in g.message
    assert "p.washer_1 7.40 to 9.00" in g.message  # the gap's washer, centred, read along the axis
    assert abs(g.measured.value - 18.05) < 1e-6


class Short(Joint):
    """Three plates on a 40mm bolt, its shortest stock length: 45mm fits."""

    length = 40 * mm

    def build(self):
        self.a = Plate().at(0 * mm, 0 * mm, 0 * mm)
        self.c = Plate().at(0 * mm, 0 * mm, 8 * mm)
        self.e = Plate().at(0 * mm, 0 * mm, 16 * mm)
        self.p = Pivot(self.fastener, layers=[(0 * mm, 5 * mm), (8 * mm, 13 * mm), (16 * mm, 21 * mm)],
                       length=self.length)


def test_a_short_bolt_fails_from_the_build_and_names_the_fit():
    r = build(Short(), Profile(process="cnc"))
    [g] = [c for c in r.checks if c.name == "grip(p.bolt)"]
    assert not g.passed and "ISO 4014 M8 x 45 fits, the shortest stock length that does" in g.message, g.message


def test_a_fully_threaded_bolt_is_refused_as_a_pivot_naming_iso_4014():
    with pytest.raises(PartError, match=r"threaded to its head \(ISO 4017 M8\).*use ISO 4014"):
        Pivot("ISO 4017 M8", layers=[(0 * mm, 5 * mm), (8 * mm, 13 * mm)])
    stack = gr.GripStack(nut=16.4, nut_h=9.5, last=16.4, turning=14.7)
    assert not gr.judge(hex_bolt("ISO 4017 M8"), 30, stack, pivot=True).ok
    assert gr.judge(hex_bolt("ISO 4017 M8"), 30, stack, pivot=False).ok  # a clamping bolt may be threaded to its head


class Shoulder(Joint):
    fastener = "ISO 7379 10 M8"

    def build(self):
        self.a = Plate().at(0 * mm, 0 * mm, 0 * mm)
        self.c = Plate().at(0 * mm, 0 * mm, 8 * mm)
        self.p = Pivot(self.fastener, layers=[(0 * mm, 5 * mm), (8 * mm, 13 * mm)], washer=None)


def test_a_shoulder_pivot_seats_its_nut_on_the_shoulder():
    r = build(Shoulder(), Profile(process="cnc"))
    [g] = [c for c in r.checks if c.name == "grip(p.bolt)"]
    assert g.passed and "its 16mm shoulder is 2.95mm longer than the stack it passes" in g.message, g.message


def test_a_pivot_no_length_fits_is_refused_saying_why():
    class Thin(Joint):
        fastener = "ISO 4014 M8"
        nut_washers = 1

    r = build(Thin(), Profile(process="cnc"))
    assert not r.ok
    assert any(d.code == "bad-part" and "no stock length of ISO 4014 M8 fits" in d.message for d in r.diagnostics)


def test_grip_takes_a_fastener_only():
    with pytest.raises(Exception, match="grip takes a fastener part"):
        grip_ok(Plate())


def test_the_bom_lists_the_placed_hardware_once_with_standard_size_length_and_source():
    r = build(Joint(), Profile(process="cnc"))
    rows, _ = bom_rows(r, r.profile)
    bought = {row.designation: row for row in rows if row.kind == "bought"}
    assert bought["ISO 4014 M8 x 40, property class 8.8"].qty == 1
    assert bought["ISO 7040 M8 nyloc nut, property class 8"].qty == 1
    assert bought["ISO 7089 8 washer, 200 HV"].qty == 4
    assert "ISO-4014-2011" in bought["ISO 4014 M8 x 40, property class 8.8"].source
    fasteners = [row.designation for row in rows if row.kind == "fastener"]
    assert not any("M8" in f or "washers" in f for f in fasteners), fasteners  # not also an inferred bolt
    assert not any(row.kind == "stock" for row in rows)


class Clamped(Assembly):
    """Two plates face to face: their clearance holes in a run are a bolt and nut the fab pack infers."""

    pivot = True

    def build(self):
        self.a = Plate().at(0 * mm, 0 * mm, 0 * mm)
        self.c = Plate().at(0 * mm, 0 * mm, 5 * mm)
        if self.pivot:
            self.p = Pivot("ISO 4014 M8", layers=[(0 * mm, 5 * mm), (5 * mm, 10 * mm)])


class Bare(Clamped):
    pivot = False


def test_a_placed_bolt_is_not_also_a_bolt_inferred_from_its_holes():
    bare = build(Bare(), Profile(process="cnc"))
    rows, _ = bom_rows(bare, bare.profile)
    assert any(r.kind == "fastener" and "M8" in r.designation and r.qty == 1 for r in rows), rows  # inferred
    placed = build(Clamped(), Profile(process="cnc"))
    rows, _ = bom_rows(placed, placed.profile)
    assert not any(r.kind == "fastener" and "M8" in r.designation for r in rows), rows
    assert [r.designation for r in rows if r.kind == "bought" and "ISO 4014" in r.designation] == [
        "ISO 4014 M8 x 40, property class 8.8"]


# --- review fixes: the larger shoulders, a clamping Chicago screw's reach, two checked table cells ------------------

@pytest.mark.parametrize("name, washer_name, nut_name, tube", [
    ("ISO 7379 13 M10", "ISO 7089 14", "ISO 7040 M10", "TUBE 18x2"),
    ("ISO 7379 16 M12", "ISO 7089 16", "ISO 7040 M12", "TUBE 20x1.5")])
def test_the_13_and_16_shoulders_take_a_washer_a_nut_and_a_sleeve(name, washer_name, nut_name, tube):
    p = Pivot(name, layers=[(0 * mm, 10 * mm), (30 * mm, 40 * mm)], sleeves=(1,))
    assert (p.washer_spec.name, p.nut_spec.name, p.sleeve_spec.name) == (washer_name, nut_name, tube)
    assert p.washer_spec.d1.value > p.fastener.shoulder.value and p.sleeve_spec.bore > p.fastener.shoulder.value
    assert Pivot(name, layers=[(0 * mm, 10 * mm), (13 * mm, 23 * mm)]).sleeve_spec is None  # none asked, none looked up


def test_the_m12_to_m16_rows_are_the_standards():
    assert (washer("ISO 7089 12").d1, washer("ISO 7089 12").d2, washer("ISO 7089 12").h) == (13 * mm, 24 * mm, 2.5 * mm)
    assert (washer("ISO 7089 14").d2, washer("ISO 7089 16").d1, washer("ISO 7089 16").h) == (28 * mm, 17 * mm, 3 * mm)
    assert (washer("ISO 7093-1 12").d2, washer("ISO 7093 14").d2, washer("ISO 7093 16").d2) == (37 * mm, 44 * mm, 50 * mm)
    n = nut("ISO 7040 M12")
    assert (n.s, n.height, n.m, n.dw) == (18 * mm, 14.9 * mm, 10.37 * mm, 16.63 * mm)
    assert nut("ISO 4032 M12").height == 10.8 * mm
    # checked against the standards: ISO 7093-1 M5 is 1.0 thick (DIN 9021's 1.2 is another table); DIN 660 3's head 5.2
    from aicad.parts import rivet
    assert washer("ISO 7093 5").h == 1.0 * mm and rivet("DIN 660 3").dk == 5.2 * mm


def test_a_clamping_chicago_screws_post_leaves_its_screw_enough_thread():
    from aicad.parts import chicago_screw

    spec = chicago_screw("CHICAGO M4")
    v = gr.judge(spec, 12, gr.GripStack(last=40.0))  # 28mm short: past the barrel's 9.5mm thread
    assert not v.ok and "its screw cannot reach it" in v.message and v.fits == 35.0
    assert gr.judge(spec, 12, gr.GripStack(last=14.0)).ok
    v = gr.judge(spec, 12, gr.GripStack(last=19.0))  # 7mm short: 2.5mm of thread, under one d
    assert not v.ok and "its screw engages 2.5mm of the barrel's 9.5mm thread (at least one d, 4mm)" in v.message
    assert gr.fits(spec, gr.GripStack(last=13.0)) is None  # no post 2mm shorter
