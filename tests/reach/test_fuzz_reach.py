"""Fuzzing reach's fast path (`kernel.access`): random small rigs, a block's M3 holes driven from its top (or up from
its bottom, the block on a foot over a desk) under boxes in the tool's way, one of them perhaps on a slide, each hole
reached by a random tool and grip, as built, at a position, at positions together or at any of them, with a box
perhaps left out.

Properties: every reach result (its name, status, code, message, measured and expected values, location and marks) is
the slow path's, where `_any_of` words each position in full (a blocked screw's fixes searched, then dropped), every
hit's faces are named, and a fix's or a tilt's tries cut every piece against every body in order (`_first_hit`): the
fast path skips only words nobody reads and cuts the same pairs in another order, so no verdict or word changes, and a
screw the slow path finds blocked stays blocked. And (check levels) a reach that fails at fast fails at heavy: fast
reads the tool's first piece straight in, one of heavy's pieces, and leaves a ball-end key's screw to heavy."""
from contextlib import ExitStack
from unittest import mock

from hypothesis import example, given, settings
from hypothesis import strategies as st

from aicad import M3, Assembly, Box, Holes, Part, any_of, ball_key, build, deg, hex_key, hole, mm, reach, \
    screwdriver, xyz
from aicad.kernel import access
from aicad.kits import mech
from aicad.parts import Foot
from aicad.profile import Profile

PETG = Profile(process="fdm", material="petg")


def _budget(n: int) -> int:
    """`n` examples under the `ci` profile (each one builds its rig twice); the profile's own count under `fuzz`."""
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


SPOTS = [(x, y) for x in (-9, 0, 9) for y in (-9, 0, 9)]  # the holes' places on the block, 9mm apart
AXES = ("+x", "-x", "+y", "-y", "+z", "-z")
TOOLS = {"own": lambda room: None, "hex": lambda room: hex_key(room=room), "ball": lambda room: ball_key(room=room),
         "ball15": lambda room: ball_key(angle=15 * deg, room=room), "driver": lambda room: screwdriver(room=room)}

# a box: its size (mm), its centre across the block's face, and its gap out from that face along the screws' drive
obstacle = st.tuples(st.tuples(st.integers(3, 40), st.integers(3, 40), st.integers(2, 12)),
                     st.tuples(st.integers(-20, 20), st.integers(-20, 20)), st.integers(0, 70))
rigs = st.fixed_dictionaries({
    "spots": st.lists(st.sampled_from(SPOTS), min_size=1, max_size=3, unique=True),
    "kind": st.sampled_from(["clearance", "pilot"]),
    "below": st.sampled_from([False, False, False, True]),  # the holes drilled up from the block's bottom, on a foot
    "obstacles": st.lists(obstacle, min_size=1, max_size=3),
    "slides": st.sampled_from([True, True, True, False]),  # the first box on a slide
    "along": st.sampled_from(AXES),
    "positions": st.lists(st.integers(0, 40), min_size=2, max_size=3, unique=True),
    "at": st.sampled_from(["any_of", "any_of", "any_of", "one", "together", "built"]),
    "tool": st.sampled_from(["ball", "own", "hex", "ball", "ball15", "driver"]),
    "room": st.one_of(st.none(), st.integers(8, 70)),
    "reach_room": st.one_of(st.none(), st.none(), st.integers(8, 70)),
    "without": st.booleans(),  # the last box left out (when there are two or more)
    "desk": st.booleans(),
})


def _rig(r) -> Assembly:
    spots, below = [xyz(x=x * mm, y=y * mm) for x, y in r["spots"]], r["below"]
    spec = hole.clearance(M3) if r["kind"] == "clearance" else hole.pilot(M3, "forming")

    class Block(Part):
        process = "fdm"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm)
            self.holes = Holes(spec, at=spots).through(self.body.bottom if below else self.body.top)

    def box(size, centre, gap):  # the block's face at z 20 (its top), or z 12 (its bottom, the block on a foot)
        z = 20 + gap if not below else 12 - gap - size[2]

        class Obstacle(Part):
            def build(self):
                self.body = Box(*(s * mm for s in size)).at(centre[0] * mm, centre[1] * mm, z * mm)

        return Obstacle

    class Rig(Assembly):
        def build(self):
            self.block = Block().at(0 * mm, 0 * mm, 12 * mm if below else 0 * mm)
            for i, (size, centre, gap) in enumerate(r["obstacles"]):
                setattr(self, f"box{i}", box(size, centre, gap)())
            if below:  # a foot under the block: the desk at its sole
                self.foot = Foot("SJ5003").at(14 * mm, 14 * mm, 12 * mm)

        def slide(self):
            return mech.Slide(self.box0, along=r["along"], range=(0 * mm, 40 * mm), at=0 * mm)

        def checks(self):
            tool = TOOLS[r["tool"]](None if r["room"] is None else r["room"] * mm)
            room = None if r["reach_room"] is None else r["reach_room"] * mm
            n = len(r["obstacles"])
            without = [getattr(self, f"box{n - 1}")] if r["without"] and n > 1 else None
            at = None
            if r["slides"] and r["at"] != "built":
                s = self.slide()
                at = {"one": lambda: s.to(r["positions"][0] * mm),
                      "together": lambda: [s.to(r["positions"][0] * mm)],
                      "any_of": lambda: any_of([s.to(p * mm) for p in r["positions"]])}[r["at"]]()
            yield reach(self.block.holes, tool, room, at=at, without=without, desk=r["desk"], name="reach")

    return Rig()


