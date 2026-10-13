"""Hole-pattern ports and pattern joints (M2a Task 10; spec §3.6 and the
pattern-joints row of §8.8): a `Holes` feature's port is a frame at the
centroid of its hole centres with the hole centres as (u, v) points;
jointing two of them finds every turn that lands the moving holes on the
anchor holes (within 1e-3 mm), exactly; none is `port-mismatch`, several
without `turn=` is `ambiguous-joint`, and an in-plane offset is `bad-joint`."""
import pytest

from aicad import Assembly, Box, Cylinder, Holes, Length, Part, Shell, deg, joint, mm
from aicad.checks import fits
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.kernel.evaluate import PortFrame, evaluate, port_frame
from aicad.kernel.frames import Frame, candidate_turns, spacing_text
from aicad.kernel.measure import run_checks
from aicad.profile import Profile

TOL = 1e-6
HOLE_TOL = 1e-3


def corners(dx: Length, dy: Length) -> list:
    return [(-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)]


def same_set(got, want, tol=TOL):
    got, want = sorted(got), sorted(want)
    assert len(got) == len(want)
    for a, b in zip(got, want):
        assert a == pytest.approx(b, abs=tol)


# --- candidate_turns and spacing_text -------------------------------------------------------------


RECT = [(-21.5, -11.5), (21.5, -11.5), (21.5, 11.5), (-21.5, 11.5)]
SQUARE = [(-10.0, -10.0), (10.0, -10.0), (10.0, 10.0), (-10.0, 10.0)]
L3 = [(0.0, 0.0), (20.0, 0.0), (0.0, 10.0)]


def test_a_rectangle_has_two_candidate_turns():
    same_set(candidate_turns(RECT, list(reversed(RECT))), [0.0, 180.0])


def test_a_square_has_four():
    same_set(candidate_turns(SQUARE, SQUARE[1:] + SQUARE[:1]), [0.0, 90.0, 180.0, 270.0])


def test_an_asymmetric_l_has_one():
    assert candidate_turns(L3, L3) == pytest.approx([0.0])


def test_turns_are_ascending_in_0_to_360():
    turned = [(-v, u) for u, v in L3]  # L3 turned +90: it maps back at 270
    assert candidate_turns(L3, turned) == pytest.approx([270.0])
    turns = candidate_turns(SQUARE, SQUARE)
    assert turns == sorted(turns) and all(0 <= t < 360 for t in turns)


def test_a_spacing_change_of_2mm_has_none():
    wider = [(u + (1 if u > 0 else -1), v) for u, v in RECT]
    assert candidate_turns(RECT, wider) == []


def test_different_counts_have_none():
    assert candidate_turns(RECT, RECT[:3]) == []


def test_spacing_text():
    assert spacing_text(RECT) == "4 holes 43 x 23mm"
    assert spacing_text([(0.0, 0.0)]) == "1 hole"


# --- the mini enclosure --------------------------------------------------------------------------


class Case(Part):
    """70 x 50 x 20 box shelled 2mm, open at the top: the floor is at z=2.
    Four 6mm standoffs on it (tops at z=8), each with a 4mm-deep insert
    hole: port `board` is the hole pattern."""

    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm
    on_floor = False  # face= the floor, which the blind insert holes never reach

    def build(self):
        self.body = Box(70 * mm, 50 * mm, 20 * mm)
        self.hollow = Shell(self.body.top, 2 * mm)
        floor = self.hollow.inner(self.body.bottom)
        self.standoffs = Cylinder(3 * mm, 6 * mm).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
        self.inserts = Holes(4 * mm, 4 * mm).through(self.standoffs.top)
        self.port("board", self.inserts, face=floor if self.on_floor else None)
        self.port("floor", floor)


class Board(Part):
    """55 x 35 x 1.6 with 4 clearance holes, drilled from the top; port
    `mount` is on the bottom, where it meets the standoffs."""

    hole_dx: Length = 43 * mm
    hole_dy: Length = 23 * mm

    def build(self):
        self.body = Box(55 * mm, 35 * mm, 1.6 * mm)
        self.drill = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)
        self.port("bottom", self.body.bottom)


_UNSET = object()


