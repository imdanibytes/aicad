"""Gearbox hardware (hardware-fits spec §5, third bullet): circlips DIN 471/472 with their grooves, lip seals DIN 3760
form A read against their bores and journals by `mech.fits_ok`, shims DIN 988, screw plugs DIN 908 with their DIN
7603 rings, a breather; each a sourced bought part, a BOM row by its designation."""
import math

import pytest

from aicad import Assembly, Box, Cylinder, Holes, Part, build, hole, joint, mm, thread
from aicad.library.catalogue_search import lookup
from aicad.core.graph import ModelError
from aicad.kernel.fab_bom import bom_rows
from aicad.kernel.measure_expr import measure
from aicad.kits import mech
from aicad.parts import (BREATHERS, CIRCLIPS, LIP_SEALS, SCREW_PLUGS, SEALING_RINGS, SHIMS, Breather, Circlip, LipSeal,
                         PartError, ScrewPlug, SealingRing, Shim, circlip, circlip_groove, lip_seal, screw_plug,
                         seal_od, sealing_ring, shim_for)
from aicad.profile import Profile


# --- the tables ----------------------------------------------------------------------------------------------------

def test_the_tables_read_their_sources():
    """Spot rows against the pages read: DIN 471 25 (Westfield), DIN 472 47 (fasten.it), DIN 908 M16x1.5."""
    c = circlip("DIN 471 25")
    assert (c.s.value, c.d2.value, c.m.value, c.n.value) == (1.2, 23.9, 1.3, 1.7) and c.external
    assert "westfieldfasteners" in c.d2.source.url
    c = circlip("DIN 472 47")
    assert (c.s.value, c.d2.value, c.m.value, c.n.value) == (1.75, 49.5, 1.85, 3.8) and not c.external
    p = screw_plug("DIN 908 M16x1.5")
    assert (p.dk.value, p.k.value, p.i.value, p.length.value, p.s.value) == (21, 3, 12, 15, 8)
    assert p.ring == "DIN 7603 A 16x20x1.5" and sealing_ring(p.ring).d2.value < p.dk.value
    s = lip_seal("25x40x7")
    assert s is lip_seal("DIN 3760 A 25x40x7") and s.HOUSING == "H8" and s.JOURNAL == "h11"


def test_a_seal_outside_is_pressed_by_iso_6194():
    assert seal_od(40) == (0.30, 0.15)
    assert seal_od(62) == (0.35, 0.20)
    with pytest.raises(Exception, match="up to 500mm"):
        seal_od(600)


def test_a_seal_speed_reads_its_shaft():
    s = lip_seal("15x26x7")
    assert s.surface_speed(1440) == pytest.approx(1.131, abs=1e-3)
    assert s.speed_ms == pytest.approx(14)


def test_a_shim_for_a_bearing_bore():
    assert shim_for(52 * mm, 25 * mm).name == "DIN 988 42x52"
    assert shim_for(35, 15).name == "DIN 988 25x35"
    with pytest.raises(PartError, match="aicad.parts has"):
        shim_for(53, 25)


def test_unknown_sizes_name_the_known():
    with pytest.raises(PartError, match="DIN 471 25"):
        circlip("DIN 471 26")
    with pytest.raises(PartError, match="DIN 3760 A 25x40x7"):
        lip_seal("25x41x7")


def test_a_shim_is_a_stock_thickness():
    assert Shim("DIN 988 42x52", s=0.5 * mm).designation == "DIN 988 42x52x0.5 shim ring, steel"
    with pytest.raises(PartError, match="not a stock thickness"):
        Shim("DIN 988 42x52", s=0.4 * mm)


def test_the_catalogue_finds_them_by_their_words():
    assert {i.name for i in lookup("circlip 25")} == {"DIN 471 25", "DIN 472 25"}
    assert [i.name for i in lookup("lip seal 25x40")] == ["DIN 3760 A 25x40x7"]
    assert "DIN 908 M16x1.5" in {i.name for i in lookup("drain plug m16")}
    assert any(i.name.startswith("GN 552.1") for i in lookup("breather"))
    assert not any(i.name.startswith(("DIN 471", "DIN 3760", "DIN 988", "DIN 908")) for i in lookup("m16"))


@pytest.mark.parametrize("part", [Circlip("DIN 471 25"), Circlip("DIN 472 47"), LipSeal("DIN 3760 A 25x40x7"),
                                  Shim("DIN 988 42x52", s=0.3 * mm), ScrewPlug("DIN 908 M16x1.5"),
                                  SealingRing("DIN 7603 A 16x20x1.5"), Breather()], ids=lambda p: type(p).__name__)
def test_each_builds_clean_as_bought(part):
    r = build(part, Profile(process="none"))
    loud = [d.message for d in r.diagnostics if d.level in ("warning", "error") and not d.suppressed_reason]
    assert r.ok and loud == []


def _box(r, expr):
    v = measure(r, expr)["value"]
    return [c["value"] for c in v["min"]] + [c["value"] for c in v["max"]]


def _volume(r, expr):
    return measure(r, expr)["value"]["value"]


