"""Fuzzing W2's mounts and a clip's straight (spec §13.2, pure).

- Mounts: for any push mount and any wall at least its panel's minimum, the hole is its window's middle (plus the
  printed allowance on FDM) and the web it leaves lies inside its panel window; a wall under the minimum is refused.
  A screw mount's thread is never deeper than the wall, a tie slot's bridge never thinner than its floor.
- A clip only lengthens a path (never short): passing a clip straight across its width, the path from the stop before
  to the stop after is never shorter than through its centre as a bare port, while each span keeps its word (W1
  Decision 33: the shortest arc-line-arc's length jumps where its word changes)."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.kits.wiring import CLIPS, TIES
from aicad.kits.wiring import clip_rules as clr
from aicad.kits.wiring.path import Way, span
from aicad.kits.wiring.cables import held_ways

PUSH = sorted(n for n, c in CLIPS.items() if c.family == "push")


@given(st.sampled_from(PUSH), st.floats(0.0, 40.0), st.sampled_from(["fdm", "cnc"]), st.floats(0.0, 0.4))
def test_a_push_mounts_web_lies_in_its_window(name, extra, process, allowance):
    """W2 Task 6: past its panel and the envelope behind it, a fir tree takes a blind hole (HT) and a mount that snaps
    behind a panel is refused, naming the fir tree."""
    spec = CLIPS[name]
    lo, hi = spec.panel
    wall = (lo.value if lo is not None else 0.1) + extra
    plan = clr.mount_plan(spec, None, None, process, wall, allowance=allowance)
    deep = wall > hi.value + spec.behind[1].value + 1e-9
    if deep and name not in clr.FIR_TREES:
        assert plan.refused is not None and "HT_157_04130" in plan.refused
        return
    assert plan.refused is None
    assert (lo.value if lo is not None else 0.0) - 1e-9 <= plan.web <= hi.value + 1e-9
    h0, h1 = spec.hole
    middle = h1.value if h0 is None else (h0.value + h1.value) / 2
    assert plan.hole == pytest.approx(middle + (allowance if process == "fdm" else 0.0))
    pockets = [s for s in plan.shapes if s.d == spec.behind[0].value and s.top < 0]
    assert bool(pockets) == (hi.value + 1e-9 < wall and not deep)  # a pocket where the wall is thicker than the panel
    if deep:
        [blind] = plan.shapes
        assert blind.bottom == pytest.approx(-(hi.value + spec.behind[1].value)) and "blind" in plan.words


@given(st.sampled_from([n for n in PUSH if CLIPS[n].panel[0] is not None]), st.floats(0.01, 0.99))
def test_a_wall_under_the_panels_minimum_is_refused(name, share):
    spec = CLIPS[name]
    plan = clr.mount_plan(spec, None, None, "cnc", spec.panel[0].value * share)
    assert plan.refused is not None and "panel minimum" in plan.refused


@given(st.sampled_from(["HT_MB4A", "HT_MB3A", "HT_MB4", "HT_MB2", "RICHCO_N6", "HT_6D15"]),
       st.sampled_from(["fdm", "cnc"]), st.floats(0.5, 40.0))
def test_a_screw_mount_never_runs_past_the_wall(name, process, wall):
    plan = clr.mount_plan(CLIPS[name], "screw", None, process, wall)
    if plan.refused is not None:
        return
    for s in plan.shapes:
        assert s.bottom >= -wall - 1e-9
    assert plan.screw is not None and any(item == plan.screw for item, _ in plan.buy)


@given(st.sampled_from(sorted(TIES)), st.floats(1.0, 40.0), st.floats(1.0, 20.0), st.booleans())
def test_a_tie_slots_bridge_is_never_under_its_floor(tie, wall, bundle, up):
    """Refused exactly where the wall can't hold its bridge, its tie's channel and the floor under it (Task 3 review
    m6: the refused branch asserted nothing)."""
    plan = clr.mount_plan(CLIPS["TIE_SLOT"], None, TIES[tie], "fdm", wall, across_layers=up, bundle=bundle)
    _, channel = clr.tie_slot(TIES[tie].width.value, TIES[tie].thickness.value)
    need = clr.BRIDGE_MIN.value + channel + clr.UNDER_CHANNEL.value
    assert (plan.refused is not None) == (wall < need - 1e-9), (wall, need, plan.refused)
    if plan.refused is not None:
        assert plan.refused.startswith(f"the wall under the tie slot is {wall:g}mm") and f"need {need:g}mm" in \
            plan.refused, plan.refused
        return
    assert plan.extra["bridge"] >= clr.BRIDGE_MIN.value - 1e-9
    section, need = plan.leg
    assert (plan.warn is None) == (need is None or section >= need - 1e-9)


coords = st.floats(-300, 300)
angles = st.floats(0, 2 * math.pi)


def _way(x, y, a):
    return Way((x, y, 0.0), (math.cos(a), math.sin(a), 0.0))


def _word(found) -> tuple:
    """A planar span's word: the side each of its arcs turns to (+1 left, -1 right), arcs turning under 1e-3 rad
    left out."""
    from aicad.kits.wiring.path import PathArc

    out = []
    for p in found.pieces:
        if isinstance(p, PathArc) and p.angle > 1e-3:
            t, c, s0 = p.tangent, p.centre, p.start
            out.append(1 if t[0] * (c[1] - s0[1]) - t[1] * (c[0] - s0[0]) > 0 else -1)
    return tuple(out)


@given(coords, coords, angles, coords, coords, angles, coords, coords, angles, st.floats(5, 40), st.floats(10, 50),
       st.sampled_from([1, -1]))
def test_a_clip_only_lengthens_a_path(ax, ay, aa, cx, cy, ca, bx, by, ba, width, radius, sign):
    a, c, b = _way(ax, ay, aa), _way(cx, cy, ca), _way(bx, by, ba)
    entry, leave = held_ways(c, sign, width)
    centre = held_ways(c, sign, 0.0)[0]
    pieces = [span(a, entry, radius), span(leave, b, radius), span(a, centre, radius), span(centre, b, radius)]
    assume(all(p is not None for p in pieces))
    held_in, held_out, bare_in, bare_out = pieces
    assume(_word(held_in)[:1] == _word(bare_in)[:1] and _word(held_out)[-1:] == _word(bare_out)[-1:])
    assert held_in.length + width / 2 >= bare_in.length - 1e-6
    assert width / 2 + held_out.length >= bare_out.length - 1e-6
