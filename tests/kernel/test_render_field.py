"""`render --field` (plan item 14, the gripper's finding 10): a flex kit part coloured by its leaves' stress or its
points' deflection at the travel it is built at. The field reads what `flex stress` reads (its peak is the check's
peak at that state), through the leaf's thickness as a beam's; the bodies carry no stress and move rigidly; the
render colours the leaves, fades the rest and draws the colour bar; the refusals."""
from io import BytesIO

import numpy as np
import pytest
from PIL import Image

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.errors import AicadError
from aicad.kits.flex.flex_rules import kt_root
from aicad.kernel.fields import SCALE, colour_scale, field_of
from aicad.kits.flex.kernel.flexures import _peak
from aicad.kernel.render import render
from aicad.kits import flex
from aicad.profile import Profile
from tests.kernel.test_flexures import part

PETG = Profile(process="fdm", material="petg")


def posed(travel: float):
    p = part()
    p.travel = travel * mm
    return build(p, PETG)


def test_the_stress_field_peaks_where_flex_stress_reads_it():
    result = posed(2.5)
    fld = field_of(result.built, "stress", PETG)
    design = flex.design_of(result.built.part)
    e = 1500.0  # PETG's modulus, as the field says
    assert f"E {e:g}MPa" in fld.note
    state = flex.solve_at(design, 2.5, e)
    want = max(_peak(x, state.leaves[x.name], kt_root(x.t, x.root))[0] for x in design.leaves)
    assert fld.hi == pytest.approx(want, rel=1e-9)
    assert fld.unit == "MPa" and fld.lo == 0.0 and "at its root" in fld.peak


def test_through_the_thickness_it_is_a_beams_stress():
    result = posed(2.5)
    fld = field_of(result.built, "stress", PETG)
    (span,) = fld.spans
    design = flex.design_of(result.built.part)
    x = design.leaves[0]
    state = flex.solve_at(design, 2.5, 1500.0)
    ls = state.leaves[x.name]
    k = len(ls.nodes) // 2  # a middle node: no Kt
    px, py, th = ls.nodes[k]
    beta = np.arctan2(x.u[1], x.u[0]) + th
    left = np.array([-np.sin(beta), np.cos(beta)])
    centre = np.array([px, py])
    h = x.t / 2
    pts = np.array([centre + left * h * 0.999, centre - left * h * 0.999, centre])
    got = span.values(pts, 1e-3)
    l_, r_ = ls.fibres[k]
    assert got[0] == pytest.approx(abs(l_), rel=2e-3, abs=1e-3)
    assert got[1] == pytest.approx(abs(r_), rel=2e-3, abs=1e-3)
    assert got[2] == pytest.approx(abs((l_ + r_) / 2), rel=1e-2, abs=1e-2)
    # the base and the jaw carry none the solve knows: no value
    assert np.isnan(span.values(np.array([[0.0, -5.0], [0.0, 44.0]]), 1e-3)).all()


def test_the_deflection_field_moves_the_jaw_and_not_the_base():
    result = posed(2.5)
    fld = field_of(result.built, "deflection", PETG)
    (span,) = fld.spans
    got = span.values(np.array([[0.0, -5.0], [0.0, 44.0]]), 1e-3)  # the base, then the jaw's middle (moved)
    assert got[0] == 0.0
    assert got[1] == pytest.approx(2.5, abs=0.1)  # a parallel guide: the jaw goes along x, a little down its arc
    assert fld.unit == "mm" and fld.hi >= got[1]


def test_at_rest_nothing_is_stressed():
    fld = field_of(posed(0.0).built, "stress", PETG)
    assert fld.hi == 1.0  # nothing to scale: the bar runs to 1
    assert fld.peak.startswith("peak 0MPa")


def test_the_render_colours_the_leaves_and_fades_the_rest():
    result = posed(2.5)
    plain, = render(result, views=("iso",), size=(400, 300))
    (view,) = render(result, views=("iso",), size=(400, 300), field="stress")
    assert view.legend[0].startswith("stress (MPa): 0 to ") and view.legend[1].startswith("peak ")
    im = np.asarray(Image.open(BytesIO(view.png)).convert("RGB")).astype(int)
    # the colour bar's top is the scale's high end, its foot the low
    bar = im[40:261, 400 - 118 + 12 + 8]
    assert np.abs(bar[1] - np.array(SCALE[-1])).max() <= 8 and np.abs(bar[-2] - np.array(SCALE[0])).max() <= 8
    # some pixels of the model are on the scale (the leaves' flanks), and the picture differs from the plain one
    assert plain.png != view.png
    model = im[:, :400 - 118].reshape(-1, 3)
    ramp = colour_scale(np.linspace(0, 1, 256))
    on_scale = [np.abs(model - (c * s)).max(axis=1) <= 6 for c in ramp[::16] for s in (0.5, 0.75, 1.0)]
    assert np.any(on_scale)


def test_refusals():
    result = posed(2.5)
    with pytest.raises(AicadError, match="unknown field 'heat'"):
        render(result, views=("iso",), field="heat")
    with pytest.raises(AicadError, match="field and labels don't combine"):
        render(result, views=("iso",), field="stress", labels=True)
    with pytest.raises(AicadError, match="field and explode don't combine"):
        render(result, views=("iso",), field="stress", explode=1.0)

    class Plain(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    with pytest.raises(AicadError, match="no part under plain has one; a field comes from a part the flex kit"):
        render(build(Plain()), views=("iso",), field="deflection")


def test_an_assembly_colours_only_its_flex_part():
    class Block(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    guide_class = type(part())  # made here: an instance made in build() and dropped is refused

    class Rig(Assembly):
        travel: Length = 2 * mm

        def build(self):
            self.guide = guide_class(travel=self.travel)
            self.block = Block().at(60 * mm, 0 * mm, 0 * mm)

    result = build(Rig(), PETG)
    fld = field_of(result.built, "deflection", PETG)
    assert [s.path for s in fld.spans] == ["rig.guide"]
    (view,) = render(result, views=("top",), size=(300, 240), field="deflection")
    assert view.legend[2].startswith("rig.guide: how far each point moved")


@pytest.mark.parametrize("kind, pose, unit, said", [("circular", 2.5, mm, "2.5mm"), ("crank", 12.0, deg, "12deg")])
def test_a_notch_and_a_crank_read_as_flex_stress_does(kind, pose, unit, said):
    """Mechanisms round two: the field counts each node's Kt as `flex stress` does (a notch's at every node), and
    names the pose in its drive's unit (a crank's turn in degrees)."""
    from tests.kernel.test_flexures import posed as driven

    result = build(driven(kind, pose * unit), PETG)
    fld = field_of(result.built, "stress", PETG)
    design = flex.design_of(result.built.part)
    state = flex.solve_at(design, result.built.part.__dict__["_flex_travel"], 1500.0)
    want = max(_peak(x, state.leaves[x.name], x.kts())[0] for x in design.leaves)
    assert fld.hi == pytest.approx(want, rel=1e-9)
    assert f"at {said}," in fld.note