def enclosure(turn=0 * deg, offset=None, case_dx=43 * mm, board=Board, case=Case, anchor="board",
              moving="mount", margin=2 * mm, flip=None):
    class Enc(Assembly):
        def build(self):
            self.case = case(hole_dx=case_dx)
            self.pcb = board()
            kw = {} if turn is _UNSET else {"turn": turn}
            if offset is not None:
                kw["offset"] = offset
            if flip is not None:
                kw["flip"] = flip
            joint(getattr(self.case, anchor), getattr(self.pcb, moving), **kw)

        def checks(self):
            yield fits(self.pcb, inside=self.case, margin=margin)

    return Enc()


def error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        evaluate(part)
    return info.value


def test_a_holes_port_is_a_pattern_port():
    enc = enclosure()
    enc.record()
    assert enc.case.board.kind == "pattern" and enc.case.board.face is None
    face = enc.pcb.mount.face
    assert enc.pcb.mount.kind == "pattern" and face.node is enc.pcb.body and face.role == "bottom"
    assert enc.case.floor.face is None


def test_the_pattern_frame_is_at_the_centroid_with_the_hole_centres_as_points():
    enc = enclosure()
    built = evaluate(enc)
    anchor = port_frame(built, enc.case.board)
    assert isinstance(anchor, PortFrame) and isinstance(anchor.frame, Frame)
    assert anchor.origin == pytest.approx((0, 0, 8), abs=TOL)  # the frame's attributes read through
    assert anchor.n == pytest.approx((0, 0, 1), abs=TOL) and anchor.u == pytest.approx((1, 0, 0), abs=TOL)
    same_set(anchor.points, RECT)
    # face=: on the bottom plane, with the bottom's u (-x), v and n (-z)
    board = Board()
    moving = port_frame(evaluate(board), board.mount)
    assert moving.origin == pytest.approx((0, 0, 0), abs=TOL)
    assert moving.n == pytest.approx((0, 0, -1), abs=TOL) and moving.u == pytest.approx((-1, 0, 0), abs=TOL)
    same_set(moving.points, RECT)


def test_turn_0_puts_the_board_holes_on_the_inserts():
    enc = enclosure()
    built = evaluate(enc)
    pcb = built.children["pcb"]
    inserts = [built.frame_of(enc.case.standoffs[i].top).origin for i in range(4)]
    holes = [pcb.to_world((u.value, v.value, 0.0)) for u, v in corners(43 * mm, 23 * mm)]
    for hole, insert in zip(holes, inserts):
        assert hole == pytest.approx(insert, abs=HOLE_TOL)
    from aicad.kernel.faces import bounds
    assert bounds(pcb.body.shape)[2] == pytest.approx(8, abs=TOL)  # the bottom on the standoff tops
    record = built.placement_of("pcb")
    assert record["by"] == "joint" and record["turn"] == {"value": 0.0, "unit": "deg"}


def test_turn_180_is_the_other_candidate():
    enc = enclosure(turn=180 * deg)
    built = evaluate(enc)
    pcb = built.children["pcb"]
    # turned half a turn: the board's corner 0 lands on the insert of corner 2
    assert pcb.to_world((-21.5, -11.5, 0)) == pytest.approx((21.5, 11.5, 8), abs=HOLE_TOL)


def test_no_turn_is_ambiguous_joint():
    err = error(enclosure(turn=_UNSET))
    assert err.code == "ambiguous-joint" and err.path == "enc"
    assert err.message == "case.board and pcb.mount join at turn=0deg or turn=180deg; say which"


def test_a_turn_that_is_not_a_candidate_is_port_mismatch():
    err = error(enclosure(turn=90 * deg))
    assert err.code == "port-mismatch"
    assert err.message == "case.board and pcb.mount do not join at turn=90deg; they join at turn=0deg or turn=180deg"


def test_an_in_plane_offset_is_bad_joint():
    for offset in [(1 * mm, 0 * mm, 0 * mm), (0 * mm, 1 * mm, 0 * mm)]:
        err = error(enclosure(offset=offset))
        assert err.code == "bad-joint"
        assert err.message == ("a hole-pattern joint takes only an n offset (a spacer's gap); a u or v offset "
                               "would pull the holes out of line")


def test_an_n_offset_leaves_a_gap():
    enc = enclosure(offset=(0 * mm, 0 * mm, 2 * mm))
    built = evaluate(enc)
    from aicad.kernel.faces import bounds
    assert bounds(built.children["pcb"].body.shape)[2] == pytest.approx(10, abs=TOL)
    assert built.children["pcb"].to_world((21.5, 11.5, 0)) == pytest.approx((21.5, 11.5, 10), abs=HOLE_TOL)


