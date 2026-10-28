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
    (lambda: fluid.Gland(fluid.oring(10 * mm, 2 * mm), "face", 14 * mm), "face glands are not in aicad yet"),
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
