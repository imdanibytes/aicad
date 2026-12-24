"""Fuzzing a drag chain's mounts (W1 Task 9b): `turns` proves a mount clear once, against the boxes that hold the
chain's whole sweep as its bracket sees it (`kits.cnc.kernel.chain_body.bracket_boxes`), and leaves it out of the steps. The proof
is only as good as the boxes, so:

- at any place of its moving end in a range, the chain's closed envelope (`ChainEnvelope`, as it is measured), moved
  into its bracket's frame, lies inside the boxes for that range (each igus series 08 chain, any stroke, either end);
- a riser of any size jointed to the moving bracket and standing beyond its port passes without a single reading
  between the steps; one that reaches under the run fails, named as the chain's mount;
- W1 fix batch 7 (the fix 5-6 re-review's I1): a band the sweep re-solves (a cable, or a belt's), anywhere by either
  bracket, touching its box as built or not, is never left out of the steps: no mount, and even taken for one, never
  moved as its bracket (a still one: the fixed bracket, or the moving one where the sweep does not roll the chain).
"""
import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad import Assembly, Box, Part, mm
from aicad.kits.cnc.kernel.chain_body import bracket_boxes
from aicad.kernel.evaluate import own_body
from aicad.kernel.faces import volume
from aicad.kits import mech
from aicad.kits.mech import BallBearing, Pulley
from aicad.kits.wiring import Cable
from aicad.kits.cnc.chains import ChainEnvelope, DragChain
from aicad.kits.cnc.chain_data import IGUS_08_CHAINS
from tests.mech.test_chain_mounts import LIFT, Beam, Bench, LegCarriage, TermPost, _turns, left_out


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
    shape = own_body(chain).body.shape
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
    real = measure.probe_pair

    def counted(node, decl, ux, uy, x, y, *args, **kwargs):
        seen.append((x.part.path, y.part.path))
        return real(node, decl, ux, uy, x, y, *args, **kwargs)

    measure.sweep.probe_pair = counted  # no pytest fixture under @given: patched by hand, put back however it ends
    try:
        c, _ = _turns(_bench(back=back, drop=drop, rise=rise))
    finally:
        measure.sweep.probe_pair = real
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


class Hub(Part):
    """A block over a belt's pulley: the carriage that carries it."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Near(Assembly):
    """The bench's chain and tray, and a band by one of its brackets (`end`): a CF9_4X05 from a still post's terminal
    (`TermPost`, moved by `place`, mm) to a junction on the carriage, or a closed belt round a still stack of two 625
    bearings (its axis at `place`'s x and y, its plane at its z) and a pulley the carriage carries 80mm behind and 50mm
    to the -y side. By the moving bracket (76mm up) all of it stands 76mm higher, and the slide does not roll the
    chain: a sweep that leaves both brackets where they are built."""

    band = "cable"
    end = "fixed"
    place: tuple = (0.0, 0.0, 0.0)

    def build(self):
        up = 0.0 if self.end == "fixed" else 76.0
        dx, dy, dz = self.place
        self.beam = Beam()
        self.chain = DragChain("IGUS_08_20_R38", stroke=300 * mm, tray=self.beam).at(0 * mm, 0 * mm, LIFT)
        carried = []
        if self.band == "cable":
            self.post = TermPost(x=dx * mm).at(0 * mm, dy * mm, (up + dz) * mm)
            self.carriage = LegCarriage().at(0 * mm, 0 * mm, up * mm)
            self.cable = Cable("CF9_4X05", ends=(self.post.t, self.carriage.j))
        else:
            z = up + dz
            self.stack = BallBearing("625").at_each([(dx * mm, dy * mm, (z - 5) * mm), (dx * mm, dy * mm, z * mm)])
            self.pulley = Pulley(20).at(-80 * mm, -50 * mm, (z - 10) * mm)
            self.carriage = Hub().at(-80 * mm, -50 * mm, (z + 20) * mm)
            self.belt = mech.Belt([(self.stack, "ccw"), (self.pulley, "ccw")], closed=True)
            carried = [self.pulley]
        self.slide = mech.Slide(self.carriage, along="+x", range=(-150 * mm, 150 * mm), at=0 * mm, carried=carried,
                                chains=[self.chain] if self.end == "fixed" else [])


@st.composite
def bands_near(draw):
    """A band's kind, the bracket it stands by and its place there (mm): a cable's post from 2.5mm behind the
    bracket's port to 0.5mm short of it (the review's rig: 1.5mm), or a belt's stack with its band's outside from
    1.5mm behind the port to 0.5mm past it; either from 6mm to the -y side to 2mm to the +y (a cable leaving its
    terminal 25mm to the +y side: 19 to 27mm), and up to 5mm up or down."""
    kind, end = draw(st.sampled_from(["cable", "belt"])), draw(st.sampled_from(["fixed", "moving"]))
    reach = 9.38  # mm: a closed belt's outside off a 625 stack's axis
    x = draw(st.floats(-2.5, -0.5)) if kind == "cable" else draw(st.floats(-1.5, 0.5)) - reach
    return kind, end, (x, draw(st.floats(-6, 2)), draw(st.floats(-5, 5)))


@given(bands_near())
@example(("cable", "fixed", (-1.5, 0.0, 0.0)))  # the review's rig (`Tethered`)
@example(("belt", "moving", (-10.3, 0.0, 0.0)))
def test_a_band_near_a_bracket_is_never_left_out_of_the_steps(drawn):
    kind, end, place = drawn
    rig = type("Near", (Near,), {"band": kind, "end": end, "place": place})()
    touched, resolved, as_is, forced = left_out(rig, kind)
    assert resolved, "the sweep re-solves the band: its holder on the carriage moves"
    assert as_is == [] and forced == [], (touched, as_is, forced)