# --- the groove ----------------------------------------------------------------------------------------------------

class GroovedShaft(Part):
    """A Ø25 shaft 40mm long, a DIN 471 groove at z 30 (its collar to the end 8.7mm)."""

    process = "turn"
    material = "steel"
    groove_z = 30.0

    def build(self):
        self.body = Cylinder(12.5 * mm, 40 * mm)
        circlip_groove(self, "groove", "DIN 471 25", z=self.groove_z * mm, end=40 * mm)


class Clipped(Assembly):
    def build(self):
        self.shaft = GroovedShaft()
        self.clip = Circlip("DIN 471 25")
        joint(self.shaft.groove_seat, self.clip.bottom)


def test_a_groove_is_turned_to_the_table_and_its_ring_sits_in_it():
    r = build(Clipped(), Profile(process="cnc"))
    assert r.ok, [d.message for d in r.diagnostics if d.level == "error"]
    box = _box(r, "clip.bbox")
    assert box[2] == pytest.approx(30, abs=1e-6) and box[5] == pytest.approx(31.2, abs=1e-6)  # s 1.2 in m 1.3
    assert box[3] - box[0] == pytest.approx(23.9 + 2 * 3.0, abs=1e-6)  # on the groove's floor, d2 23.9
    cut = math.pi * (12.5 ** 2 - 11.95 ** 2) * 1.3
    assert _volume(r, "shaft.volume") == pytest.approx(math.pi * 12.5 ** 2 * 40 - cut, rel=1e-5)


def test_a_groove_too_near_the_end_is_refused_with_n():
    class Near(GroovedShaft):
        groove_z = 37.5

    r = build(Near(), Profile(process="turn"))
    assert not r.ok
    assert any("asks at least n = 1.7mm" in d.message for d in r.diagnostics)


def test_a_bore_groove_cuts_outward():
    class Housing(Part):
        process = "turn"
        material = "steel"

        def build(self):
            self.body = Cylinder(35 * mm, 20 * mm)
            self.bore = Holes(47 * mm).through(self.body.top)
            circlip_groove(self, "groove", "DIN 472 47", z=5 * mm, end=0 * mm)

    class Rig(Assembly):
        def build(self):
            self.housing = Housing()

    r = build(Rig(), Profile(process="cnc"))
    assert r.ok
    full = math.pi * (35 ** 2 - 23.5 ** 2) * 20
    assert _volume(r, "housing.volume") == pytest.approx(full - math.pi * (24.75 ** 2 - 23.5 ** 2) * 1.85, rel=1e-5)


def test_the_groove_goes_in_build():
    with pytest.raises(ModelError, match="goes in the build"):
        circlip_groove(object(), "g", "DIN 471 25", z=0 * mm)


# --- a seal's fits -------------------------------------------------------------------------------------------------

class SealShaft(Part):
    process = "turn"
    material = "steel"
    journal_fit = "h11"

    def build(self):
        self.journal = Cylinder(12.5 * mm, 30 * mm)
        if self.journal_fit:
            self.fit(self.journal, self.journal_fit)


class SealCap(Part):
    process = "turn"
    material = "steel"
    bore_fit = "H8"

    def build(self):
        self.body = Cylinder(30 * mm, 10 * mm)
        self.seal_bore = Holes(40 * mm, depth=7 * mm).through(self.body.top)
        self.shaft_hole = Holes(26 * mm).through(self.body.top)
        if self.bore_fit:
            self.fit(self.seal_bore, self.bore_fit)


class SealRig(Assembly):
    shaft_kind = SealShaft
    cap_kind = SealCap

    def build(self):
        self.shaft = self.shaft_kind()
        self.cap = self.cap_kind().at(0 * mm, 0 * mm, 10 * mm)
        self.seal = LipSeal("25x40x7").at(0 * mm, 0 * mm, 13 * mm)

    def checks(self):
        yield mech.fits_ok(self)


def _fits(rig):
    r = build(rig, Profile(process="cnc"))
    [c] = [c for c in r.checks if c.name == "fits_ok"]
    return c


def test_a_seal_in_h8_on_an_h11_journal_passes():
    c = _fits(SealRig())
    assert c.passed, c.message
    assert ("seal's DIN 3760 A 25x40x7 outside ⌀40 (ISO 6194-1, +0.3/+0.15) in cap.seal_bore H8 (+0.039/0): an "
            "interference fit, 0.111 to 0.3mm tight") in c.message
    assert "shaft.journal ⌀25 h11 (0/-0.13) under seal's DIN 3760 A 25x40x7 lip: within h11" in c.message


def test_a_k6_journal_is_not_within_h11():
    class K6(SealShaft):
        journal_fit = "k6"

    c = _fits(type("Rig", (SealRig,), {"shaft_kind": K6})())
    assert not c.passed and "not within h11 (0/-0.13), which DIN 3760 asks" in c.message


def test_a_journal_with_no_fit_is_a_finding():
    class Bare(SealShaft):
        journal_fit = None

    c = _fits(type("Rig", (SealRig,), {"shaft_kind": Bare})())
    assert not c.passed and 'no fit declared: declare the journal\'s class, self.fit(self.<feature>, "h11")' in c.message


