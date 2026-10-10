"""reach measured (D1 Task 6, spec §3): the envelope against every other part, the failure naming the screw, the
part in the way, where and the fix (an access hole, the key's short arm, a longer key, a ball-end key), at another
position (`at=`), and a port's screw."""
from aicad import M3, M4, Assembly, Box, Holes, Moved, Part, Shift, ball_key, build, deg, hole, mm, reach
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


def scene(z, size=(30, 30, 5), x=0, tool=None, y=0, at=None, room=None, label="lid away", nest=False):
    """The plate and a block at (x, y, z); one reach of the plate's screw, `at` a z shift of the block; `nest`: the
    scene turned 90deg inside another assembly."""
    block = type("B", (Block,), {"size": size})

    class Scene(Assembly):
        def build(self):
            self.plate = Plate()
            self.lid = block().at(x * mm, y * mm, z * mm)

        def checks(self):
            moved = None if at is None else Moved(label, ((self.lid, Shift((0.0, 0.0, at))),))
            yield reach(self.plate.screws, tool=tool, room=room, at=moved)

    class Outer(Assembly):
        def build(self):
            self.scene = Scene().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    [check] = [c for c in build(Outer() if nest else Scene()).checks
               if c.name.startswith("reach(")]  # not the plate's under seat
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
    check = scene(30, at=100.0)
    assert check.status == "pass" and "at lid away" in check.name, check.message


def test_at_another_position_a_part_moved_into_the_way_blocks():
    """Review Critical 1: a lid placed clear (z 200) and moved over the key (z 30) is cut where it went."""
    check = scene(200, at=-170.0, label="lid lowered")
    assert check.status == "fail" and check.code == "tool-blocked", check.message
    for words in ("blocked at lid lowered by lid", "the key (3.82mm across", "at (0, 0, 32.5)mm",
                  "an access hole ≥ Ø4mm through lid"):
        assert words in check.message, (words, check.message)


def test_a_moved_post_names_the_longer_key_where_it_went():
    """A post built far below (z -200) and moved up beside the screw (z 8 to 70): the longer key's room is from
    where it went, as for the post placed there."""
    check = scene(-200, size=(4, 4, 62), x=8, at=208.0)
    assert check.status == "fail" and "a longer key: room ≥ 63mm" in check.message, check.message


def test_a_nested_scene_says_the_tilt_in_its_own_axes():
    """The scene turned 90deg in another assembly: the ball-end key's tilt reads as the unturned scene's (+y in the
    scene's own axes), as the overlap point does. The block (y -28 to 2) leaves only +y open."""
    one_side = dict(size=(60, 30, 5), z=30, y=-13)
    plain, nested = scene(**one_side), scene(**one_side, nest=True)
    assert "deg toward +y clears it" in plain.message, plain.message
    assert "deg toward +y clears it" in nested.message and "at (0, 0, 32.5)mm" in nested.message, nested.message


class PlateM4(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.screws = Holes(hole.clearance(M4, seat="counterbore")).through(self.slab.top)


def test_the_pass_names_each_tool_when_the_screws_differ():
    class Two(Assembly):
        def build(self):
            self.small = Plate()
            self.large = PlateM4().at(60 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield reach([self.small.screws, self.large.screws])

    [check] = [c for c in build(Two()).checks if c.name.startswith("reach(")]
    assert check.status == "pass", check.message
    for words in ("2 screws reachable", "two.small.screws: a 2.5mm hex key", "two.large.screws: a 3mm hex key"):
        assert words in check.message, (words, check.message)


def test_a_ports_screw_is_reached_along_its_frame():
    class Shaft(Assembly):
        def build(self):
            self.coupler = Coupler()
            self.wall = type("W", (Block,), {"size": (5, 30, 30)})().at(25 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield reach([self.coupler.set_a, self.coupler.set_b])

    [check] = build(Shaft()).checks
    assert check.status == "fail" and "wall" in check.message, check.message
    assert check.message.startswith("shaft.coupler.set_a's"), check.message  # the path form, as a hole's