def test_a_spacing_change_on_the_case_only_is_port_mismatch():
    err = error(enclosure(case_dx=45 * mm))
    assert err.code == "port-mismatch"
    assert err.message == "case.board: 4 holes 45 x 23mm; pcb.mount: 4 holes 43 x 23mm"


class Square(Part):
    def build(self):
        self.body = Box(30 * mm, 30 * mm, 2 * mm)
        self.drill = Holes(3 * mm, at=corners(20 * mm, 20 * mm)).through(self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)


class SquareCase(Case):
    hole_dx: Length = 20 * mm
    hole_dy: Length = 20 * mm


def test_a_square_lists_four_turns():
    err = error(enclosure(turn=_UNSET, board=Square, case=SquareCase, case_dx=20 * mm))
    assert err.code == "ambiguous-joint"
    assert err.message == ("case.board and pcb.mount join at turn=0deg, turn=90deg, turn=180deg or turn=270deg; "
                           "say which")


class OneHole(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 2 * mm)
        self.drill = Holes(3 * mm).through(self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)


class OnePost(Part):
    hole_dx: Length = 0 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 4 * mm)
        self.post = Cylinder(3 * mm, 5 * mm).on(self.body.top)
        self.insert = Holes(3 * mm, 3 * mm).through(self.post.top)
        self.port("board", self.insert)


def test_a_single_hole_fits_at_any_turn():
    err = error(enclosure(turn=_UNSET, board=OneHole, case=OnePost))
    assert err.code == "ambiguous-joint"
    # R1 batch 9 (router after-probe b): was "... join at any turn; say which", naming no fix
    assert err.message == ("case.board and pcb.mount join at any turn (one hole each: the part may spin about it); "
                           "say which with turn=, as joint(self.case.board, self.pcb.mount, turn=0*deg)")
    assert evaluate(enclosure(turn=0 * deg, board=OneHole, case=OnePost)).placement_of("pcb")["turn"]["value"] == 0
    built = evaluate(enclosure(turn=30 * deg, board=OneHole, case=OnePost))
    assert built.placement_of("pcb")["turn"] == {"value": 30.0, "unit": "deg"}


class LBoard(Part):
    """An asymmetric L of 3 holes, turned a quarter turn: it joins only at 90deg."""

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 2 * mm)
        self.drill = Holes(3 * mm, at=[(0 * mm, 0 * mm), (0 * mm, 20 * mm), (-10 * mm, 0 * mm)]).through(
            self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)


class LCase(Part):
    hole_dx: Length = 0 * mm

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 4 * mm)
        self.posts = Cylinder(3 * mm, 5 * mm).on(self.body.top).at_each(
            [(0 * mm, 0 * mm), (20 * mm, 0 * mm), (0 * mm, 10 * mm)])
        self.inserts = Holes(3 * mm, 3 * mm).through(self.posts.top)
        self.port("board", self.inserts)


class LBoardTop(LBoard):
    """LBoard with its port left on the drilled top: facing the case, its L
    is the case's mirror image."""

    def build(self):
        self.body = Box(60 * mm, 60 * mm, 2 * mm)
        self.drill = Holes(3 * mm, at=[(0 * mm, 0 * mm), (0 * mm, 20 * mm), (-10 * mm, 0 * mm)]).through(
            self.body.top)
        self.port("mount", self.drill)


def test_a_mirrored_pattern_says_it_is_a_mirror_image():
    err = error(enclosure(turn=_UNSET, board=LBoardTop, case=LCase))
    assert err.code == "port-mismatch"
    assert err.message == ("case.board and pcb.mount are mirror images of each other (3 holes 20 x 10mm): "
                           "port pcb.mount on the other face (face=) or joint them with flip=True")
    # flipped, the same pair joins
    built = evaluate(enclosure(turn=_UNSET, board=LBoardTop, case=LCase, flip=True))
    assert "pcb" in built.children