def _results(rig, level: str = "heavy") -> list:
    """The reach result of `rig` at `level` (heavy: the paths compared here are heavy's; check levels)."""
    return [(c.name, c.path, c.status, c.code, c.message, repr(c.measured), repr(c.expected), c.location, c.marks)
            for c in build(rig, PETG, level=level).checks if c.name == "reach"]


def _slow() -> ExitStack:
    """The slow path: `_any_of` words each position (`brief` dropped), every hit named, a tilt's or a fix's try a
    `_first_hit` in order."""
    reach_, first = access._reach, access._first_hit
    stack = ExitStack()
    stack.enter_context(mock.patch.object(
        access, "_reach",
        lambda node, decl, profile, only=None, brief=False, **kw: reach_(node, decl, profile, only, **kw)))
    stack.enter_context(mock.patch.object(
        access, "_first_hit", lambda point, axis, pieces, bodies, named=True: first(point, axis, pieces, bodies)))
    stack.enter_context(mock.patch.object(
        access, "_clear", lambda point, axis, pieces, bodies, last: first(point, axis, pieces, bodies) is None))
    return stack


def _r(**changes) -> dict:
    """A rig: one hole under a 40 x 40 plate 10mm over the block on a slide along x, reached by a ball-end key at any of
    0 and 40mm, but for `changes`."""
    return {"spots": [(0, 0)], "kind": "clearance", "below": False, "obstacles": [((40, 40, 3), (0, 0), 10)],
            "slides": True, "along": "+x", "positions": [0, 40], "at": "any_of", "tool": "ball", "room": None,
            "reach_room": None, "without": False, "desk": True, **changes}


@settings(max_examples=_budget(25))
@given(rigs)
@example(_r())  # blocked at 0mm tilted too, clear at 40mm: a pass the slow path words a failure for
@example(_r(positions=[0, 5]))  # blocked in both: the first position worded in full, the second's blocker named
@example(_r(spots=[(-9, 0), (9, 0)], obstacles=[((10, 40, 3), (-9, 0), 10), ((40, 40, 3), (0, 0), 50)],
            positions=[0, 18], tool="hex", without=True))  # each hole clear at one position, the high plate left out
@example(_r(below=True, obstacles=[((10, 10, 3), (20, 20), 30)], tool="own"))  # the desk under the foot everywhere
def test_the_fast_path_reads_as_the_slow_path(r):
    fast = _results(_rig(r))
    with _slow():
        slow = _results(_rig(r))
    assert len(fast) == 1 and fast == slow, (fast, slow)


def test_the_slow_path_is_patched_in():
    """The oracle is the slow path: inside `_slow()` a blocked screw's fixes are searched at every position."""
    calls = []
    fix = access._fix

    def counted(*args, **kwargs):
        calls.append(1)
        return fix(*args, **kwargs)

    with mock.patch.object(access, "_fix", counted):
        r = _r(tool="own")
        [(_, _, status, *_)] = _results(_rig(r))
        assert status == "pass" and not calls  # blocked at 0mm, clear at 40mm: the fast path searches no fix
        with _slow():
            assert _results(_rig(r))[0][2] == "pass" and calls  # the slow path searches the blocked position's


@settings(max_examples=_budget(25))
@given(rigs)
@example(_r(tool="own"))  # blocked at 0mm, clear at 40mm: both pass
@example(_r(tool="hex", positions=[0, 5]))  # blocked in both: both fail
@example(_r(obstacles=[((40, 40, 3), (0, 0), 60)], tool="hex", at="built"))  # over the hand only: heavy alone fails
def test_a_fast_reach_failure_is_a_heavy_failure(r):
    [fast] = _results(_rig(r), "fast")
    if fast[2] == "fail":
        [heavy] = _results(_rig(r))
        assert heavy[2] == "fail", (fast, heavy)
