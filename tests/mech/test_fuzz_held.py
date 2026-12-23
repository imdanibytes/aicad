"""Property-based fuzz of held bodies at a pose (one motion state, W2 spec §2.4): over random poses of
`test_held.SprungTappet`'s cam, the spring a frame draws (`animate.frame_bodies`, re-solved by the sweep's band
solver) is a tube between its two ports where that pose puts them (#90): its length (its solid's volume over its section)
is the distance between the hook, moved with the tappet, and the still seat.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_HELD` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_held.py --hypothesis-profile=fuzz
"""
import functools
import math
import os

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_HELD", "200"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@functools.cache
def _rig():
    from aicad import build
    from aicad.kernel.measure.at_pose import HeldBodies
    from tests.mech.test_held import SprungTappet

    node = build(SprungTappet()).built
    return node, HeldBodies(node)


@examples(ci=15)
@given(t=st.floats(0, 1))
def test_a_held_springs_length_is_its_ports_distance_at_the_pose(t):
    from aicad.kernel.animate import _frame_moves, frame_bodies
    from aicad.kernel.evaluate import port_frame
    from aicad.kernel.faces import volume
    from aicad.kernel.common import moved_point
    from aicad.kernel.units import rel

    node, held = _rig()
    rig = node.part
    bodies = frame_bodies(node, [rig.cams], t, held=held)
    [spring] = [b for n, b in bodies if rel(node, n.part) == "spring"]
    _, moves = _frame_moves(node, [rig.cams], t, held.decl)
    hook, _ = moved_point(port_frame(node, rig.lifter.tappet.hook).origin, (0.0, 0.0, 1.0),
                          moves.get(rel(node, rig.lifter.tappet)))
    seat = port_frame(node, rig.seat.seat).origin
    r, bore = rig.spring.spec.outside_d.value / 2, rig.spring.spec.inside_d.value / 2
    assert math.isclose(volume(spring.shape) / (math.pi * (r * r - bore * bore)), math.dist(hook, seat), abs_tol=1e-3)