def test_an_asymmetric_pattern_joins_at_its_one_turn_without_turn():
    enc = enclosure(turn=_UNSET, board=LBoard, case=LCase)
    built = evaluate(enc)
    turn = built.placement_of("pcb")["turn"]["value"]
    anchor, moving = port_frame(built, enc.case.board), port_frame(built, enc.pcb.mount)
    world = [anchor.frame.point(u, v) for u, v in anchor.points]
    for u, v in moving.points:
        p = moving.frame.point(u, v)
        assert min(sum((a - b) ** 2 for a, b in zip(p, w)) ** 0.5 for w in world) <= HOLE_TOL
    assert turn in (pytest.approx(90.0), pytest.approx(270.0))


# --- bad-port and port-mismatch --------------------------------------------------------------------


class Stepped(Case):
    """Two standoffs 6mm tall and two 8mm: the insert tops are not on one plane."""

    def build(self):
        self.body = Box(70 * mm, 50 * mm, 20 * mm)
        self.hollow = Shell(self.body.top, 2 * mm)
        floor = self.hollow.inner(self.body.bottom)
        at = corners(self.hole_dx, self.hole_dy)
        self.low = Cylinder(3 * mm, 6 * mm).on(floor).at_each(at[:2])
        self.high = Cylinder(3 * mm, 8 * mm).on(floor).at_each(at[2:])
        self.inserts = Holes(4 * mm, 4 * mm).through([self.low[0].top, self.low[1].top, self.high[0].top,
                                                       self.high[1].top])
        self.port("board", self.inserts)


def test_holes_not_on_one_plane_are_bad_port():
    err = error(enclosure(case=Stepped))
    assert err.code == "bad-port" and err.path == "enc.case.board"
    assert "the holes of enc.case.inserts are not on one plane" in err.message
    assert "z=8mm" in err.message and "z=10mm" in err.message


class SideFace(Board):
    def build(self):
        self.body = Box(55 * mm, 35 * mm, 1.6 * mm)
        self.drill = Holes(3.2 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.body.top)
        self.port("mount", self.drill, face=self.body.front)


def test_face_perpendicular_to_the_holes_is_bad_port():
    err = error(enclosure(board=SideFace))
    assert err.code == "bad-port" and err.path == "enc.pcb.mount"
    assert "not parallel" in err.message


class FloorFace(Case):
    on_floor = True


def test_face_the_holes_do_not_pass_through_is_bad_port():
    err = error(enclosure(case=FloorFace))
    assert err.code == "bad-port" and err.path == "enc.case.board"
    assert "do not pass through" in err.message


def test_face_must_be_a_face():
    class Bad(Board):
        def build(self):
            self.body = Box(55 * mm, 35 * mm, 1.6 * mm)
            self.drill = Holes(3.2 * mm).through(self.body.top)
            self.port("mount", self.drill, face=42)

    with pytest.raises(ModelError) as info:
        Bad().record()
    assert info.value.code == "bad-port" and "face=" in info.value.message


def test_a_pattern_port_jointed_to_a_face_port_is_port_mismatch():
    err = error(enclosure(moving="bottom"))
    assert err.code == "port-mismatch" and err.path == "enc"
    assert err.message == "case.board is a hole pattern; pcb.bottom is a face"
    err = error(enclosure(anchor="floor"))
    assert err.code == "port-mismatch"
    assert err.message == "case.floor is a face; pcb.mount is a hole pattern"


# --- fits ------------------------------------------------------------------------------------------


def test_fits_leaves_out_every_standoff_top():
    results = run_checks(evaluate(enclosure()), Profile())
    (r,) = [r for r in results if r.name.startswith("fits")]
    assert r.status == "pass", r.message
    # the closest face left in: the insert bottoms, 4mm below the board (5.5mm to the side walls of the
    # 66 x 46 cavity, 6mm down to the floor)
    assert r.measured.value == pytest.approx(4.0)
    assert r.message == "enc.pcb fits inside enc.case, 4mm clear of enc.case.inserts[0].bottom"


def test_fits_without_the_pattern_joint_counts_the_standoff_tops():
    class Placed(Assembly):
        def build(self):
            self.case = Case()
            self.pcb = Board().at(0 * mm, 0 * mm, 8 * mm)  # the same place, but no joint

        def checks(self):
            yield fits(self.pcb, inside=self.case, margin=2 * mm)

    (r,) = [r for r in run_checks(evaluate(Placed()), Profile()) if r.name.startswith("fits")]
    assert r.status == "fail" and r.measured.value == pytest.approx(0.0)


# --- the whole build ------------------------------------------------------------------------------


