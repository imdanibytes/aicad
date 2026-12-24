"""Thread-forming screws for plastics (hardware spec §5): the sourced PT sizes and EJOT's design table by plastic,
`hole.pilot(screw, "forming", material=, wall=)` sizing the pilot, the boss's wall check and the engagement from it,
the fab pack finding such a screw and naming it with its stock length, and the `mould-boss-sink` lint."""
import pytest

from aicad import M3, Assembly, Cylinder, Extrude, Holes, Part, Sketch, build, hole, mm, xyz
from aicad.library.catalogue_search import lookup
from aicad.hole import HoleError
from aicad.hole.checks import fitting_length, min_engagement, stock_lengths
from aicad.kernel.fab_bom import bom_rows
from aicad.parts import PLASTIC_SCREWS, PT_BOSS, PT_K25, PT_K30, boss, plastic_of, plastic_screw, sinks
from aicad.parts.bought import PartError
from aicad.profile import Profile

MOULD = Profile(process="mould", material="abs")


def test_the_sizes_and_the_table_with_their_sources():
    assert (PT_K30.d, PT_K30.pitch, PT_K30.head_d, PT_K30.head_h) == (3 * mm, 1.34 * mm, 5.6 * mm, 1.3 * mm)
    assert PT_K25.pitch.typical and not PT_K30.pitch.typical
    assert PT_K30.head_h.typical and "WN 1452" in PT_K30.head_h.source.note  # which head block is the pan head: unread
    assert plastic_screw("pt k30") is PT_K30 and PT_K30.kind == "bolt" and PT_K30.nut_h is None
    assert PT_K30.lengths[0] == 4.5 and 10.0 in PT_K30.lengths and stock_lengths(PT_K30) == PT_K30.lengths
    assert PT_BOSS["ABS"] == (0.8, 2.0, 2.0) and PT_BOSS["PA 6"] == (0.75, 1.85, 1.7)
    assert PT_BOSS["PC"] == (0.85, 2.5, 2.2)
    assert {i.name for i in lookup("plastite")} == set(PLASTIC_SCREWS)
    assert PT_K30.designation_for(10) == "PT K30x10 (EJOT WN 1452 pan head)"
    with pytest.raises(PartError, match="aicad.parts has PT_K22"):
        plastic_screw("PT K33")


def test_boss_by_the_plastic():
    b = boss(PT_K30, "abs")
    assert (b.plastic, b.pilot, b.outside, b.engagement, b.wall) == ("ABS", pytest.approx(2.4), 6.0, 6.0,
                                                                     pytest.approx(1.8))
    assert plastic_of("pa66") == "PA 6.6" and plastic_of("pc") == "PC" and plastic_of("PA 6-GF30") == "PA 6-GF30"
    assert boss(M3, "pa").pilot == pytest.approx(2.25)
    with pytest.raises(PartError, match="no thread-forming screw design figures for 'steel'"):
        plastic_of("steel")
    assert sinks(1.8, 2.0) and not sinks(1.2, 2.0)


def test_hole_pilot_reads_the_table():
    spec = hole.pilot(PT_K30, "forming", material="pa", wall=2 * mm)
    assert spec.segments[0].d.value == pytest.approx(2.25) and spec.plastic == "PA 6" and spec.wall == 2 * mm
    assert spec.checks[0].kind == "pilot wall" and spec.checks[0].minimum.value == pytest.approx((5.55 - 2.25) / 2)
    least, why = min_engagement(spec)
    assert least.value == pytest.approx(5.1) and "1.7·d in PA 6" in why
    assert str(spec) == "hole.pilot(PT_K30, kind='forming', material='pa', wall=2*mm)"
    assert "engagement: at least 5.1mm" in spec.explain(process="mould")
    plain = hole.pilot(M3, "forming")  # as before: 0.8·d, 2·d engaged, a 0.5·d wall
    assert plain.segments[0].d.value == pytest.approx(2.4) and plain.plastic is None
    assert min_engagement(plain)[0] == 6 * mm and plain.checks[0].minimum == 1.5 * mm
    assert hole.pilot(PT_K30, "forming").plastic == "ABS"  # a PT screw alone: EJOT's ABS row
    with pytest.raises(HoleError, match="material= sizes a thread-forming screw's boss"):
        hole.pilot(M3, "machine", material="abs")
    with pytest.raises(HoleError, match="no thread-forming screw design figures"):
        hole.pilot(PT_K30, "forming", material="steel")
    with pytest.raises(HoleError, match="hole.pilot wall is the nominal wall"):
        hole.pilot(PT_K30, "forming", wall=0 * mm)
    with pytest.raises(HoleError, match=r"wall= is the nominal wall a thread-forming screw's boss stands on"):
        hole.pilot(M3, "machine", wall=2 * mm)  # mould-boss-sink must not read a tap drill as a boss


def test_rule_c_takes_a_forming_screws_own_lengths():
    assert fitting_length(PT_K30, 3.0, 6.0, 12.0) == 10.0  # 9mm needed: 10 is the next PT length
    assert fitting_length(PT_K30, 0.5, 6.0, None) == 7.0  # PT comes in 7mm, ISO 4762 does not


class Housing(Part):
    """A 2mm moulded wall with two bosses (one 9mm, one 6mm) and their pilots for PT K30 screws."""

    process = "mould"
    material = "abs"

    def build(self):
        self.wall = Extrude(Sketch.rect(60 * mm, 30 * mm), 2 * mm)
        self.boss_a = Cylinder(4.5 * mm, 14 * mm).at(-15 * mm, 0 * mm, 2 * mm)
        self.boss_b = Cylinder(3.0 * mm, 14 * mm).at(15 * mm, 0 * mm, 2 * mm)
        self.pilots = Holes(hole.pilot(PT_K30, "forming", material="abs", wall=2 * mm), depth=12 * mm,
                            at=[xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)]).through(self.boss_a.top)


class Cover(Part):
    process = "mould"
    material = "abs"

    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 30 * mm), 3 * mm)
        self.holes = Holes(hole.clearance(PT_K30), at=[xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)]).through(
            self.plate.start)  # from its outer face (on top once placed)


class Closed(Assembly):
    def build(self):
        self.housing = Housing()
        self.cover = Cover().at(0 * mm, 0 * mm, 19 * mm, axis="-z")  # its top face on the bosses' tops, z 16


def test_the_screws_are_found_named_and_sized_and_the_boss_is_checked():
    result = build(Closed(), MOULD)
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    walls = [c for c in result.checks if "pilot wall" in c.name]
    assert walls and all(c.passed for c in walls), [c.message for c in walls]
    rows, _ = bom_rows(result, result.profile)
    [screws] = [r for r in rows if r.designation.startswith("PT K30")]
    # a 3mm grip, 6mm engaged at least (EJOT, ABS): 9mm, so the 10mm PT length
    assert screws.designation == "PT K30x10 (EJOT WN 1452 pan head)" and screws.qty == 2
    assert "grip 3 + engagement 7" in screws.source


def test_the_sink_lint_notes_a_boss_too_thick_for_its_wall():
    result = build(Housing(), MOULD)
    [sink] = [d for d in result.diagnostics if d.code == "mould-boss-sink"]
    # the 9mm boss: (9 - 2.4) / 2 = 3.3mm; the 6mm boss's 1.8mm is over 1.2mm too
    assert sink.level == "info" and "2 of its 2 bosses" in sink.message and "3.3mm" in sink.message
    assert "60% of the 2mm wall" in sink.message
