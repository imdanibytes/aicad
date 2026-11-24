"""Fuzzing R2's build and service states (`kernel.states`).

- The sweep (`_travel`) against the exact answer for boxes: a box moving along an axis meets another box ahead of it
  exactly when their shadows across the motion overlap and the other's near side lies within the travel; its first
  contact is where the gap closes (the step after it, `STEP`). Random boxes, axes and travels.
- Proposals are sound: on the bench of `test_r2_states` with a random box hung over it, whatever state a failing
  reach offers, declared as offered, passes (the research's onion skin is sound only because each offer is
  re-verified);
- (R2 H2, after-probe stuck point 7) holes left empty are never fastening: with a random box hung over the board of
  `test_r2_states_fixes`, its clamp grid left empty (`empty=`), a passing state counts its two M3 and the two empty
  holes, and a failing one never names a clamp hole as the board's own screw."""
from hypothesis import assume, event, given, settings
from hypothesis import strategies as st
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt

from aicad import Assembly, Box, Part, build, mm, reach
from aicad.kernel import states
from tests.reach.test_r2_states import Bench
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach

AXES = {"+x": (1.0, 0.0, 0.0), "-x": (-1.0, 0.0, 0.0), "+y": (0.0, 1.0, 0.0), "-y": (0.0, -1.0, 0.0),
        "+z": (0.0, 0.0, 1.0), "-z": (0.0, 0.0, -1.0)}

box = st.tuples(st.tuples(st.integers(-30, 30), st.integers(-30, 30), st.integers(-30, 30)),
                st.tuples(st.integers(2, 20), st.integers(2, 20), st.integers(2, 20)))


def _body(corner, size):
    shape = BRepPrimAPI_MakeBox(gp_Pnt(*map(float, corner)), *map(float, size)).Shape()
    return states._Body("k", None, shape, states._box(shape))


def _apart(a, b) -> bool:
    return any(a[0][i] + a[1][i] <= b[0][i] or b[0][i] + b[1][i] <= a[0][i] for i in range(3))


@settings(deadline=None)
@given(box, box, st.sampled_from(sorted(AXES)), st.integers(1, 60))
def test_a_box_sweep_meets_what_lies_ahead_in_its_shadow(mover, other, way, length):
    assume(_apart(mover, other))
    d = AXES[way]
    i = next(k for k in range(3) if d[k])
    s = d[i]
    across = [k for k in range(3) if k != i]
    # the shadows across the motion overlap by 1mm or more, or are apart (integers: never by less than 1mm)
    shadow = all(min(mover[0][k] + mover[1][k], other[0][k] + other[1][k]) - max(mover[0][k], other[0][k]) >= 1
                 for k in across)
    lead = mover[0][i] + mover[1][i] if s > 0 else -mover[0][i]  # the mover's leading side, along the motion
    near = other[0][i] if s > 0 else -(other[0][i] + other[1][i])  # the other's near side, along the motion
    far = other[0][i] + other[1][i] if s > 0 else -other[0][i]
    gap = near - lead
    ahead = shadow and gap >= 0 and gap < length and far > lead - (mover[1][i])
    assume(not shadow or gap < 0 or abs(gap - length) >= 1)  # not at the travel's very end
    hit = states._travel(_body(*mover), _body(*other), d, float(length))
    if ahead:
        assert hit is not None and gap <= hit <= gap + states.STEP + 1e-6, (hit, gap)
    else:
        assert hit is None, (hit, gap, shadow)


class Junk(Part):
    def build(self):
        self.body = Box(self.size[0] * mm, self.size[1] * mm, self.size[2] * mm).at(
            self.place[0] * mm, self.place[1] * mm, self.place[2] * mm)


@settings(deadline=None, max_examples=12 if settings.default.max_examples <= 25 else settings.default.max_examples)
@given(st.tuples(st.integers(10, 100), st.integers(10, 60), st.integers(2, 10)),
       st.tuples(st.integers(-40, 40), st.integers(-25, 25), st.integers(32, 70)), st.booleans())
