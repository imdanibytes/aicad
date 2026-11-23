"""Check levels T5 (spec `2026-11-22-aicad-check-levels-design.md` §2, §3): `reach` at fast reads each screw's first
tool piece (the key's arm in the socket) straight in, with no hand, no tilt, no fix and no `without=` state verified;
heavy reads the whole approach. A fast failure is a heavy failure: the key's arm straight in is one of heavy's pieces
straight in. A ball-end key's screw is not read at fast (its tilts may clear what straight in is blocked by): fast
says so and passes, heavy decides.

The scene is `test_reach.py`'s: an M3 counterbored in a plate, a block above it."""
import pytest

from aicad import M3, Assembly, Box, Holes, Moved, Part, Shift, any_of, ball_key, build, hole, mm, reach
from aicad.checks import Reach
from aicad.levels import forms


class Plate(Part):
    """A 40mm plate, z 0..8, an M3 counterbored from its top at the centre: the head's top 7.8mm up."""

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore")).through(self.slab.top)


class Block(Part):
    size = (30, 30, 5)

    def build(self):
        self.box = Box(*(s * mm for s in self.size))


def scene(z, size=(30, 30, 5), tool=None, at=(), without=False):
    """The plate and a block at height `z`; one reach of the plate's screw. `at`: z shifts of the block, each a
    position of `any_of` (one: that position). `without`: the block taken off."""
    block = type("B", (Block,), {"size": size})

    class Scene(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = block().at(0 * mm, 0 * mm, z * mm)

        def checks(self):
            moved = [Moved(f"lid {dz:+g}", ((self.lid, Shift((0.0, 0.0, dz))),)) for dz in at]
            kw = {"tool": tool}
            if moved:
                kw["at"] = moved[0] if len(moved) == 1 else any_of(moved)
            if without:
                kw["without"] = [self.lid]
            yield reach(self.plate.screws, **kw)

    return Scene


def levels(make) -> dict:
    out = {}
    for level in ("fast", "heavy"):
        [check] = [c for c in build(make(), level=level).checks if c.name.startswith("reach(")]
        out[level] = check
    return out


def never_invented(got: dict) -> None:
    if got["fast"].status == "fail":
        assert got["heavy"].status == "fail", got["heavy"].message


def test_reach_has_a_fast_and_a_heavy_form():
    assert [str(f) for f in forms(Reach)] == ["fast", "heavy"]


def test_a_block_over_the_key_fails_fast_and_heavy():
    got = levels(scene(30))
    fast = got["fast"]
    assert fast.status == "fail" and fast.code == "tool-blocked" and fast.level == "fast", fast.message
    assert fast.message.startswith("scene.plate.screws's M3 is blocked by lid: the key (3.82mm across, 0 to 56mm out "
                                   "from the head) straight in overlaps it by "), fast.message
    assert fast.message.endswith("(fast: the fixes, the hand and the tilts are heavy's)"), fast.message
    assert got["heavy"].status == "fail" and "an access hole" in got["heavy"].message
    never_invented(got)


def test_no_invented_failure_a_block_over_the_hand_only_heavy_finds():
    got = levels(scene(70))
    assert got["fast"].status == "pass", got["fast"].message
    assert got["fast"].message.startswith("1 of 1 screw clear straight in by the tool's first piece (fast"), \
        got["fast"].message
    assert got["heavy"].status == "fail" and "the hand" in got["heavy"].message


@pytest.mark.parametrize("size, heavy", [((6, 6, 5), "pass"), ((80, 80, 5), "fail")])
def test_a_ball_end_keys_screw_is_left_to_heavy(size, heavy):
    """Straight in, the key's arm meets the block; tilted it clears a narrow one (heavy passes) and not a wide one
    (heavy fails). Fast cannot tell them apart without the tilts, so it reads neither and passes, saying so."""
    got = levels(scene(30, size=size, tool=ball_key()))
    assert got["fast"].status == "pass" and "1 driven with a ball-end key, its tilts left to heavy" in \
        got["fast"].message, got["fast"].message
    assert got["fast"].message.startswith("0 of 1 screw clear straight in"), got["fast"].message
    assert got["heavy"].status == heavy, got["heavy"].message


def test_a_part_taken_off_is_out_of_the_way_at_fast_too():
    got = levels(scene(30, without=True))
    assert got["fast"].status == "pass" and "without lid" in got["fast"].message, got["fast"].message
    assert "the without= state not verified" in got["fast"].message
    assert got["heavy"].status == "pass", got["heavy"].message


def test_any_of_fails_fast_only_when_blocked_in_every_position():
    clear_somewhere = levels(scene(30, at=(0.0, 100.0)))
    assert clear_somewhere["fast"].status == "pass", clear_somewhere["fast"].message
    assert clear_somewhere["heavy"].status == "pass", clear_somewhere["heavy"].message
    blocked = levels(scene(30, at=(0.0, 2.0)))
    assert blocked["fast"].status == "fail" and "is blocked at lid +0 in every position by lid" in \
        blocked["fast"].message, blocked["fast"].message
    never_invented(blocked)
