"""reach measured (D1 Task 6, spec §3): the envelope against every other part, the failure naming the screw, the
part in the way, where and the fix (an access hole, the key's short arm, a longer key, a ball-end key), at another
position (`at=`), and a port's screw."""
from aicad import M3, Assembly, Box, Holes, Moved, Part, Shift, ball_key, build, hole, mm, reach
from aicad.parts import Coupler


class Plate(Part):
    """A 40mm plate, z 0..8, an M3 counterbored from its top at the centre: the head's top 7.8mm up."""

    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.screws = Holes(hole.clearance(M3, seat="counterbore")).through(self.slab.top)


class Block(Part):
    """A box `size` (x, y, z) standing on z = 0 at its centre (placed by the assembly)."""

    size = (30, 30, 5)

    def build(self):
        self.box = Box(*(s * mm for s in self.size))


def scene(z, size=(30, 30, 5), x=0, tool=None, at=None, room=None):
    """The plate and a block at (x, 0, z); one reach of the plate's screw."""
    block = type("B", (Block,), {"size": size})

    class Scene(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = block().at(x * mm, 0 * mm, z * mm)

        def checks(self):
            moved = None if at is None else Moved("lid away", ((self.lid, Shift((0.0, 0.0, at))),))
            yield reach(self.plate.screws, tool=tool, room=room, at=moved)

    [check] = [c for c in build(Scene()).checks if c.name.startswith("reach(")]  # not the plate's under seat
    return check


def test_a_part_over_the_head_blocks_the_key_and_names_an_access_hole():
    check = scene(30)
    assert check.status == "fail" and check.code == "tool-blocked", check.message
    for words in ("plate.screws", "lid", "the key (3.82mm across, 0 to 56mm out from the head)",
                  "an access hole ≥ Ø4mm through lid"):
        assert words in check.message, (words, check.message)
    assert "bounded by scene.lid.box." in check.message  # the face in the way (L1 Task 6 style: point and faces)


def test_a_part_over_the_hand_names_the_short_arm():
    check = scene(70)
    assert check.status == "fail" and "the hand" in check.message and "room=18*mm" in check.message, check.message


def test_a_post_beside_the_screw_names_a_longer_key():
    check = scene(8, size=(4, 4, 62), x=8)  # a post from z 8 to 70, 6 to 10mm off the axis: in the hand zone
    assert check.status == "fail" and "a longer key: room ≥ 63mm" in check.message, check.message


def test_clear_above_the_hand_passes():
    check = scene(100)
    assert check.status == "pass" and "1 screw reachable" in check.message, check.message


def test_a_ball_end_key_tilts_past_a_narrow_block():
    narrow = dict(size=(6, 6, 5), z=30)
    straight = scene(**narrow)
    assert straight.status == "fail" and "tool=ball_key()" in straight.message, straight.message
    tilted = scene(**narrow, tool=ball_key())
    assert tilted.status == "pass" and "tilted 25deg" in tilted.message, tilted.message


def test_at_another_position_the_block_is_out_of_the_way():
    assert scene(30, at=100.0).status == "pass"
    assert "at lid away" in scene(30, at=100.0).name


def test_a_ports_screw_is_reached_along_its_frame():
    class Shaft(Assembly):
        def build(self):
            self.coupler = Coupler()
            self.wall = type("W", (Block,), {"size": (5, 30, 30)})().at(25 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield reach([self.coupler.set_a, self.coupler.set_b])

    [check] = build(Shaft()).checks
    assert check.status == "fail" and "coupler.set_a" in check.message and "wall" in check.message, check.message
