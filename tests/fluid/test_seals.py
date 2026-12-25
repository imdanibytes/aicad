"""O-rings and their glands (the hose valve): ISO 3601-1's sections, a gland's groove sized from its ring and the
cylinder it seals on, and its checks: squeeze, stretch (piston) or compression (rod), fill, the extrusion gap at a
pressure; its friction; the refusals."""
import math

import pytest

from aicad import mm
from aicad.kits import fluid
from aicad.kits.fluid.seals import _extrusion_gap


def test_a_piston_gland_is_sized_from_its_ring_and_bore():
    g = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)
    assert g.depth.value == pytest.approx(1.5 * 0.87)  # 13% squeeze, dynamic
    assert g.groove_d.value == pytest.approx(28 - 2 * 1.305)
    assert g.width.value == pytest.approx(2.1)  # 1.4 x 1.5
    assert g.part_d.value == pytest.approx(27.9)  # the piston, 0.05mm a side inside the bore
    assert g.stretch == pytest.approx(25.39 / 25 - 1)
    # the stretched ring's section thins (volume held), so its squeeze is a little under the target
    assert g.section_d == pytest.approx(1.5 / math.sqrt(1 + g.stretch))
    assert g.squeeze < 0.13 and g.squeeze == pytest.approx((g.section_d - 1.305) / g.section_d)
    assert all(c.ok for c in g.checks(10 * fluid.bar))


def test_a_rod_gland_reads_the_rings_compression():
    g = fluid.Gland(fluid.oring(11.6 * mm, 2 * mm), "rod", 12 * mm)
    assert g.groove_d.value == pytest.approx(12 + 2 * 1.74)
    assert g.part_d.value == pytest.approx(12.1)
    assert -g.stretch == pytest.approx(1 - 15.48 / 15.6)
    names = [c.name for c in g.checks(10 * fluid.bar)]
    assert names[1].endswith("compression")


def test_a_ring_too_large_for_its_groove_fails_stretch_and_names_one_that_fits():
    g = fluid.Gland(fluid.oring(23.52 * mm, 2.62 * mm), "piston", 28 * mm)  # AS568-122 at 13%: it hangs loose
    [stretch] = [c for c in g.checks(10 * fluid.bar) if c.name.endswith("stretch")]
    assert not stretch.ok and "2%" in stretch.fix
    assert fluid.Gland(fluid.oring(23.52 * mm, 2.62 * mm), "piston", 28 * mm, squeeze=0.15).stretch > 0


def test_the_extrusion_gap_closes_with_pressure():
    # the chart's diametral steps, halved: 0.20mm to 500psi (34.5 bar), 0.075 from 1000 to 1500psi
    assert _extrusion_gap(5) == 0.20 and _extrusion_gap(34.5) == 0.20 and _extrusion_gap(70) == 0.075
    assert _extrusion_gap(50) < _extrusion_gap(30) and _extrusion_gap(300) is None
    g = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm, gap=0.12 * mm)
    [gap] = [c for c in g.checks(100 * fluid.bar) if c.name.endswith("extrusion gap")]
    assert not gap.ok and "back-up ring" in gap.fix


def test_friction_rises_with_squeeze_section_and_pressure():
    thin = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)
    thick = fluid.Gland(fluid.oring(22.4 * mm, 2.62 * mm), "piston", 28 * mm)
    assert thin.friction(2 * fluid.bar).value < thick.friction(2 * fluid.bar).value
    assert thin.friction(2 * fluid.bar).value < thin.friction(6 * fluid.bar).value


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.oring(10 * mm, 2.2 * mm), "the nearest is 2mm"),
    (lambda: fluid.oring(0 * mm, 2 * mm), "more than 0mm"),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "lip", 14 * mm), '"face"'),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "face", 14 * mm, service="dynamic"), "a face gland is static"),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "face", 14 * mm, pressure="inside"), '"internal"'),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "face", 14 * mm, opens="+x"), '"-z"'),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "piston", 14 * mm, backups=3), "0, 1 or 2"),
    (lambda: fluid.xring(10 * mm, 2 * mm), "AS568's"),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "piston", 14 * mm, service="rotary"), "static"),
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "piston", 14 * mm, gap=1.2 * mm), "half the section"),
])
def test_refusals(call, words):
    with pytest.raises(fluid.SealError, match=words) as err:
        call()
    assert err.value.code == "bad-seal"


