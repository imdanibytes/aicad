"""The catalog for the hole vocabulary (M6a Task 1, spec §2): head types and pitches on Bolt, ISO 10642 flat
heads, counterbores, inserts' minimum walls, shafts and panel parts, each value from its cited source, and lookup()
finding them while a bare size still means the socket head."""
import json
import re

import pytest

import aicad
from aicad import (BEARING_608, D_SHAFT_6, JACK_712A, M2_5, M2_5_HEATSET, M3, M3_FLAT, M3_HEATSET, M4, M4_FLAT,
                   M4_HEATSET, M5, M5_FLAT, M6, M6_FLAT, PANEL_M8, PANEL_M12, SHAFT_1_4, UNC1_4_20, UNC3_8_16,
                   UNC6_32, Bolt, Box, Holes, Insert, Part, PanelPart, Shaft, clearance, deg, inch, mm)
from aicad.catalog import CatalogError, counterbore
from aicad.library.catalogue_search import lookup
from aicad.catalog.data import WOOD_SCREWS
from aicad.core.graph import ModelError
from aicad.core.part_joints import mate
from aicad.profile import Profile


def test_every_existing_bolt_is_a_socket_head_with_its_coarse_pitch():
    pitches = {M2_5: 0.45 * mm, M3: 0.5 * mm, M4: 0.7 * mm, M5: 0.8 * mm, M6: 1.0 * mm,
               UNC6_32: inch / 32, UNC1_4_20: inch / 20, UNC3_8_16: inch / 16}
    for bolt, pitch in pitches.items():
        if bolt is UNC6_32:  # the wall plate screw: ASME B18.6.3's oval countersunk head, as it is sold
            assert bolt.head == "oval" and bolt.head_angle == 82 * deg, bolt
        else:
            assert bolt.head == "socket" and bolt.head_angle is None, bolt
        assert bolt.pitch.value == pytest.approx(pitch.value), bolt


@pytest.mark.parametrize("bolt, d, dk, k, pitch", [
    (M3_FLAT, 3, 6.72, 1.86, 0.5), (M4_FLAT, 4, 8.96, 2.48, 0.7), (M5_FLAT, 5, 11.2, 3.1, 0.8),
    (M6_FLAT, 6, 13.44, 3.72, 1.0),
])
def test_the_iso_10642_flat_heads(bolt, d, dk, k, pitch):
    assert (bolt.d, bolt.head_d, bolt.head_h, bolt.pitch) == (d * mm, dk * mm, k * mm, pitch * mm)
    assert bolt.head == "flat" and bolt.head_angle == 90 * deg
    assert bolt.standard == "ISO 10642" and "fasten.it" in bolt.source


def test_a_flat_head_takes_its_sizes_clearances():
    assert clearance(M3_FLAT, "normal", Profile()) == clearance(M3, "normal", Profile())


@pytest.mark.parametrize("args, message", [
    (dict(head="dome"), "head must be one of socket, flat"),
    (dict(head="flat"), "a countersunk (flat or oval) head gives head_angle"),
    (dict(head_angle=90 * deg), "a countersunk (flat or oval) head gives head_angle"),
    (dict(head="flat", head_angle=200 * deg), "between 0 and 180deg"),
    (dict(pitch=0 * mm), "pitch must be positive"),
])
def test_a_bolt_of_your_own_is_checked(args, message):
    given = dict(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=2 * mm, nut_af=4 * mm, nut_h=1.6 * mm)
    with pytest.raises(CatalogError, match=re.escape(message)) as exc:
        Bolt(**{**given, **args})
    assert exc.value.code == "bad-feature-args"


def test_counterbores_are_din_974_and_machinerys_handbook():
    for bolt, d in ((M2_5, 5.4), (M3, 6.0), (M4, 8.0), (M5, 10.0), (M6, 11.0)):
        diameter, source = counterbore(bolt)
        assert diameter == d * mm, bolt
        assert "DIN 974-1" in source and "noramark" in source
    low = Bolt(name="M3_LOW", d=3 * mm, head_d=5.5 * mm, head_h=1.65 * mm, nut_af=5.5 * mm, nut_h=2.4 * mm)
    assert counterbore(low)[0] == 6.0 * mm  # a socket head of a catalog size
    assert counterbore(M3_FLAT) is None and counterbore(UNC1_4_20) is None and counterbore(UNC6_32) is None


