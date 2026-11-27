"""Fuzz GitHub #73's invariant: a valve's collets come out with its retainer held pressed down its spring exactly
when the spring squeezes past the collets' length (the retainer then clear of their cone), never pressed further than
the spring's shortest working length (`CoilSpring.squeeze()`), and the order found verifies; leant and in a pocket
round the spring, the collets still come out with the retainer held (in two legs where the pocket stops a straight
way). The spring drawn shorter
(the retainer and collets lower) squeezes less. Collets 5mm long or more: shorter ones' cones are near enough to
cylinders that the connection graph reads a slide along the stem in the retainer's cone, so they are tried along the
stem alone. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kernel.build_order import orders_of
from tests.kernel.test_build_order_press import INSTALLED, SPRING, Valve, _order

SQUEEZE = INSTALLED - float(SPRING.shortest.value)  # 7.49mm as installed
BAND = 0.2  # mm either side of the boundary left unasked (the sweep's steps and the cone's touch)


@given(st.floats(5.0, 7.0), st.floats(0.0, 3.0))
def test_the_collets_come_out_exactly_when_the_spring_presses_past_them(collet, drop):
    squeeze = SQUEEZE - drop
    assume(abs(squeeze - collet) > BAND)
    rig = type("Rig", (Valve,), {"collet": round(collet, 3), "drop": round(drop, 3)})
    r, c = _order(rig)
    assert c.passed == (squeeze > collet), (collet, drop, c.message)
    if c.passed:
        [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
        assert plan.verified
        held = [float(n.split()[2].removesuffix("mm")) for s in plan.steps for n in s.notes if n.startswith("press ")]
        # the notes say mm to 0.1
        assert held and all(collet - BAND < h <= squeeze + 0.05 for h in held), (held, collet, squeeze)


@given(st.floats(0.0, 25.0), st.floats(13.0, 20.0))
def test_a_leaning_set_in_any_pocket_comes_apart_with_the_retainer_held(tilt, pocket):
    """A set leant any way up to 25deg, in a pocket round its spring from just past the spring to well clear: each
    collet comes out with the retainer pressed down its spring (straight out, or out to the pocket's wall and up it),
    and the order verifies."""
    rig = type("Rig", (Valve,), {"tilt": round(tilt, 3), "pocket": round(pocket, 3)})
    r, c = _order(rig)
    assert c.passed, (tilt, pocket, c.message)
    [plan] = [p for p in orders_of(r) if p.node == r.built.part.path]
    assert plan.verified
    collets = [s for s in plan.steps if s.part.startswith("collets")]
    assert len(collets) == 2 and all(any(n.startswith("press retainer") for n in s.notes) for s in collets), (
        tilt, pocket, [(s.part, s.notes) for s in collets])