def test_the_enclosure_builds_with_no_errors_and_passes_fits():
    from aicad import build

    result = build(enclosure())
    assert [d for d in result.diagnostics if d.level == "error"] == []
    assert [c.status for c in result.checks if c.name.startswith("fits")] == ["pass"]


def test_an_unused_pattern_port_is_located_at_its_frame_origin():
    from aicad import build

    class Loose(Assembly):
        def build(self):
            self.case = Case()
            self.pcb = Board()

    rows = {d.path: d for d in build(Loose()).diagnostics if d.code == "unused-port"}
    assert rows["loose.case.board"].location == pytest.approx((0, 0, 8), abs=TOL)


# --- fix round 1: patterns inside the tolerance band ----------------------------------------------

# probe7: a board whose holes are each within 0.64e-3 mm of the case's at turn=0 (and 180)
NOISY = [(-21.499603444888592, -11.500203481036607), (21.499361598515762, -11.499932708119989),
         (21.499770631418993, 11.500545890522574), (-21.499528785046163, 11.499590298634024)]


class NoisyBoard(Board):
    def build(self):
        self.body = Box(55 * mm, 35 * mm, 1.6 * mm)
        self.drill = Holes(3.2 * mm, at=[(u * mm, v * mm) for u, v in NOISY]).through(self.body.top)
        self.port("mount", self.drill, face=self.body.bottom)


def test_a_board_within_the_tolerance_joins_at_a_given_turn():
    for turn in (0 * deg, 180 * deg):
        built = evaluate(enclosure(turn=turn, board=NoisyBoard))
        assert built.placement_of("pcb")["turn"]["value"] == turn.value


def test_a_board_within_the_tolerance_is_ambiguous_with_round_turns():
    err = error(enclosure(turn=_UNSET, board=NoisyBoard))
    assert err.code == "ambiguous-joint"
    assert err.message == "case.board and pcb.mount join at turn=0deg or turn=180deg; say which"


def test_the_candidates_of_a_point_nudged_within_the_tolerance_are_round():
    # probe5: one corner of the rectangle nudged 0.9e-3 mm, the set recentred
    for k in range(4):
        for du, dv in [(0.9e-3, 0), (0, 0.9e-3), (-0.9e-3, 0), (0, -0.9e-3), (0.6e-3, 0.6e-3)]:
            m = list(RECT)
            m[k] = (m[k][0] + du, m[k][1] + dv)
            cu, cv = sum(p[0] for p in m) / 4, sum(p[1] for p in m) / 4
            m = [(u - cu, v - cv) for u, v in m]
            assert candidate_turns(RECT, m) == [0.0, 180.0]


def test_turn_text_never_prints_360():
    from aicad.kernel.frames import turn_text, turns_text

    assert turn_text(359.9999999999) == "turn=0deg"
    assert turn_text(-90.0) == "turn=270deg"
    assert turns_text([0.0, 179.99999999]) == "turn=0deg or turn=180deg"


def test_a_face_off_the_plane_message_formats_its_normal():
    class Tilted(Case):
        def build(self):
            self.body = Box(70 * mm, 50 * mm, 20 * mm)
            self.a = Cylinder(3 * mm, 6 * mm).on(self.body.top).at_each(corners(self.hole_dx, self.hole_dy)[:2])
            self.inserts = Holes(2 * mm, 2 * mm).through([self.a[0].top, self.a[1].top, self.body.front])
            self.port("board", self.inserts)

    err = error(enclosure(case=Tilted))
    assert err.code == "bad-port" and "facing -y" in err.message, err.message


def test_a_given_turn_is_checked_before_the_candidates(monkeypatch):
    import aicad.kernel.evaluate as ev

    monkeypatch.setattr(ev, "candidate_turns", lambda *a, **k: [])  # never asked when turn= fits
    built = evaluate(enclosure(turn=0 * deg, board=NoisyBoard))
    assert built.placement_of("pcb")["turn"]["value"] == 0.0


def test_an_occt_failure_in_the_face_check_is_a_kernel_error(monkeypatch):
    import aicad.kernel.evaluate as ev

    def broken(*args, **kwargs):
        raise RuntimeError("Standard_Failure")

    monkeypatch.setattr(ev, "pierced_at", broken)
    err = error(enclosure())
    assert err.code == "feature-failed" and err.path == "enc.pcb.mount"
    assert "could not tell whether the holes" in err.message