def test_inserts_carry_their_minimum_wall_and_source_with_their_holes_unchanged():
    assert (M3_HEATSET.hole_d, M3_HEATSET.depth, M3_HEATSET.min_wall) == (4.0 * mm, 5.7 * mm, 1.6 * mm)
    assert (M4_HEATSET.hole_d, M4_HEATSET.depth, M4_HEATSET.min_wall) == (5.6 * mm, 8.1 * mm, 2.1 * mm)
    assert (M2_5_HEATSET.hole_d, M2_5_HEATSET.depth, M2_5_HEATSET.min_wall) == (3.5 * mm, 4.0 * mm, 1.6 * mm)
    assert "3djake" in M3_HEATSET.source and "3djake" in M4_HEATSET.source
    assert Insert(name="M2_HEATSET", bolt=M2_5, hole_d=3.2 * mm, depth=4 * mm).min_wall is None


def test_the_shafts():
    assert (D_SHAFT_6.d, D_SHAFT_6.flat) == (6 * mm, 4.5 * mm) and "PTV09" in D_SHAFT_6.source
    assert (SHAFT_1_4.d, SHAFT_1_4.flat) == (0.25 * inch, None) and "amplifiedparts" in SHAFT_1_4.source
    with pytest.raises(CatalogError, match="flat must be between 0 and d"):
        Shaft(name="BAD", d=5 * mm, flat=5 * mm, source="mine")


def test_the_panel_parts():
    assert (PANEL_M8.thread, PANEL_M8.hole_d, PANEL_M8.flat) == ("M8x0.5", 8.2 * mm, 7.1 * mm)
    assert (PANEL_M8.panel_min, PANEL_M8.panel_max) == (2 * mm, 4 * mm)
    assert (PANEL_M12.thread, PANEL_M12.hole_d, PANEL_M12.flat) == ("M12x1", 12.2 * mm, None)
    assert (PANEL_M12.panel_min, PANEL_M12.panel_max) == (0 * mm, 4.5 * mm)
    assert (JACK_712A.thread, JACK_712A.hole_d, JACK_712A.panel_max) == (None, 0.313 * inch, 0.125 * inch)
    assert "pepperl-fuchs" in PANEL_M8.source and "digikey" in JACK_712A.source
    with pytest.raises(CatalogError, match="panel_min is over panel_max"):
        PanelPart(name="BAD", thread=None, hole_d=8 * mm, panel_min=3 * mm, panel_max=2 * mm, source="mine")


def test_lookup_finds_the_new_items():
    assert lookup("m3 flat") == [M3_FLAT]
    assert lookup("M3_FLAT") == [M3_FLAT]
    assert lookup("countersunk") == [M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT,
                                     *[w for w in WOOD_SCREWS if w.head == "countersunk"]]
    assert lookup("d shaft") == [D_SHAFT_6]
    # D1: "shaft" also finds the bought-in shaft couplers, linear shafts (rods) and shaft supports, by their aliases
    # R1 Task 2: and Misumi's clamping couplers
    assert [i.name for i in lookup("shaft")] == ["D_SHAFT_6", "SHAFT_1_4", "COUPLER_5X8", "COUPLER_5X5",
                                                 "COUPLER_6_35X8", "COUPLER_SLIT_20_6_35X8", "COUPLER_SLIT_25_6_35X8",
                                                 "COUPLER_SLIT_25_6_35X10", "COUPLER_SLIT_25_8X10",
                                                 "COUPLER_OLDHAM_20_6_35X8", "COUPLER_OLDHAM_25_6_35X10",
                                                 "COUPLER_JAW_20B_6_35X8", "COUPLER_JAW_20R_6_35X8", "ROD3", "ROD4",
                                                 "ROD5", "ROD6", "ROD8", "ROD10", "ROD12", "ROD13", "ROD15", "ROD16",
                                                 "ROD20", "ROD25", "ROD30", "ROD35", "ROD40", "ROD50", "SK8", "SK10", "SK12"]
    assert lookup("panel") == [PANEL_M8, PANEL_M12, JACK_712A]
    assert [i.name for i in lookup("jack")] == ["JACK_712A", "DC_JACK_55_21"]  # fab gaps 2026-11-07: a board's too


