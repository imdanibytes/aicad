"""Fuzzing a drag chain's mounts (W1 Task 9b): `turns` proves a mount clear once, against the boxes that hold the
chain's whole sweep as its bracket sees it (`kernel.chains.bracket_boxes`), and leaves it out of the steps. The proof
is only as good as the boxes, so:

- at any place of its moving end in a range, the chain's closed envelope (`ChainEnvelope`, as it is measured), moved
  into its bracket's frame, lies inside the boxes for that range (each igus series 08 chain, any stroke, either end);
- a riser of any size jointed to the moving bracket and standing beyond its port passes without a single reading
  between the steps; one that reaches under the run fails, named as the chain's mount.
"""
import pytest
from hypothesis import given
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad import mm
from aicad.kernel.chains import bracket_boxes
from aicad.kernel.evaluate import _own_body
from aicad.kernel.faces import volume
from aicad.parts.frame import ChainEnvelope
from aicad.parts.frame_data import IGUS_08_CHAINS
from tests.mech.test_w1_chain_mounts import Bench, _turns


@st.composite
def places(draw):
    """A chain, its stroke, where its moving end is built, a range of places and one place in it (mm)."""
    spec = IGUS_08_CHAINS[draw(st.sampled_from(sorted(IGUS_08_CHAINS)))]
    stroke = draw(st.sampled_from([100.0, 300.0, 600.0]))
    half = stroke / 2
    at, a, b = (draw(st.floats(-half, half)) for _ in range(3))
    f = draw(st.floats(0, 1))
    q0, q1 = min(a, b), max(a, b)
    return spec, stroke, at, q0, q1, q0 + f * (q1 - q0)


@given(places(), st.sampled_from(["fixed", "moving"]))
def test_the_boxes_hold_the_chain_at_every_place(where, end):
    spec, stroke, at, q0, q1, q = where
    built = ChainEnvelope(spec=spec, stroke=stroke * mm, position=at * mm)
    chain = ChainEnvelope(spec=spec, stroke=stroke * mm, position=q * mm)
    chain.record()
    shape = _own_body(chain).body.shape
    if end == "moving":  # the moving bracket sees the chain moved back by its travel from where it is built
        back = gp_Trsf()
        back.SetTranslation(gp_Vec(at - q, 0.0, 0.0))
        shape = shape.Moved(TopLoc_Location(back))
    for lo, hi in bracket_boxes(built, q0, q1, end):
        shape = BRepAlgoAPI_Cut(shape, BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape()).Shape()
    assert volume(shape) == pytest.approx(0.0, abs=1e-6 * spec.outer_w.value * spec.outer_h.value * stroke)


@given(back=st.floats(5, 60), drop=st.floats(5, 50), rise=st.floats(0, 30))
def test_a_riser_beyond_its_port_is_never_read_between_the_steps(back, drop, rise):
    from aicad.kernel import measure

    seen = []
    real = measure._probe

    def counted(node, decl, ux, uy, x, y, *args, **kwargs):
        seen.append((x.part.path, y.part.path))
        return real(node, decl, ux, uy, x, y, *args, **kwargs)

    measure._probe = counted  # no pytest fixture under @given: patched by hand, put back however it ends
    try:
        c, _ = _turns(_bench(back=back, drop=drop, rise=rise))
    finally:
        measure._probe = real
    assert c.passed and "riser holds chain's moving bracket" in c.message, c.message
    assert not [p for p in seen if "bench.riser" in p], seen


@given(ahead=st.floats(1, 20), drop=st.floats(5, 50))
def test_a_riser_under_its_run_is_swept_and_named(ahead, drop):
    c, _ = _turns(_bench(back=30.0, drop=drop, rise=0.0), ahead=ahead * mm)
    assert not c.passed and "bench.chain and bench.riser touch or overlap" in c.message, c.message
    assert "riser is chain's mount (jointed to its moving bracket)" in c.message, c.message


def _bench(**sizes):
    """The bench with its riser `sizes` (mm: back, drop, rise)."""
    return type("Bench", (Bench,), {"riser_args": {k: v * mm for k, v in sizes.items()}})