def test_every_offered_state_passes_when_declared(size, place, shelf):
    junk = type("J", (Junk,), {"size": size, "place": place})

    class A(Bench):
        def build(self):
            super().build()
            self.junk = junk()

        def checks(self):
            yield reach(self.bracket.screw)

    A.shelf = shelf
    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    assert not c.passed  # the lid is always over the bracket
    if "reach(..., without=[" not in c.message:
        return
    names = c.message.split("reach(..., without=[", 1)[1].split("])", 1)[0].split(", ")

    class B(A):
        def checks(self):
            yield reach(self.bracket.screw, without=[getattr(self, n.removeprefix("self.")) for n in names])

    B.shelf = shelf
    [d] = [d for d in build(B()).checks if d.name.startswith("reach")]
    assert d.passed, (names, d.message)


# --- Batch E (review T9 I1, I3): every printed state passes when pasted, the desk included ----------------------------

ROUND = 12 if settings.default.max_examples <= 25 else settings.default.max_examples


@settings(deadline=None, max_examples=ROUND)
@given(st.tuples(st.integers(4, 80), st.integers(4, 40), st.integers(1, 2)),
       st.tuples(st.integers(-50, 10), st.integers(-20, 0), st.integers(-11, -10)), st.booleans())
def test_every_offered_state_on_feet_passes_when_pasted(size, place, desk):
    """A stand on feet, its screws driven up from under its base (the desk under the feet in their way unless
    desk=False), a random tray hung under the base above the desk (often under a screw): whatever state a failing
    reach offers passes pasted, with the same desk= (the review's repro: the tray off, the desk still blocks)."""
    from tests.reach.test_a1_desk import PETG, Stand
    from tests.reach.test_r2_states_fixes import _one, offered, paste

    junk = type("J", (Junk,), {"size": size, "place": place})

    class A(Stand):
        def build(self):
            super().build()
            self.junk = junk()

        def checks(self):
            yield reach(self.base.up, desk=desk)

    c = _one(A(), PETG)
    args = offered(c.message)
    event(f"desk={desk}: " + ("passed" if c.passed else "no offer" if args is None else "offered"))
    if c.passed or args is None:
        return
    d = paste(A, lambda s: s.base.up, args, PETG, desk=desk)
    assert d.passed, (args, c.message, d.message)


@settings(deadline=None, max_examples=ROUND)
@given(st.tuples(st.integers(4, 80), st.integers(4, 50), st.integers(2, 10)),
       st.tuples(st.integers(-40, 40), st.integers(-25, 25), st.integers(24, 60)),
       st.sampled_from([None, "+z", "-z", "+x", "-x", "+y"]), st.booleans())
def test_every_printed_fix_of_a_state_passes_when_pasted(size, place, way, cage):
    """The bench's lid taken off (caged or not, its way declared or not), a random box over it: whatever state a
    failure prints as its fix (no straight way out, a blocked fastening screw) or offers passes pasted; its out= as
    printed, else as declared (the "...")."""
    from tests.reach.test_r2_states_fixes import _one, offered, paste

    junk = type("J", (Junk,), {"size": size, "place": place})

    class A(Bench):
        knob = False

        def build(self):
            super().build()
            self.junk = junk()

        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid], out=None if way is None else {self.lid: way})

    A.cage = cage
    c = _one(A())
    args = offered(c.message)
    event(f"{c.code}: " + ("passed" if c.passed else "no offer" if args is None else "offered"))
    if c.passed or args is None:
        return
    if way is not None and ", out=" not in args:
        args += f', out={{self.lid: "{way}"}}'
    d = paste(A, lambda s: s.bracket.screw, args)
    assert d.passed, (args, c.message, d.message)


@settings(deadline=None, max_examples=ROUND)
@given(st.tuples(st.integers(4, 60), st.integers(4, 30), st.integers(1, 6)),
       st.tuples(st.integers(-40, 40), st.integers(-20, 20), st.integers(27, 60)))
def test_holes_left_empty_are_never_a_parts_fastening(size, place):
    from tests.reach.test_r2_states_fixes import Board, Bracket, GridBase

    junk = type("J", (Junk,), {"size": size, "place": place})

    class A(Assembly):
        def build(self):
            self.base = GridBase()
            self.bracket = Bracket()
            self.board = Board()
            self.junk = junk()

        def checks(self):
            yield reach(self.bracket.screw, without=[self.board], empty=[self.board.clamp])

    [c] = [c for c in build(A()).checks if c.name.startswith("reach")]
    event("passed" if c.passed else c.code or "failed")
    assert "board.clamp hole" not in c.message.split("; fix:")[0], c.message
    if c.passed:
        assert "board off first (its 2 M3 reached, 2 holes left empty (empty=);" in c.message, c.message
