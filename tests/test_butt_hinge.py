"""M2d Task 6, round 2 revisions: `wood.butt_hinge(back, lid)` cuts both
mortises, open through the back's outside face, and places the hinges, set
in one hinge length from each end, each knuckle its radius behind that face
on the joint line; it refuses a leaf wider than the edge and a lid not on
the back's top edge, with the fix.

Oracles are closed forms written here: the back is a 600 x 12 x 388mm board
whose outside face is y = 200, the lid 600 x 400 x 12mm on its top edge
(z = 388), its back edge flush with that face."""
from pathlib import Path

import pytest

from aicad import Assembly, Box, Length, Part, SignedLength, build, deg, mm, no_interference
from aicad.errors import AicadError
from aicad.kernel.measure_expr import measure
from aicad.kits import wood
from aicad.tree import part_tree

T = 12.0  # the boards
FACE = 200.0  # the back's outside face, y
JOINT = 388.0  # the joint line, z: the back's top edge, the lid's underside


class Board(Part):
    """A wall along x, `T` thick along y, standing on z = 0."""

    process = "none"
    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T * mm, self.height)


class Lid(Part):
    process = "none"
    material = "plywood"
    depth: Length = 400 * mm

    def build(self):
        self.board = Box(600 * mm, self.depth, T * mm)


class ToyBox(Assembly):
    turn = 180.0  # the back's turn: either way, the lid decides which face is outside
    lid_y: Length = 0 * mm  # the lid's centre, y
    lid_z: SignedLength = 388 * mm
    lid_depth: Length = 400 * mm
    leaf: Length = 12 * mm
    count = 2

    def build(self):
        self.back = Board().at(0 * mm, (FACE - T / 2) * mm, 0 * mm, turn=self.turn * deg)
        self.lid = Lid(depth=self.lid_depth).at(0 * mm, self.lid_y, self.lid_z)
        self.h = wood.butt_hinge(self.back, self.lid, leaf=self.leaf, count=self.count,  # hinge call
                                 reason="the lid lifts on two butt hinges")

    def checks(self):
        for name in self.h.kit.made:
            if name.startswith("h_hinge"):
                yield no_interference(self.back, getattr(self, name))
                yield no_interference(self.lid, getattr(self, name))


def _box(turn: float = 180.0, count: int = 2, **params):
    """A ToyBox with the back turned `turn` degrees and `count` hinges (class data), the lengths as params."""
    return type("ToyBox", (ToyBox,), {"turn": turn, "count": count})(**params)


def _bbox(result, expr: str) -> tuple[list[float], list[float]]:
    value = measure(result, f"bbox({expr})")["value"]
    return [q["value"] for q in value["min"]], [q["value"] for q in value["max"]]


@pytest.mark.parametrize("turn", [0.0, 180.0])
def test_the_mortises_run_out_through_the_back_face_and_the_knuckles_sit_behind_it(turn):
    result = build(_box(turn=turn))
    assert result.ok, str(result)
    assert [c.status for c in result.checks] == ["pass"] * 4, result.checks
    r, leaf, t, length = 2.0, 12.0, 1.5, 50.0
    centres = (-(300 - length - length / 2), 300 - length - length / 2)  # one hinge length in from each end
    # end=-1 is the - end of the edge in the back's own axes: turned 180deg, hinge 0 is at world +x
    order = centres if turn == 0.0 else centres[::-1]
    for i, x in enumerate(order):
        lo, hi = _bbox(result, f"toy_box.h_back.cut_by[h_hinge_{i}]")
        assert lo == pytest.approx([x - length / 2, FACE - (leaf - r), JOINT - t], abs=1e-6)
        assert hi == pytest.approx([x + length / 2, FACE, JOINT], abs=1e-6)  # open through the back face
        lo, hi = _bbox(result, f"toy_box.h_lid.cut_by[h_hinge_{i}]")
        assert lo == pytest.approx([x - length / 2, FACE - (leaf - r), JOINT], abs=1e-6)
        assert hi == pytest.approx([x + length / 2, FACE, JOINT + t], abs=1e-6)
        lo, hi = _bbox(result, f"toy_box.h_hinge_{i}")
        # the knuckle: its axis r behind the face on the joint line, so it reaches 2r behind it
        assert lo == pytest.approx([x - length / 2, FACE - (leaf - r), JOINT - r], abs=1e-6)
        assert hi == pytest.approx([x + length / 2, FACE + 2 * r, JOINT + r], abs=1e-6)
    # the back lost two mortises: 2 x 50 x 10 x 1.5mm
    full = 600 * T * 388
    assert measure(result, "volume(toy_box.back)")["value"]["value"] == pytest.approx(full - 2 * length * 10 * t)