def test_a_bare_size_and_bolt_still_mean_the_socket_heads():
    assert lookup("m3") == [M3, M3_HEATSET]
    assert not {M3_FLAT, M4_FLAT} & set(lookup("bolt") + lookup("screw") + lookup("nut"))


def test_aicad_catalog_prints_the_new_fields_of_the_new_items(capsys):
    from aicad.cli import main

    assert main(["catalog", "m3 flat"]) == 0
    line = capsys.readouterr().out.splitlines()[0]
    assert line.startswith("bolt M3_FLAT  d=3mm head_d=6.72mm head_h=1.86mm nut_af=5.5mm nut_h=2.4mm head=flat "
                           "head_angle=90deg source=")
    assert main(["catalog", "D_SHAFT_6", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["kind"] == "shaft" and item["d"] == {"value": 6.0, "unit": "mm"} and item["flat"]["value"] == 4.5
    assert main(["catalog", "PANEL_M8", "--json"]) == 0
    [item] = json.loads(capsys.readouterr().out)["items"]
    assert item["kind"] == "panel_part" and item["thread"] == "M8x0.5" and item["panel_max"]["value"] == 4.0


def test_aicad_catalog_prints_iso_273_per_fit_with_its_aliases(capsys):
    """Minor 1: the catalog line leads with hole.clearance's sizes, ISO 273 as drilled, per fit with its aliases,
    and says what FDM adds; the probe read "close 3.0" (clearance()'s) and could not find M2.5's fine 2.7mm."""
    from aicad.cli import main

    assert main(["catalog", "M2.5"]) == 0
    line = capsys.readouterr().out.splitlines()[0]
    assert ("hole.clearance close/fine/H12=2.7mm normal/medium/free/H13=2.9mm loose/coarse/H14=3.1mm (ISO 273, as "
            "drilled; on an FDM part hole.clearance adds [fits] hole 0.2mm)") in line
    assert main(["catalog", "M2.5", "--json"]) == 0
    item = json.loads(capsys.readouterr().out)["items"][0]
    assert item["hole_clearance"]["close"] == {"value": 2.7, "unit": "mm"}
    assert item["hole_allowance"] == {"value": 0.2, "unit": "mm"} and "clearance" in item  # the old key kept


def test_lookup_finds_the_barrel_jack_by_what_it_is_called():
    """P3: a DC barrel jack is found as one: the panel's (fab gaps 2026-11-07: and a board's own, its socket)."""
    for query in ("dc jack", "barrel jack", "barrel", "dc barrel jack", "power jack"):
        got = lookup(query)
        assert got[0] == JACK_712A and {i.name for i in got[1:]} <= {"DC_JACK_55_21", "DC_PLUG_55_21"}, query


def test_each_panel_parts_catalog_line_says_what_it_is(capsys):
    from aicad.cli import main

    assert main(["catalog", "panel"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("panel_part PANEL_M8 (a Pepperl+Fuchs M8 sensor connector's panel cutout)")
    assert lines[1].startswith("panel_part PANEL_M12 (a Pepperl+Fuchs M12 sensor connector's panel cutout)")
    assert lines[2].startswith("panel_part JACK_712A (a Switchcraft 712A DC barrel jack)")


def test_the_new_items_are_exported_from_aicad():
    for name in ("M3_FLAT", "M4_FLAT", "M5_FLAT", "M6_FLAT", "D_SHAFT_6", "SHAFT_1_4", "PANEL_M8", "PANEL_M12",
                 "JACK_712A", "Shaft", "PanelPart"):
        assert name in aicad.__all__ and getattr(aicad, name) is not None, name


class Lid(Part):
    bolt: Bolt = M3_FLAT

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 3 * mm)
        self.holes = Holes(3.4 * mm).through(self.base.top)
        self.port("mount", self.base.top, hardware=self.bolt)


class Boss(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("mount", self.base.top, hardware=M3_HEATSET)


def test_a_flat_head_mates_the_insert_of_its_thread():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Lid()
            mate(self.boss.mount, self.lid.mount)

    assert len(Assy().record().mates) == 1


def test_a_flat_head_of_another_thread_is_still_a_port_mismatch():
    class Assy(Part):
        def build(self):
            self.boss = Boss()
            self.lid = Lid(bolt=M4_FLAT)
            mate(self.boss.mount, self.lid.mount)

    with pytest.raises(ModelError) as exc:
        Assy().record()
    assert exc.value.code == "port-mismatch"