def test_a_passing_gland_and_spring_state_their_numbers():
    """The valve's review: the stretch, fill and spring index passes said only "passed"; with no note, a pass reads
    "measured ..., expected ..."."""
    from aicad import Box, Part, build
    from aicad.kits import mech

    gland = fluid.Gland(fluid.oring(25 * mm, 1.5 * mm), "piston", 28 * mm)
    spring = mech.CompressionSpring(1.9 * mm, 17 * mm, 6, 46 * mm)

    class Rig(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            yield from gland.checks(10 * fluid.bar)
            yield from spring.checks(24 * mm, 30 * mm, axis_guided=True)

    by = {c.name.rsplit(": ", 1)[1]: c for c in build(Rig()).checks if ": " in c.name}
    assert by["stretch"].passed and by["stretch"].message == f"measured {gland.stretch:.1%}, expected 0 to 5%"
    assert by["fill"].message == f"measured {gland.fill:.0%}, expected <= 85%"
    assert by["index"].message == f"measured {spring.index:.1f}, expected 4 to 20"


def test_a_face_gland_under_internal_pressure_puts_the_ring_against_its_outer_wall():
    ring = fluid.oring(31 * mm, 2.62 * mm)  # outside 36.24: pressed 0.7% into a Ø36 groove
    g = fluid.Gland(ring, "face", 36 * mm)
    assert g.service == "static" and g.gap.value == 0 and g.squeeze_target == 0.25
    assert g.groove_od.value == 36 and g.groove_id.value == pytest.approx(36 - 2 * 3.7)
    assert g.groove_depth.value == pytest.approx(2.62 * 0.75)
    assert g.seal_d.value == 36 and g.ring_r.value == pytest.approx(18 - 2.62 / 2)
    names = {c.name.rsplit(": ", 1)[1]: c for c in g.checks(10 * fluid.bar)}
    assert set(names) == {"squeeze", "compression", "fill", "extrusion gap"} and all(c.ok for c in names.values())
    small = fluid.Gland(fluid.oring(29 * mm, 2.62 * mm), "face", 36 * mm)  # it hangs off the outer wall
    assert not next(c for c in small.checks(10 * fluid.bar) if c.name.endswith("compression")).ok


def test_a_face_gland_under_external_pressure_stretches_the_ring_onto_its_inner_wall():
    g = fluid.Gland(fluid.oring(29.5 * mm, 2.62 * mm), "face", 30 * mm, pressure="external")
    assert g.groove_id.value == 30 and g.groove_od.value == pytest.approx(30 + 2 * 3.7)
    assert g.stretch == pytest.approx(30 / 29.5 - 1) and g.seal_d.value == 30
    assert all(c.ok for c in g.checks(10 * fluid.bar))


@pytest.mark.parametrize("opens, sign", [("+z", 1), ("-z", -1)])
def test_a_face_groove_is_cut_into_its_face_and_its_ring_stands_proud_by_the_squeeze(opens, sign):
    g = fluid.Gland(fluid.oring(31 * mm, 2.62 * mm), "face", 36 * mm, opens=opens)
    (u0, v0), _, (u1, v1), _ = g.section(10 * mm).dims["points"]
    assert (u0, u1) == pytest.approx((g.groove_id.value / 2, 18))
    floor = 10 - sign * g.groove_depth.value
    assert sorted((v0, v1)) == pytest.approx(sorted((floor, 10 + sign * 0.5)))
    r, v = g.ring_centre(10 * mm)
    proud = sign * (v - 10) + g.section_d / 2  # how far the ring stands past the face
    assert proud == pytest.approx(g.section_d - g.groove_depth.value)


def test_an_x_ring_takes_a_narrower_groove_and_less_squeeze():
    o = fluid.Gland(fluid.oring(20 * mm, 2.62 * mm), "piston", 25 * mm)
    x = fluid.Gland(fluid.xring(20 * mm, 2.62 * mm), "piston", 25 * mm)
    assert fluid.quad_ring is fluid.xring and x.ring.name.startswith("X-ring")
    assert x.squeeze_target == 0.12 and x.width.value == pytest.approx(3.0)  # 1.14 x 2.62 = 2.99, up to 0.05
    assert x.width < o.width
    assert all(c.ok for c in x.checks(10 * fluid.bar))
    tight = fluid.Gland(fluid.xring(19.3 * mm, 2.62 * mm), "piston", 25 * mm)  # 5.6% stretch: an O-ring's limit
    assert not next(c for c in tight.checks(10 * fluid.bar) if c.name.endswith("stretch")).ok


def test_back_up_rings_widen_the_groove_and_hold_a_larger_gap_at_high_pressure():
    plain = fluid.Gland(fluid.oring(25 * mm, 2.62 * mm), "piston", 30 * mm, gap=0.1 * mm)
    one = fluid.Gland(fluid.oring(25 * mm, 2.62 * mm), "piston", 30 * mm, gap=0.1 * mm, backups=1)
    two = fluid.Gland(fluid.oring(25 * mm, 2.62 * mm), "piston", 30 * mm, gap=0.1 * mm, backups=2)
    assert one.width.value == pytest.approx(plain.width.value + 1.4, abs=0.05)
    assert two.width.value == pytest.approx(plain.width.value + 2.8, abs=0.05)
    assert one.fill == pytest.approx(plain.fill, rel=0.02)  # the ring's own room is the same
    gap = [c for c in plain.checks(100 * fluid.bar) if c.name.endswith("extrusion gap")][0]
    assert not gap.ok and "backups=1" in gap.fix
    assert all(c.ok for c in one.checks(100 * fluid.bar))
    assert _extrusion_gap(300, 1) == 0.13 and _extrusion_gap(800, 2) is None


def test_ring_parts_draw_their_section():
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.faces import solids_of

    for gland in (fluid.Gland(fluid.xring(20 * mm, 2.62 * mm), "piston", 25 * mm),
                  fluid.Gland(fluid.oring(31 * mm, 2.62 * mm), "face", 36 * mm, opens="-z")):
        shape = evaluate(fluid.ORing(gland, 5 * mm)).local_body.shape
        assert len(solids_of(shape)) == 1


def test_a_back_up_ring_moves_the_ring_off_its_wall():
    """Review fix: a face ring with a back-up sits a back-up's thickness in from the low-pressure wall, and seals on
    that diameter; a radial ring sits in the middle of the width its back-ups leave."""
    ring = fluid.oring(20 * mm, 2.62 * mm)
    plain = fluid.Gland(ring, "face", 26 * mm)
    backed = fluid.Gland(ring, "face", 26 * mm, backups=1)
    t = backed.backup_t
    assert plain.ring_r.value == pytest.approx(13 - plain.section_d / 2)
    assert backed.groove_od.value == 26 and backed.ring_r.value == pytest.approx(13 - t - backed.section_d / 2)
    assert backed.seal_d.value == pytest.approx(26 - 2 * t)
    outside = fluid.Gland(fluid.oring(20 * mm, 2.62 * mm), "face", 20 * mm, pressure="external", backups=2)
    assert outside.ring_r.value == pytest.approx(10 + outside.backup_t + outside.section_d / 2)
    radial = fluid.Gland(fluid.oring(25 * mm, 2.62 * mm), "piston", 30 * mm, backups=1)
    two = fluid.Gland(fluid.oring(25 * mm, 2.62 * mm), "piston", 30 * mm, backups=2)
    assert radial.ring_centre(0 * mm)[1] == pytest.approx((radial.width.value - radial.backup_t) / 2)
    assert two.ring_centre(0 * mm)[1] == pytest.approx(two.width.value / 2)


@pytest.mark.parametrize("call, words", [
    (lambda: fluid.Gland(fluid.oring(1 * mm, 2 * mm), "piston", 2 * mm), "does not fit inside Ø2"),
    (lambda: fluid.Gland(fluid.oring(1 * mm, 2 * mm), "rod", 0 * mm), "a rod is more than 0mm"),
])
def test_a_groove_deeper_than_its_piston_is_refused(call, words):
    """#134: a groove floor of -1.48mm was a gland."""
    with pytest.raises(fluid.SealError, match=words):
        call()