def test_three_hinges_put_one_in_the_middle():
    result = build(_box(count=3))
    assert result.ok, str(result)
    lo, hi = _bbox(result, "toy_box.h_hinge_1")
    assert (lo[0] + hi[0]) / 2 == pytest.approx(0.0, abs=1e-6)


def test_the_call_is_recorded_with_its_nodes_written_out():
    box = ToyBox()
    box.record()
    tree = part_tree(box)
    [call] = tree["kit_calls"]
    assert call["call"] == "wood.butt_hinge"
    assert call["made"] == ["h_meeting", "h_hinge_0", "h_hinge_1", "h_back", "h_lid"]
    assert call["code"][0] == "self.h_meeting = meeting(self.back, self.lid)"
    assert call["code"][1] == ("self.h_hinge_0 = ButtHinge(length=50*mm, leaf=12*mm, thickness=1.5*mm, knuckle=4*mm)"
                               ".on(self.h_meeting.edge_frame(end=-1, inset=75 * mm))")
    assert call["code"][3] == "self.h_back = Cut(self.back, by=[self.h_hinge_0, self.h_hinge_1])"
    assert call["code"][4] == "self.h_lid = Cut(self.lid, by=[self.h_hinge_0, self.h_hinge_1])"


def _line(marker: str) -> int:
    for number, text in enumerate(Path(__file__).read_text().splitlines(), start=1):
        if marker in text and "_line(" not in text:
            return number
    raise LookupError(marker)


def _refused(asm) -> object:
    result = build(asm)
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert len(errors) == 1, [str(e) for e in errors]
    err = errors[0]
    assert err.code == "bad-joinery", str(err)
    assert err.path == "toy_box.h"
    assert err.source.endswith(f"test_butt_hinge.py:{_line('# hinge call')}"), err.source
    return err


def test_a_leaf_wider_than_the_edge_is_refused_with_the_fix():
    err = _refused(_box(leaf=14 * mm))
    assert err.message == ("a 14mm leaf is wider than back's 12mm edge: its mortise would run through the edge; use "
                           "a narrower hinge (leaf=12mm or less), or a thicker back")


class Against(ToyBox):
    """The lid stood up against the back's outside face."""

    def build(self):
        self.back = Board().at(0 * mm, (FACE - T / 2) * mm, 0 * mm, turn=180 * deg)
        self.lid = Board().at(0 * mm, (FACE + T / 2) * mm, 0 * mm)
        self.h = wood.butt_hinge(self.back, self.lid)  # hinge call


def test_a_lid_not_on_the_backs_top_edge_is_refused():
    under = _refused(_box(lid_z=-T * mm))  # the lid under the back's bottom edge
    assert under.message == ("lid is not on back's top edge (lid meets its -z edge, not its top (+z)): a hinged lid "
                             "rests on the back's top edge; put lid on top of back")
    err = build(Against())
    [face] = [d for d in err.diagnostics if d.level == "error"]
    assert face.code == "bad-joinery" and face.path == "against.h", str(face)
    assert face.message == ("lid rests on back's face, not its top edge: a butt hinge's leaves go in the back's top "
                            "edge and the lid's underside; stand back up and rest lid on its top edge")


def test_a_lid_overhanging_the_back_or_overlapping_it_is_refused():
    over = _refused(_box(lid_y=10 * mm))  # overhangs the back's outside face by 10mm
    assert over.message == ("lid is not flush with back's outside face: a butt hinge's knuckle sits just behind that "
                            "face on the joint line, and lid's back edge must end there; move lid so its back edge "
                            "is flush with back's outside face and it covers the whole 12mm edge")
    sunk = _refused(_box(lid_z=386 * mm))
    assert sunk.message == ("lid overlaps back by 2mm: a hinged lid rests on the back's top edge; move lid so its "
                            "underside sits on back's top edge")


@pytest.mark.parametrize("kwargs, words", [
    ({"count": 4}, "count=4: 2 hinges, or 3"),
    ({"leaf": 2 * mm}, "leaf=2mm is no wider than the knuckle's radius (2mm)"),
    ({"length": 0 * mm}, "length=0mm: a hinge's length is more than 0mm"),
    ({"inset": -1 * mm}, "inset=-1mm is negative"),
])
def test_bad_sizes_are_bad_feature_args(kwargs, words):
    class Bad(Assembly):
        def build(self):
            self.back = Board()
            self.lid = Lid().at(0 * mm, 0 * mm, 388 * mm)
            self.h = wood.butt_hinge(self.back, self.lid, **kwargs)

    with pytest.raises(AicadError) as info:
        Bad().record()
    assert info.value.code == "bad-feature-args" and words in info.value.message, info.value.message