def test_a_seal_bore_with_no_class_is_a_finding():
    class Bare(SealCap):
        bore_fit = None

    c = _fits(type("Rig", (SealRig,), {"cap_kind": Bare})())
    assert not c.passed and 'which has no class: declare it, self.fit(self.<bore>, "H8")' in c.message


def test_a_loose_seal_bore_fails_the_press():
    class Loose(SealCap):
        bore_fit = "H11"  # +0.16/0 at 40: past the seal's +0.15, so it may sit loose

    c = _fits(type("Rig", (SealRig,), {"cap_kind": Loose})())
    assert not c.passed
    assert "in cap.seal_bore H11 (+0.16/0): a transition fit, 0.01mm clear to 0.3mm tight, not interference" in c.message


# --- plugs and the BOM ---------------------------------------------------------------------------------------------

class Wall(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 20 * mm)
        self.drain = Holes(hole.tapped(thread.metric("M16x1.5"))).through(self.body.top)
        self.vent = Holes(hole.tapped(thread.metric("M16x1.5")), at=[(20 * mm, 20 * mm)]).through(self.body.top)


class Sump(Assembly):
    def build(self):
        self.wall = Wall()
        self.ring = SealingRing("DIN 7603 A 16x20x1.5").at(0 * mm, 0 * mm, 20 * mm)
        self.plug = ScrewPlug("DIN 908 M16x1.5").at(0 * mm, 0 * mm, 21.5 * mm, axis="-z")
        self.breather = Breather().at(20 * mm, 20 * mm, 20 * mm, axis="-z")
        self.shim = Shim("DIN 988 42x52", s=0.3 * mm).at(60 * mm, 0 * mm, 20 * mm)
        self.seal = LipSeal("25x40x7").at(60 * mm, 60 * mm, 20 * mm)
        self.clip = Circlip("DIN 472 47").at(-60 * mm, 0 * mm, 20 * mm)


def test_each_is_a_bought_row_with_its_source():
    r = build(Sump(), Profile(process="cnc"))
    assert r.ok
    rows, gaps = bom_rows(r, r.profile)
    bought = {row.designation: row for row in rows if row.kind == "bought"}
    for name, where in (("DIN 908 M16x1.5 screw plug with collar, steel 5.8", "fasten.it"),
                        ("DIN 7603 A 16x20x1.5 sealing ring, copper", "fasten.it"),
                        ("Ganter GN 552.1-31-M16x1.5-100 breather cap, plastic, with its NBR seal", "ganternorm"),
                        ("DIN 988 42x52x0.3 shim ring, steel", "westfieldfasteners"),
                        ("DIN 3760 A 25x40x7 lip seal, NBR, steel insert, garter spring", "mercateo"),
                        ("DIN 472 47x1.75 retaining ring (bore), spring steel", "fasten.it")):
        assert bought[name].qty == 1 and where in bought[name].source, (name, bought[name].source)
    assert not [g for g in gaps if "no source" in g.what]


def test_the_plug_and_breather_are_found_threads_in_their_holes():
    """Drawn at their thread's major diameter, each is a found thread relation in its tapped hole: its zone explains
    the overlap with the hole's wall (no `parts-overlap`), and it engages its own least (`thread_least`, no
    `thread-engagement`); the plug clear of its ring."""
    from aicad import no_interference
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.related import of_kind

    class Checked(Sump):
        def checks(self):
            yield no_interference(self.ring, self.plug)

    r = build(Checked(), Profile(process="cnc"))
    assert all(c.passed for c in r.checks), [c.message for c in r.checks]
    found = {(rel.a.path, rel.b.path): rel.thread for rel in of_kind(evaluate(Checked()), "thread") if rel.found}
    assert set(found) == {("checked.plug", "checked.wall"), ("checked.breather", "checked.wall")}, found
    assert abs(found["checked.plug", "checked.wall"].length - 10.5) < 1e-6  # 12mm less the ring's 1.5
    assert not [d for d in r.diagnostics if d.code in ("parts-overlap", "thread-engagement")], r.diagnostics


def test_a_plug_short_in_its_hole_warns_thread_engagement():
    class Shallow(Assembly):
        def build(self):
            self.wall = Wall()
            self.plug = ScrewPlug("DIN 908 M16x1.5").at(0 * mm, 0 * mm, 25 * mm, axis="-z")  # 7mm in, under its 9

    [d] = [d for d in build(Shallow(), Profile(process="cnc")).diagnostics if d.code == "thread-engagement"]
    assert "shallow.plug engages 7.00mm of M16x1.5 in shallow.wall.drain, under the 9.00mm it needs (its own " \
           "least, 9mm)" in d.message, d.message


def test_every_table_row_is_sourced():
    for table in (CIRCLIPS, LIP_SEALS, SHIMS, SCREW_PLUGS, SEALING_RINGS, BREATHERS):
        for spec in table.values():
            assert spec.values() and all(getattr(v, "source", None) is not None for v in spec.values().values())
